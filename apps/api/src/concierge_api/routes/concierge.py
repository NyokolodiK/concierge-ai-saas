"""Channel-agnostic concierge chat route."""

import asyncio
import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from concierge_api.agent.engine import ConciergeEngine, GeminiChatClient, OpenAIChatClient
from concierge_api.agent.models import AgentReply, IncomingMessage
from concierge_api.agent.rag import GeminiEmbeddingClient, HybridKnowledgeRetriever
from concierge_api.agent.tools import ToolExecutor
from concierge_api.config import get_settings
from concierge_api.db.pool import get_db_pool, tenant_connection
from concierge_api.pms.base import PMSIntegrationError
from concierge_api.pms.standalone import StandalonePMSAdapter
from concierge_api.routes.payments import get_payfast_adapter

router = APIRouter(prefix="/api/v1/concierge", tags=["concierge"])


def get_concierge_engine(property_id: UUID | None = None) -> ConciergeEngine:
    """Construct a ConciergeEngine with standalone PMS, RAG retriever, and PayFast signer."""
    settings = get_settings()
    pms = StandalonePMSAdapter()
    embedder = GeminiEmbeddingClient(api_key=settings.gemini_api_key)
    retriever = HybridKnowledgeRetriever(embedder=embedder)
    payfast = get_payfast_adapter()
    target_property = property_id or UUID("11111111-1111-1111-1111-111111111111")

    def build_payment_url(
        quote_id: UUID,
        booking_ref: str,
        guest_name: str,
        guest_email: str | None,
        deposit_zar_cents: int,
    ) -> str:
        result = payfast.create_deposit_link(
            property_id=target_property,
            quote_id=quote_id,
            booking_ref=booking_ref,
            amount_zar_cents=deposit_zar_cents,
            item_name=f"Lodge Deposit {booking_ref}",
            guest_name=guest_name,
            guest_email=guest_email,
        )
        return result.payment_url

    llm = (
        OpenAIChatClient()
        if settings.llm_provider.lower() == "openai"
        else GeminiChatClient(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
    )
    executor = ToolExecutor(pms=pms, retriever=retriever, payment_link_builder=build_payment_url)
    try:
        pool = get_db_pool()
    except RuntimeError:
        pool = None
    return ConciergeEngine(llm=llm, tool_executor=executor, pool=pool)


@router.get("/history")
async def get_conversation_history(
    property_id: UUID,
    session_id: str,
) -> dict[str, object]:
    """Return persisted messages for a widget or WhatsApp session."""
    try:
        pool = get_db_pool()
    except RuntimeError:
        return {"session_id": session_id, "messages": []}

    async with tenant_connection(property_id, pool=pool) as conn:
        conv = await conn.fetchrow(
            "SELECT id FROM conversations WHERE session_id = $1",
            session_id,
        )
        if conv is None:
            return {"session_id": session_id, "messages": []}
        rows = await conn.fetch(
            """
            SELECT id, role, content, created_at
            FROM messages
            WHERE conversation_id = $1 AND role IN ('guest', 'assistant', 'staff')
            ORDER BY created_at ASC
            LIMIT 50
            """,
            conv["id"],
        )

    return {
        "session_id": session_id,
        "messages": [
            {
                "id": str(r["id"]),
                "role": "guest" if r["role"] == "guest" else "assistant",
                "content": r["content"],
                "timestamp": r["created_at"].strftime("%H:%M"),
            }
            for r in rows
        ],
    }


@router.post("/chat", response_model=AgentReply)
async def concierge_chat(message: IncomingMessage) -> AgentReply:
    """Handle an incoming message from Web Widget or WhatsApp."""
    engine = get_concierge_engine(property_id=message.property_id)
    return await engine.handle_message(message)


@router.post("/chat/stream")
async def concierge_chat_stream(message: IncomingMessage) -> StreamingResponse:
    """Stream concierge reply tokens and final structured payload over SSE."""
    engine = get_concierge_engine(property_id=message.property_id)

    async def event_stream() -> AsyncIterator[str]:
        yield f"event: status\ndata: {json.dumps({'status': 'Checking live availability & ZAR rates...'})}\n\n"
        reply = await engine.handle_message(message)
        words = reply.reply_text.split(" ")
        for idx in range(0, len(words), 3):
            chunk = " ".join(words[idx : idx + 3])
            if idx + 3 < len(words):
                chunk += " "
            yield f"event: token\ndata: {json.dumps({'delta': chunk})}\n\n"
            await asyncio.sleep(0.015)
        yield f"event: done\ndata: {reply.model_dump_json()}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


class DirectBookRequest(BaseModel):
    property_id: UUID
    quote_id: UUID
    guest_name: str = Field(min_length=2, max_length=120)
    guest_email: str | None = Field(default=None, max_length=180)
    guest_phone: str | None = Field(default=None, max_length=40)
    channel: str = Field(default="web_widget", pattern="^(web_widget|whatsapp)$")


@router.post("/book")
async def automated_direct_booking(body: DirectBookRequest) -> dict[str, object]:
    """Convert a quote into a pending_deposit booking and return a signed PayFast URL."""
    pms = StandalonePMSAdapter()
    payfast = get_payfast_adapter()
    try:
        booking = await pms.confirm_booking(
            property_id=body.property_id,
            quote_id=body.quote_id,
            channel=body.channel,
            guest_name=body.guest_name,
            guest_email=body.guest_email,
            guest_phone=body.guest_phone,
        )
    except PMSIntegrationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    link = payfast.create_deposit_link(
        property_id=body.property_id,
        quote_id=body.quote_id,
        booking_ref=booking.booking_ref,
        amount_zar_cents=booking.deposit_zar_cents,
        item_name=f"Lodge Deposit {booking.booking_ref}",
        guest_name=body.guest_name,
        guest_email=body.guest_email,
    )
    return {
        "booking_id": str(booking.booking_id),
        "booking_ref": booking.booking_ref,
        "status": booking.status,
        "deposit_zar_cents": booking.deposit_zar_cents,
        "payment_url": link.payment_url,
    }
