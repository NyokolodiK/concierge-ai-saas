"""Tests for WhatsApp Graph API v26.0 webhook, HMAC verification, and deduplication."""

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from concierge_api.channels.whatsapp import (
    WebhookDeduplicator,
    extract_whatsapp_messages,
    verify_x_hub_signature_256,
)
from concierge_api.config import get_settings
from concierge_api.main import app


def _sign(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_whatsapp_get_verification_handshake() -> None:
    client = TestClient(app)
    settings = get_settings()

    ok = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": settings.whatsapp_verify_token,
            "hub.challenge": "123456789",
        },
    )
    assert ok.status_code == 200
    assert ok.text == "123456789"

    bad = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "123456789",
        },
    )
    assert bad.status_code == 403


def test_whatsapp_hmac_verification_and_immediate_200() -> None:
    client = TestClient(app)
    settings = get_settings()

    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": "109876543210001"},
                            "contacts": [{"profile": {"name": "Lukas Weber"}}],
                            "messages": [
                                {
                                    "from": "491705550111",
                                    "id": "wamid.HBgNNDkxNzA1NTUwMTEx",
                                    "type": "text",
                                    "text": {"body": "Do you have solar power?"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    raw_body = json.dumps(payload).encode("utf-8")

    # Reject missing or invalid HMAC
    bad_resp = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={"X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad_resp.status_code == 403

    # Accept valid HMAC and queue background task
    valid_sig = _sign(raw_body, settings.whatsapp_app_secret)
    with patch("concierge_api.routes.whatsapp.process_whatsapp_messages", new=AsyncMock()):
        ok_resp = client.post(
            "/webhooks/whatsapp",
            content=raw_body,
            headers={"X-Hub-Signature-256": valid_sig},
        )
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"status": "accepted", "queued": 1}


def test_extract_whatsapp_messages_and_hmac_helper() -> None:
    raw = b'{"hello":"world"}'
    assert verify_x_hub_signature_256(raw, _sign(raw, "sec"), "sec") is True
    assert verify_x_hub_signature_256(raw, None, "sec") is False

    msgs = extract_whatsapp_messages(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "109876543210001"},
                                "messages": [
                                    {
                                        "id": "wamid.1",
                                        "from": "27825550142",
                                        "type": "interactive",
                                        "interactive": {"button_reply": {"title": "Check availability"}},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ]
        }
    )
    assert len(msgs) == 1
    assert msgs[0].text == "Check availability"


@pytest.mark.asyncio
async def test_webhook_deduplicator_ignores_retries() -> None:
    dedup = WebhookDeduplicator()
    assert await dedup.mark_if_new("wamid.abc") is True
    assert await dedup.mark_if_new("wamid.abc") is False
