"""WhatsApp Cloud API v26.0 payload parser and outbound message client."""

from dataclasses import dataclass
from typing import Any

import httpx

from concierge_api.agent.models import AgentReply


@dataclass(frozen=True)
class WhatsAppInboundMessage:
    """Extracted inbound WhatsApp message from Meta webhook payload."""

    message_id: str
    phone_number_id: str
    sender_wa_id: str
    sender_name: str | None
    text: str


def extract_whatsapp_messages(payload: dict[str, Any]) -> list[WhatsAppInboundMessage]:
    """Parse Meta Cloud API webhook payload into normalized inbound message records."""
    extracted: list[WhatsAppInboundMessage] = []

    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            metadata = value.get("metadata") or {}
            phone_number_id = str(metadata.get("phone_number_id") or "")

            contacts = value.get("contacts") or []
            contact_name = None
            if contacts:
                contact_name = (contacts[0].get("profile") or {}).get("name")

            for msg in value.get("messages") or []:
                msg_type = msg.get("type")
                text_body = ""
                if msg_type == "text":
                    text_body = (msg.get("text") or {}).get("body") or ""
                elif msg_type == "interactive":
                    interactive = msg.get("interactive") or {}
                    reply_obj = interactive.get("button_reply") or interactive.get("list_reply") or {}
                    text_body = reply_obj.get("title") or ""

                if text_body.strip() and msg.get("id") and msg.get("from"):
                    extracted.append(
                        WhatsAppInboundMessage(
                            message_id=str(msg["id"]),
                            phone_number_id=phone_number_id,
                            sender_wa_id=str(msg["from"]),
                            sender_name=contact_name,
                            text=text_body.strip(),
                        )
                    )
    return extracted


def format_whatsapp_reply(reply: AgentReply) -> str:
    """Format AgentReply concisely to minimize Meta per-message fees."""
    parts = [reply.reply_text.strip()]
    for cta in reply.payment_ctas:
        parts.append(f"Pay 50% Deposit (R{cta.deposit_zar_cents / 100:,.2f}): {cta.payment_url}")
    if reply.handoff and reply.handoff.whatsapp_number:
        parts.append(
            f"Reception ({reply.handoff.manager_name}): {reply.handoff.whatsapp_number}"
        )
    return "\n\n".join(p for p in parts if p)


class WhatsAppCloudClient:
    """Async Graph API v26.0 client for sending WhatsApp messages."""

    def __init__(
        self,
        access_token: str,
        api_version: str = "v26.0",
        base_url: str = "https://graph.facebook.com",
    ) -> None:
        self.access_token = access_token
        self.api_version = api_version
        self.base_url = base_url.rstrip("/")

    async def send_text_message(
        self,
        phone_number_id: str,
        to_wa_id: str,
        body: str,
    ) -> dict[str, Any]:
        """Send a WhatsApp text message via Graph API v26.0."""
        url = f"{self.base_url}/{self.api_version}/{phone_number_id}/messages"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json",
                },
                json={
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": to_wa_id,
                    "type": "text",
                    "text": {"preview_url": True, "body": body},
                },
            )
            resp.raise_for_status()
            return dict(resp.json())
