"""WhatsApp Cloud API v26.0 webhook routes with HMAC verification and async dispatch."""

import hmac
import json
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from concierge_api.agent.models import IncomingMessage
from concierge_api.channels.whatsapp.client import (
    WhatsAppCloudClient,
    WhatsAppInboundMessage,
    extract_whatsapp_messages,
    format_whatsapp_reply,
)
from concierge_api.channels.whatsapp.dedup import WebhookDeduplicator
from concierge_api.channels.whatsapp.security import verify_x_hub_signature_256
from concierge_api.config import get_settings
from concierge_api.routes.concierge import get_concierge_engine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks/whatsapp", tags=["whatsapp"])

DEFAULT_DEMO_PROPERTY_ID = UUID("11111111-1111-1111-1111-111111111111")
_deduplicator = WebhookDeduplicator()


def get_whatsapp_client() -> WhatsAppCloudClient:
    settings = get_settings()
    return WhatsAppCloudClient(
        access_token=settings.whatsapp_access_token,
        api_version=settings.whatsapp_api_version,
    )


async def resolve_property_id_by_phone(phone_number_id: str) -> UUID:
    """Resolve tenant property_id from Meta phone_number_id (falls back to demo lodge)."""
    return DEFAULT_DEMO_PROPERTY_ID


async def process_whatsapp_messages(messages: list[WhatsAppInboundMessage]) -> None:
    """Background task: deduplicate, run ConciergeEngine, and send concise WhatsApp reply."""
    engine = get_concierge_engine()
    wa_client = get_whatsapp_client()

    for msg in messages:
        is_new = await _deduplicator.mark_if_new(msg.message_id)
        if not is_new:
            logger.info("Skipping duplicate WhatsApp message_id=%s", msg.message_id)
            continue

        property_id = await resolve_property_id_by_phone(msg.phone_number_id)
        incoming = IncomingMessage(
            property_id=property_id,
            session_id=f"wa:{msg.phone_number_id}:{msg.sender_wa_id}",
            channel="whatsapp",
            sender_id=msg.sender_wa_id,
            text=msg.text,
            guest_name=msg.sender_name,
        )
        reply = await engine.handle_message(incoming)
        outbound_text = format_whatsapp_reply(reply)
        if outbound_text:
            await wa_client.send_text_message(
                phone_number_id=msg.phone_number_id,
                to_wa_id=msg.sender_wa_id,
                body=outbound_text,
            )


@router.get("", response_class=PlainTextResponse)
async def verify_whatsapp_webhook(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
) -> PlainTextResponse:
    """Meta Cloud API GET verification handshake."""
    settings = get_settings()
    if hub_mode == "subscribe" and hmac.compare_digest(
        hub_verify_token, settings.whatsapp_verify_token
    ):
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=403, detail="Invalid WhatsApp verify token")


@router.post("")
async def receive_whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
) -> dict[str, Any]:
    """Verify X-Hub-Signature-256 against raw body, ack HTTP 200 immediately, and dispatch."""
    raw_body = await request.body()
    settings = get_settings()

    if not verify_x_hub_signature_256(raw_body, x_hub_signature_256, settings.whatsapp_app_secret):
        raise HTTPException(status_code=403, detail="Invalid X-Hub-Signature-256")

    payload = json.loads(raw_body.decode("utf-8"))
    inbound_messages = extract_whatsapp_messages(payload)
    if inbound_messages:
        background_tasks.add_task(process_whatsapp_messages, inbound_messages)

    return {"status": "accepted", "queued": len(inbound_messages)}
