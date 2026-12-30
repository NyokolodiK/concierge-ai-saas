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
    thought_signature: str | None = None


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


def _sanitize_gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Strip JSON Schema keys unsupported by Gemini functionDeclarations."""
    cleaned: dict[str, Any] = {}
    for key, val in schema.items():
        if key in (
            "title",
            "default",
            "$defs",
            "additionalProperties",
            "exclusiveMinimum",
            "exclusiveMaximum",
        ):
            continue
        if key == "anyOf" and isinstance(val, list):
            non_null = [v for v in val if v.get("type") != "null"]
            if non_null:
                cleaned.update(_sanitize_gemini_schema(non_null[0]))
            continue
        if isinstance(val, dict):
            cleaned[key] = _sanitize_gemini_schema(val)
        elif isinstance(val, list):
            cleaned[key] = [
                _sanitize_gemini_schema(item) if isinstance(item, dict) else item for item in val
            ]
        else:
            cleaned[key] = val
    return cleaned


class GeminiChatClient:
    """Async Google Gemini REST client (free-tier compatible via Google AI Studio)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
    ) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.base_url = base_url.rstrip("/")

    @staticmethod
    def _to_gemini_payload(
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        system_texts: list[str] = []
        contents: list[dict[str, Any]] = []
        tool_names_by_id: dict[str, str] = {}

        for msg in messages:
            role = msg.get("role")
            if role == "system":
                if msg.get("content"):
                    system_texts.append(str(msg["content"]))
            elif role == "user":
                contents.append({"role": "user", "parts": [{"text": str(msg.get("content") or "")}]})
            elif role == "assistant":
                parts: list[dict[str, Any]] = []
                if msg.get("content"):
                    parts.append({"text": str(msg["content"])})
                for tc in msg.get("tool_calls") or []:
                    fn = tc.get("function") or {}
                    name = str(fn.get("name") or "")
                    if tc.get("id"):
                        tool_names_by_id[str(tc["id"])] = name
                    raw_args = fn.get("arguments") or "{}"
                    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                    part: dict[str, Any] = {"functionCall": {"name": name, "args": args}}
                    if tc.get("thought_signature"):
                        part["thoughtSignature"] = tc["thought_signature"]
                    parts.append(part)
                if parts:
                    contents.append({"role": "model", "parts": parts})
            elif role == "tool":
                tc_id = str(msg.get("tool_call_id") or "")
                fn_name = tool_names_by_id.get(tc_id, "tool")
                raw_content = str(msg.get("content") or "{}")
                try:
                    parsed = json.loads(raw_content)
                except json.JSONDecodeError:
                    parsed = {"result": raw_content}
                contents.append(
                    {
                        "role": "user",
                        "parts": [{"functionResponse": {"name": fn_name, "response": parsed}}],
                    }
                )

        declarations = []
        for tool in tools:
            fn = tool.get("function") or {}
            declarations.append(
                {
                    "name": fn.get("name"),
                    "description": fn.get("description", ""),
                    "parameters": _sanitize_gemini_schema(fn.get("parameters") or {}),
                }
            )

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": 0.2},
        }
        if system_texts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_texts)}]}
        if declarations:
            payload["tools"] = [{"functionDeclarations": declarations}]
        return payload

    @staticmethod
    def _parse_gemini_response(data: dict[str, Any]) -> LLMResponse:
        candidates = data.get("candidates") or []
        if not candidates:
            return LLMResponse(content="I'm sorry, I couldn't generate a response right now.")

        parts = (candidates[0].get("content") or {}).get("parts") or []
        text_chunks: list[str] = []
        tool_calls: list[LLMToolCall] = []

        for idx, part in enumerate(parts):
            if part.get("text"):
                text_chunks.append(str(part["text"]))
            elif "functionCall" in part:
                fc = part["functionCall"]
                tool_calls.append(
                    LLMToolCall(
                        id=f"gemini-call-{idx}",
                        name=str(fc.get("name") or ""),
                        arguments=dict(fc.get("args") or {}),
                        thought_signature=part.get("thoughtSignature"),
                    )
                )

        return LLMResponse(
            content="\n".join(text_chunks).strip() if text_chunks else None,
            tool_calls=tool_calls,
        )

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        if not self.api_key or self.api_key.startswith("AIza-replace"):
            return LLMResponse(
                content=(
                    "Welcome! Our Gemini AI concierge is ready once GEMINI_API_KEY is configured, "
                    "or I can connect you directly with our reservations team."
                )
            )

        url = f"{self.base_url}/models/{self.model}:generateContent"
        payload = self._to_gemini_payload(messages, tools)

        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                url,
                params={"key": self.api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        return self._parse_gemini_response(data)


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

    async def _load_history_and_ensure_conversation(
        self,
        incoming: IncomingMessage,
        limit: int = 12,
    ) -> tuple[UUID | None, list[dict[str, Any]]]:
        if self.pool is None:
            return None, []
        async with tenant_connection(incoming.property_id, pool=self.pool) as conn:
            conv = await conn.fetchrow(
                """
                INSERT INTO conversations (property_id, session_id, channel, sender_id, guest_name)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (property_id, session_id)
                DO UPDATE SET last_message_at = now()
                RETURNING id
                """,
                incoming.property_id,
                incoming.session_id,
                incoming.channel,
                incoming.sender_id,
                incoming.guest_name,
            )
            conv_id: UUID = conv["id"]
            rows = await conn.fetch(
                """
                SELECT role, content
                FROM (
                    SELECT role, content, created_at
                    FROM messages
                    WHERE conversation_id = $1 AND role IN ('guest', 'assistant', 'staff')
                    ORDER BY created_at DESC
                    LIMIT $2
                ) sub
                ORDER BY created_at ASC
                """,
                conv_id,
                limit,
            )
        history: list[dict[str, Any]] = []
        for r in rows:
            mapped_role = "user" if r["role"] == "guest" else "assistant"
            history.append({"role": mapped_role, "content": r["content"]})
        return conv_id, history

    async def _persist_turn(
        self,
        incoming: IncomingMessage,
        conversation_id: UUID | None,
        guest_text: str,
        reply: AgentReply,
    ) -> None:
        if self.pool is None or conversation_id is None:
            return
        traces_json = json.dumps([t.model_dump(mode="json") for t in reply.tool_traces])
        async with tenant_connection(incoming.property_id, pool=self.pool) as conn:
            await conn.execute(
                """
                INSERT INTO messages (property_id, conversation_id, role, content)
                VALUES ($1, $2, 'guest', $3)
                """,
                incoming.property_id,
                conversation_id,
                guest_text,
            )
            await conn.execute(
                """
                INSERT INTO messages (property_id, conversation_id, role, content, tool_calls)
                VALUES ($1, $2, 'assistant', $3, $4::jsonb)
                """,
                incoming.property_id,
                conversation_id,
                reply.reply_text,
                traces_json,
            )
            if reply.handoff is not None:
                await conn.execute(
                    """
                    UPDATE conversations
                    SET status = 'needs_human',
                        escalation_reason = $1,
                        escalation_urgency = $2,
                        last_message_at = now()
                    WHERE id = $3
                    """,
                    reply.handoff.reason,
                    reply.handoff.urgency,
                    conversation_id,
                )
            else:
                await conn.execute(
                    "UPDATE conversations SET last_message_at = now() WHERE id = $1",
                    conversation_id,
                )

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
        conversation_id, history_messages = await self._load_history_and_ensure_conversation(incoming)
        system_prompt = build_system_prompt(
            property_name=prop["name"],
            channel=incoming.channel,
            supported_languages=list(prop["supported_languages"]),
            reservations_manager=prop["reservations_manager_name"],
        )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            *history_messages,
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
            try:
                llm_response = await self.llm.complete(messages=messages, tools=TOOL_DEFINITIONS)
            except httpx.HTTPError:
                rag_json = await self.tool_executor.execute(
                    "search_property_knowledge",
                    {"query": guardrail.redacted_text},
                    ctx,
                )
                matches = json.loads(rag_json).get("matches", [])
                if matches:
                    top = matches[0]
                    reply_text = f"{top['title']}: {top['content']}"
                else:
                    reply_text = (
                        f"Our AI assistant is temporarily unavailable. Please reach "
                        f"{prop['reservations_manager_name']} directly for immediate assistance."
                    )
                return AgentReply(
                    session_id=incoming.session_id,
                    reply_text=reply_text,
                    language="en",
                    tool_traces=ctx.traces,
                    quotes=ctx.quotes,
                    payment_ctas=ctx.payment_ctas,
                    handoff=ctx.handoff,
                )

            if not llm_response.tool_calls:
                reply = AgentReply(
                    session_id=incoming.session_id,
                    reply_text=llm_response.content or "",
                    language=llm_response.detected_language,
                    tool_traces=ctx.traces,
                    quotes=ctx.quotes,
                    payment_ctas=ctx.payment_ctas,
                    handoff=ctx.handoff,
                )
                await self._persist_turn(incoming, conversation_id, guardrail.redacted_text, reply)
                return reply

            messages.append(
                {
                    "role": "assistant",
                    "content": llm_response.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "thought_signature": tc.thought_signature,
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
