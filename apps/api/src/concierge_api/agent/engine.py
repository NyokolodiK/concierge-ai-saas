"""Bounded agentic AI engine (max 4 tool steps) with automatic human escalation."""

import json
import os
from dataclasses import dataclass, field
from typing import Any, Protocol
from uuid import UUID

import asyncpg
import httpx

from concierge_api.agent.guardrails import run_pre_llm_guardrails
from concierge_api.agent.models import AgentReply, HumanHandoffPayload, IncomingMessage
from concierge_api.agent.prompts import build_system_prompt
from concierge_api.agent.tools import TOOL_DEFINITIONS, ToolExecutionContext, ToolExecutor
from concierge_api.db.pool import tenant_connection

MAX_TOOL_STEPS = 4


@dataclass
class LLMToolCall:
    """Normalized tool call requested by the LLM."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    """Normalized LLM completion response."""

    content: str | None = None
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    detected_language: str = "en"


class LLMClient(Protocol):
    """Protocol for pluggable chat-completion providers."""

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse: ...


class OpenAIChatClient:
    """Minimal async OpenAI-compatible chat completion client."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = "https://api.openai.com/v1",
    ) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.base_url = base_url.rstrip("/")

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        if not self.api_key or self.api_key.startswith("sk-replace"):
            return LLMResponse(
                content=(
                    "Welcome! Our AI concierge is ready once OPENAI_API_KEY is configured, "
                    "or I can connect you directly with our reservations team."
                )
            )

        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "tools": tools,
                    "tool_choice": "auto",
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        msg = data["choices"][0]["message"]
        parsed_calls: list[LLMToolCall] = []
        for tc in msg.get("tool_calls") or []:
            raw_args = tc["function"].get("arguments") or "{}"
            parsed_calls.append(
                LLMToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=json.loads(raw_args) if isinstance(raw_args, str) else raw_args,
                )
            )
        return LLMResponse(content=msg.get("content"), tool_calls=parsed_calls)


class ConciergeEngine:
    """Channel-agnostic bounded agentic loop with POPIA and injection guardrails."""

    def __init__(
        self,
        llm: LLMClient,
        tool_executor: ToolExecutor,
        pool: asyncpg.Pool | None = None,
    ) -> None:
        self.llm = llm
        self.tool_executor = tool_executor
        self.pool = pool

    async def _log_guardrail_event(
        self,
        property_id: UUID,
        channel: str,
        event_type: str,
        severity: str,
        redacted_snippet: str,
        action_taken: str,
        conversation_id: UUID | None = None,
    ) -> None:
        if self.pool is None:
            return
        async with tenant_connection(property_id, pool=self.pool) as conn:
            await conn.execute(
                """
                INSERT INTO guardrail_audit_logs (
                    property_id, conversation_id, channel, event_type,
                    severity, redacted_snippet, action_taken
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                property_id,
                conversation_id,
                channel,
                event_type,
                severity,
                redacted_snippet[:500],
                action_taken,
            )

    async def _load_property_context(self, property_id: UUID) -> dict[str, Any]:
        if self.pool is None:
            return {
                "name": "Bushveld Sanctuary Lodge",
                "supported_languages": ["en", "af", "zu", "xh", "de", "fr", "nl", "pt"],
                "reservations_manager_name": "Thandiwe Nkosi",
                "whatsapp_number": "+27825550142",
            }
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT name, supported_languages, reservations_manager_name, whatsapp_number
                FROM properties
                WHERE id = $1
                """,
                property_id,
            )
            if row is None:
                raise ValueError(f"Unknown property_id: {property_id}")
            return dict(row)

    async def handle_message(self, incoming: IncomingMessage) -> AgentReply:
        """Process a normalized guest message through guardrails and bounded tool loop."""
        guardrail = run_pre_llm_guardrails(incoming.text)

        if guardrail.popia_redactions > 0:
            await self._log_guardrail_event(
                property_id=incoming.property_id,
                channel=incoming.channel,
                event_type="popia_redaction",
                severity="low",
                redacted_snippet=guardrail.redacted_text,
                action_taken=f"Redacted {guardrail.popia_redactions} SA ID number(s) pre-LLM.",
            )

        if not guardrail.allowed:
            await self._log_guardrail_event(
                property_id=incoming.property_id,
                channel=incoming.channel,
                event_type=guardrail.blocked_event_type or "prompt_injection_blocked",
                severity="high",
                redacted_snippet=guardrail.redacted_text,
                action_taken="Blocked pre-LLM; returned safe concierge refusal.",
            )
            return AgentReply(
                session_id=incoming.session_id,
                reply_text=guardrail.refusal_message or "Request blocked by safety policy.",
                guardrail_triggered=guardrail.blocked_event_type,
            )

        prop = await self._load_property_context(incoming.property_id)
        system_prompt = build_system_prompt(
            property_name=prop["name"],
            channel=incoming.channel,
            supported_languages=list(prop["supported_languages"]),
            reservations_manager=prop["reservations_manager_name"],
        )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": guardrail.redacted_text},
        ]
        ctx = ToolExecutionContext(
            property_id=incoming.property_id,
            session_id=incoming.session_id,
            channel=incoming.channel,
            reservations_manager=prop["reservations_manager_name"],
            whatsapp_number=prop.get("whatsapp_number"),
        )

        for _step in range(MAX_TOOL_STEPS):
            llm_response = await self.llm.complete(messages=messages, tools=TOOL_DEFINITIONS)
            if not llm_response.tool_calls:
                return AgentReply(
                    session_id=incoming.session_id,
                    reply_text=llm_response.content or "",
                    language=llm_response.detected_language,
                    tool_traces=ctx.traces,
                    quotes=ctx.quotes,
                    payment_ctas=ctx.payment_ctas,
                    handoff=ctx.handoff,
                )

            messages.append(
                {
                    "role": "assistant",
                    "content": llm_response.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(tc.arguments),
                            },
                        }
                        for tc in llm_response.tool_calls
                    ],
                }
            )

            for tc in llm_response.tool_calls:
                try:
                    tool_output = await self.tool_executor.execute(tc.name, tc.arguments, ctx)
                except ValueError as exc:
                    tool_output = json.dumps({"error": str(exc)})
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_output,
                    }
                )

        # Max tool-call loop cap reached -> automatic human escalation
        await self._log_guardrail_event(
            property_id=incoming.property_id,
            channel=incoming.channel,
            event_type="tool_loop_cap",
            severity="medium",
            redacted_snippet=guardrail.redacted_text,
            action_taken=f"Exceeded {MAX_TOOL_STEPS} tool steps; escalated to {prop['reservations_manager_name']}.",
        )
        handoff = ctx.handoff or HumanHandoffPayload(
            manager_name=prop["reservations_manager_name"],
            whatsapp_number=prop.get("whatsapp_number"),
            reason="Automatic escalation after reaching maximum AI tool-call steps.",
            urgency="medium",
        )
        return AgentReply(
            session_id=incoming.session_id,
            reply_text=(
                f"I'm connecting you with {handoff.manager_name} at reception so we can "
                "assist you directly without delay."
            ),
            tool_traces=ctx.traces,
            quotes=ctx.quotes,
            payment_ctas=ctx.payment_ctas,
            handoff=handoff,
            guardrail_triggered="tool_loop_cap",
        )
