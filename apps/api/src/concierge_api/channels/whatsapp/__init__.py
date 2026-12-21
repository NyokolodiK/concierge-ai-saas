"""WhatsApp Cloud API (Graph API v26.0) adapter."""

from concierge_api.channels.whatsapp.client import (
    WhatsAppCloudClient,
    WhatsAppInboundMessage,
    extract_whatsapp_messages,
    format_whatsapp_reply,
)
from concierge_api.channels.whatsapp.dedup import WebhookDeduplicator
from concierge_api.channels.whatsapp.security import verify_x_hub_signature_256

__all__ = [
    "WebhookDeduplicator",
    "WhatsAppCloudClient",
    "WhatsAppInboundMessage",
    "extract_whatsapp_messages",
    "format_whatsapp_reply",
    "verify_x_hub_signature_256",
]
