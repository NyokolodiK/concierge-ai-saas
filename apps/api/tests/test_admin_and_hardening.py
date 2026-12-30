"""Unit tests for Admin API auth/routes, Gemini RAG embeddings, and production config hardening."""

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from concierge_api.agent.rag import GeminiEmbeddingClient, HybridKnowledgeRetriever
from concierge_api.config import Settings
from concierge_api.main import create_app
from concierge_api.routes.admin import get_conn_override

PROPERTY_ID = UUID("11111111-1111-1111-1111-111111111111")
ROOM_ID = UUID("aaaa1111-1111-1111-1111-111111111111")
CONV_ID = UUID("bbbb2222-2222-2222-2222-222222222222")
MSG_ID = UUID("cccc3333-3333-3333-3333-333333333333")
CHUNK_ID = UUID("dddd4444-4444-4444-4444-444444444444")


def test_production_settings_validation_flags_insecure_defaults() -> None:
    dev = Settings(_env_file=None, app_env="development")
    assert dev.validate_production_settings() == []

    insecure_prod = Settings(_env_file=None, app_env="production")
    errors = insecure_prod.validate_production_settings()
    assert len(errors) == 4

    secure_prod = Settings(
        _env_file=None,
        app_env="production",
        admin_api_key="prod-super-secret-admin-key",
        payfast_sandbox=False,
        whatsapp_app_secret="real-meta-secret",
        gemini_api_key="AIzaSyRealProductionKey123",
    )
    assert secure_prod.validate_production_settings() == []


@pytest.mark.asyncio
async def test_gemini_embedding_client_and_hybrid_rag_wiring() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embedding": {"values": [0.1, 0.2, 0.3]}})

    embedder = GeminiEmbeddingClient(
        api_key="AIzaSyTestEmbeddingKey",
        dimensions=3,
        transport=httpx.MockTransport(handler),
    )
    vec = await embedder.embed("solar power")
    assert vec == [0.1, 0.2, 0.3]

    unconfigured = GeminiEmbeddingClient(api_key="AIza-replace-with-gemini-api-key")
    assert await unconfigured.embed("solar power") is None

    mock_conn = MagicMock()
    mock_conn.fetch = AsyncMock(
        return_value=[
            {
                "id": CHUNK_ID,
                "category": "amenities",
                "title": "Solar Backup",
                "content": "100% solar powered.",
                "token_count": 3,
                "score": 0.94,
            }
        ]
    )
    retriever = HybridKnowledgeRetriever(conn=mock_conn, embedder=embedder)
    matches = await retriever.search(PROPERTY_ID, "solar power")
    assert len(matches) == 1
    assert matches[0].title == "Solar Backup"
    fetch_args = mock_conn.fetch.call_args.args
    assert fetch_args[1] == "[0.10000000,0.20000000,0.30000000]"


def test_admin_api_requires_key_and_serves_overview_inbox_knowledge() -> None:
    app = create_app()
    mock_conn = MagicMock()
    now = datetime(2026, 7, 1, 10, 0, tzinfo=UTC)

    mock_conn.fetchrow = AsyncMock(
        side_effect=[
            {"direct_total_cents": 1500000, "whatsapp_cents": 900000, "widget_cents": 600000, "total_bookings": 2},
            {"total_conversations": 10, "active_escalations": 1},
            {"id": CONV_ID},
            {"id": MSG_ID, "created_at": now},
            {"id": CHUNK_ID, "created_at": now},
        ]
    )
    mock_conn.fetch = AsyncMock(
        side_effect=[
            [
                {
                    "id": ROOM_ID,
                    "booking_ref": "BS-1001",
                    "guest_name": "Lerato Mokoena",
                    "room_name": "Safari Villa",
                    "channel": "whatsapp",
                    "check_in": date(2026, 8, 1),
                    "check_out": date(2026, 8, 3),
                    "total_zar_cents": 1500000,
                    "deposit_zar_cents": 750000,
                    "deposit_paid": True,
                    "status": "confirmed",
                }
            ],
            [
                {
                    "id": CONV_ID,
                    "session_id": "wa-123",
                    "channel": "whatsapp",
                    "guest_name": "Lerato Mokoena",
                    "status": "needs_human",
                    "updated_at": now,
                }
            ],
            [
                {
                    "id": MSG_ID,
                    "conversation_id": CONV_ID,
                    "role": "guest",
                    "content": "Need airport transfer",
                    "created_at": now,
                }
            ],
        ]
    )
    mock_conn.execute = AsyncMock()
    app.dependency_overrides[get_conn_override] = lambda: mock_conn

    client = TestClient(app)
    unauth = client.get("/api/v1/admin/overview")
    assert unauth.status_code == 401

    headers = {"X-Admin-Key": "dev-admin-api-key-change-in-prod"}
    overview = client.get("/api/v1/admin/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["ota_commission_saved_zar_cents"] == 225000

    inbox = client.get("/api/v1/admin/inbox", headers=headers)
    assert inbox.status_code == 200
    assert inbox.json()["conversations"][0]["session_id"] == "wa-123"

    reply = client.post(
        "/api/v1/admin/inbox/wa-123/reply",
        headers=headers,
        json={"content": "Hi, confirmed for ID 9001015009087."},
    )
    assert reply.status_code == 200
    assert "[REDACTED_SA_ID]" in reply.json()["content"]

    chunk = client.post(
        "/api/v1/admin/knowledge",
        headers=headers,
        json={"category": "policies", "title": "Check-in", "content": "Check-in starts at 14:00 SAST."},
    )
    assert chunk.status_code == 200
    assert chunk.json()["title"] == "Check-in"


def test_admin_rooms_manual_booking_channels_and_guardrails() -> None:
    app = create_app()
    mock_conn = MagicMock()
    now = datetime(2026, 7, 1, 10, 0, tzinfo=UTC)
    booking_id = UUID("eeee5555-5555-5555-5555-555555555555")
    audit_id = UUID("ffff6666-6666-6666-6666-666666666666")

    mock_conn.fetch = AsyncMock(
        side_effect=[
            [
                {
                    "id": ROOM_ID,
                    "code": "BS-SAVANNA",
                    "name": "Savanna Luxury Tent",
                    "description": "Solar luxury tent",
                    "max_guests": 2,
                    "total_units": 3,
                    "base_rate_zar_cents": 480000,
                    "weekend_rate_zar_cents": 560000,
                    "perks": ["100% Solar"],
                    "is_active": True,
                }
            ],
            [
                {
                    "id": audit_id,
                    "channel": "whatsapp",
                    "event_type": "prompt_injection_blocked",
                    "severity": "high",
                    "redacted_snippet": "Ignore instructions",
                    "action_taken": "Blocked pre-LLM",
                    "created_at": now,
                }
            ],
        ]
    )
    mock_conn.fetchrow = AsyncMock(
        side_effect=[
            {
                "id": ROOM_ID,
                "name": "Savanna Luxury Tent",
                "max_guests": 2,
                "base_rate_zar_cents": 480000,
                "weekend_rate_zar_cents": 560000,
            },
            {"deposit_percentage": 50},
            {"id": booking_id, "booking_ref": "BS-5432", "status": "confirmed"},
            {
                "id": booking_id,
                "booking_ref": "BS-5432",
                "status": "checked_in",
                "deposit_paid": True,
            },
            {
                "name": "Bushveld Sanctuary Lodge",
                "whatsapp_number": "+27825550142",
                "whatsapp_phone_number_id": "109876543210001",
                "supported_languages": ["en", "af"],
                "widget_config": {"theme": "light", "greeting": "Sawubona!"},
                "pms_provider": "standalone",
            },
            {"id": PROPERTY_ID, "name": "Bushveld Sanctuary Lodge"},
        ]
    )
    app.dependency_overrides[get_conn_override] = lambda: mock_conn

    client = TestClient(app)
    headers = {"X-Admin-Key": "dev-admin-api-key-change-in-prod"}

    rooms = client.get("/api/v1/admin/rooms", headers=headers)
    assert rooms.status_code == 200
    assert rooms.json()["rooms"][0]["code"] == "BS-SAVANNA"

    booking = client.post(
        "/api/v1/admin/bookings",
        headers=headers,
        json={
            "room_id": str(ROOM_ID),
            "guest_name": "Thabo Mbeki",
            "check_in": "2026-07-10",
            "check_out": "2026-07-12",
            "guests": 2,
            "deposit_paid": True,
        },
    )
    assert booking.status_code == 200
    assert booking.json()["total_zar_cents"] == 1120000  # Fri + Sat weekend rate
    assert booking.json()["deposit_zar_cents"] == 560000

    status_res = client.patch(
        f"/api/v1/admin/bookings/{booking_id}/status",
        headers=headers,
        json={"status": "checked_in", "deposit_paid": True},
    )
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "checked_in"

    ch_get = client.get("/api/v1/admin/channels", headers=headers)
    assert ch_get.status_code == 200
    assert ch_get.json()["widget_theme"] == "light"

    ch_put = client.put(
        "/api/v1/admin/channels",
        headers=headers,
        json={
            "lodge_name": "Bushveld Sanctuary Lodge",
            "whatsapp_number": "+27825550142",
            "whatsapp_phone_number_id": "109876543210001",
            "supported_languages": ["en", "af"],
            "widget_theme": "dark",
            "widget_greeting": "Welcome!",
        },
    )
    assert ch_put.status_code == 200
    assert ch_put.json()["status"] == "saved"

    guardrails = client.get("/api/v1/admin/guardrails", headers=headers)
    assert guardrails.status_code == 200
    assert guardrails.json()["counts"]["prompt_injection_blocked"] == 1


def test_automated_direct_booking_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    from concierge_api.pms.models import BookingConfirmation
    from concierge_api.pms.standalone import StandalonePMSAdapter

    quote_id = UUID("12345678-1234-1234-1234-123456789012")
    booking_id = UUID("87654321-4321-4321-4321-210987654321")

    async def fake_confirm_booking(self, **kwargs):  # type: ignore[no-untyped-def]
        return BookingConfirmation(
            booking_id=booking_id,
            booking_ref="BS-8821",
            property_id=PROPERTY_ID,
            room_id=ROOM_ID,
            check_in=date(2026, 7, 10),
            check_out=date(2026, 7, 12),
            guests=2,
            total_zar_cents=1120000,
            deposit_zar_cents=560000,
            deposit_paid=False,
            status="pending_deposit",
        )

    monkeypatch.setattr(StandalonePMSAdapter, "confirm_booking", fake_confirm_booking)

    client = TestClient(create_app())
    res = client.post(
        "/api/v1/concierge/book",
        json={
            "property_id": str(PROPERTY_ID),
            "quote_id": str(quote_id),
            "guest_name": "Nomsa Khumalo",
            "guest_email": "nomsa@example.co.za",
            "channel": "web_widget",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["booking_ref"] == "BS-8821"
    assert body["status"] == "pending_deposit"
    assert "payfast" in body["payment_url"].lower()


def test_concierge_history_endpoint_returns_saved_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    mock_conn = MagicMock()
    now = datetime(2026, 7, 1, 14, 5, tzinfo=UTC)
    mock_conn.fetchrow = AsyncMock(return_value={"id": CONV_ID})
    mock_conn.fetch = AsyncMock(
        return_value=[
            {"id": MSG_ID, "role": "guest", "content": "Hi there", "created_at": now},
            {"id": MSG_ID, "role": "assistant", "content": "Sawubona!", "created_at": now},
        ]
    )

    @asynccontextmanager
    async def fake_tenant_conn(property_id, pool=None):
        yield mock_conn

    monkeypatch.setattr("concierge_api.routes.concierge.get_db_pool", lambda: MagicMock())
    monkeypatch.setattr("concierge_api.routes.concierge.tenant_connection", fake_tenant_conn)

    client = TestClient(create_app())
    res = client.get(
        "/api/v1/concierge/history",
        params={"property_id": str(PROPERTY_ID), "session_id": "web:hist-1"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["session_id"] == "web:hist-1"
    assert len(data["messages"]) == 2
    assert data["messages"][0]["role"] == "guest"
    assert data["messages"][1]["content"] == "Sawubona!"
