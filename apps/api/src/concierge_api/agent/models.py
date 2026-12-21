"""Pydantic v2 models for the channel-agnostic AI concierge core."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from concierge_api.pms.models import QuoteResult

ChannelType = Literal["web_widget", "whatsapp"]


class IncomingMessage(BaseModel):
    """Normalized incoming guest message across Web Widget and WhatsApp."""

    property_id: UUID
    session_id: str = Field(min_length=1, max_length=128)
    channel: ChannelType
    sender_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=4000)
    guest_name: str | None = Field(default=None, max_length=120)


class ToolTrace(BaseModel):
    """Audit record of a single deterministic tool execution."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    summary: str


class KnowledgeMatch(BaseModel):
    """Retrieved RAG chunk with similarity/relevance score."""

    chunk_id: UUID
    category: str
    title: str
    content: str
    token_count: int
    score: float


class HumanHandoffPayload(BaseModel):
    """Structured escalation details for reception handoff UI."""

    manager_name: str
    whatsapp_number: str | None = None
    reason: str
    urgency: Literal["low", "medium", "high"]


class PaymentCTA(BaseModel):
    """Structured PayFast deposit CTA returned alongside a quote."""

    quote_id: UUID
    payment_url: str
    deposit_zar_cents: int
    provider: str = "payfast"


class AgentReply(BaseModel):
    """Normalized response returned to any channel adapter."""

    session_id: str
    reply_text: str
    language: str = "en"
    tool_traces: list[ToolTrace] = Field(default_factory=list)
    quotes: list[QuoteResult] = Field(default_factory=list)
    payment_ctas: list[PaymentCTA] = Field(default_factory=list)
    handoff: HumanHandoffPayload | None = None
    guardrail_triggered: str | None = None
