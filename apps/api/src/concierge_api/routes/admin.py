"""Authenticated Property Admin API endpoints scoped by property_id via RLS."""

import hmac
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from secrets import randbelow
from typing import Annotated, Any
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from concierge_api.agent.guardrails import redact_popia_pii
from concierge_api.agent.rag import GeminiEmbeddingClient
from concierge_api.config import get_settings
from concierge_api.db.pool import tenant_connection
from concierge_api.pms.pricing import calculate_deposit_cents, calculate_nightly_breakdown

DEFAULT_PROPERTY_ID = UUID("11111111-1111-1111-1111-111111111111")

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def require_admin_key(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> str:
    """Validate X-Admin-Key header using constant-time comparison."""
    expected = get_settings().admin_api_key
    if not x_admin_key or not hmac.compare_digest(x_admin_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Key")
    return x_admin_key


@asynccontextmanager
async def _admin_conn(
    property_id: UUID,
    conn_override: asyncpg.Connection | None = None,
) -> AsyncIterator[asyncpg.Connection]:
    if conn_override is not None:
        yield conn_override
        return
    async with tenant_connection(property_id) as conn:
        yield conn


def get_conn_override() -> asyncpg.Connection | None:
    """FastAPI dependency override hook for unit tests."""
    return None


PropertyIdParam = Annotated[UUID, Query()]
ConnOverrideDep = Annotated[asyncpg.Connection | None, Depends(get_conn_override)]


class StaffReplyRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class TakeoverRequest(BaseModel):
    status: str = Field(pattern="^(ai_active|human_takeover|needs_human|resolved)$")


class CreateKnowledgeRequest(BaseModel):
    category: str = Field(min_length=2, max_length=60)
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=5, max_length=8000)


class CreateManualBookingRequest(BaseModel):
    room_id: UUID
    guest_name: str = Field(min_length=2, max_length=120)
    guest_email: str | None = Field(default=None, max_length=180)
    guest_phone: str | None = Field(default=None, max_length=40)
    check_in: date
    check_out: date
    guests: int = Field(gt=0, le=20)
    deposit_paid: bool = False
    notes: str | None = Field(default=None, max_length=1000)


class UpdateBookingStatusRequest(BaseModel):
    status: str = Field(pattern="^(pending_deposit|confirmed|cancelled|checked_in|completed)$")
    deposit_paid: bool | None = None


class UpdateChannelsRequest(BaseModel):
    lodge_name: str = Field(min_length=2, max_length=160)
    whatsapp_number: str = Field(min_length=5, max_length=40)
    whatsapp_phone_number_id: str = Field(min_length=3, max_length=60)
    supported_languages: list[str] = Field(min_length=1)
    widget_theme: str = Field(pattern="^(light|dark)$")
    widget_greeting: str = Field(min_length=2, max_length=500)


@router.get("/overview", dependencies=[Depends(require_admin_key)])
async def get_admin_overview(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Return live KPIs, channel split, and recent bookings for the property."""
    async with _admin_conn(property_id, conn_override) as conn:
        booking_stats = await conn.fetchrow(
            """
            SELECT
                COALESCE(SUM(total_zar_cents) FILTER (WHERE status IN ('confirmed', 'checked_in')), 0)::bigint AS direct_total_cents,
                COALESCE(SUM(total_zar_cents) FILTER (WHERE channel = 'whatsapp' AND status IN ('confirmed', 'checked_in')), 0)::bigint AS whatsapp_cents,
                COALESCE(SUM(total_zar_cents) FILTER (WHERE channel = 'web_widget' AND status IN ('confirmed', 'checked_in')), 0)::bigint AS widget_cents,
                COUNT(*)::int AS total_bookings
            FROM bookings
            """
        )
        conv_stats = await conn.fetchrow(
            """
            SELECT
                COUNT(*)::int AS total_conversations,
                COUNT(*) FILTER (WHERE status = 'needs_human')::int AS active_escalations
            FROM conversations
            """
        )
        recent_rows = await conn.fetch(
            """
            SELECT b.id, b.booking_ref, b.guest_name, b.channel, b.check_in, b.check_out,
                   b.total_zar_cents, b.deposit_zar_cents, b.deposit_paid, b.status,
                   r.name AS room_name
            FROM bookings b
            LEFT JOIN rooms r ON r.id = b.room_id
            ORDER BY b.created_at DESC
            LIMIT 10
            """
        )

    direct_cents = int(booking_stats["direct_total_cents"]) if booking_stats else 0
    total_convs = int(conv_stats["total_conversations"]) if conv_stats else 0
    escalations = int(conv_stats["active_escalations"]) if conv_stats else 0
    ai_resolution_rate = (
        round(((total_convs - escalations) / total_convs) * 100, 1) if total_convs > 0 else 100.0
    )

    return {
        "property_id": str(property_id),
        "direct_bookings_mtd_zar_cents": direct_cents,
        "ota_commission_saved_zar_cents": round(direct_cents * 0.15),
        "ai_resolution_rate": ai_resolution_rate,
        "active_escalations": escalations,
        "channel_split": {
            "whatsapp_zar_cents": int(booking_stats["whatsapp_cents"]) if booking_stats else 0,
            "widget_zar_cents": int(booking_stats["widget_cents"]) if booking_stats else 0,
        },
        "recent_bookings": [
            {
                "id": str(r["id"]),
                "booking_ref": r["booking_ref"],
                "guest_name": r["guest_name"],
                "room_name": r["room_name"] or "Suite",
                "channel": r["channel"],
                "check_in": r["check_in"].isoformat(),
                "check_out": r["check_out"].isoformat(),
                "total_zar_cents": int(r["total_zar_cents"]),
                "deposit_zar_cents": int(r["deposit_zar_cents"]),
                "deposit_paid": bool(r["deposit_paid"]),
                "status": r["status"],
            }
            for r in recent_rows
        ],
    }


@router.get("/bookings", dependencies=[Depends(require_admin_key)])
async def list_admin_bookings(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """List property bookings."""
    async with _admin_conn(property_id, conn_override) as conn:
        rows = await conn.fetch(
            """
            SELECT b.id, b.booking_ref, b.guest_name, b.channel, b.check_in, b.check_out,
                   b.total_zar_cents, b.deposit_zar_cents, b.deposit_paid, b.status,
                   r.name AS room_name
            FROM bookings b
            LEFT JOIN rooms r ON r.id = b.room_id
            ORDER BY b.created_at DESC
            LIMIT 50
            """
        )
    return {
        "bookings": [
            {
                "id": str(r["id"]),
                "booking_ref": r["booking_ref"],
                "guest_name": r["guest_name"],
                "room_name": r["room_name"] or "Suite",
                "channel": r["channel"],
                "check_in": r["check_in"].isoformat(),
                "check_out": r["check_out"].isoformat(),
                "total_zar_cents": int(r["total_zar_cents"]),
                "deposit_zar_cents": int(r["deposit_zar_cents"]),
                "deposit_paid": bool(r["deposit_paid"]),
                "status": r["status"],
            }
            for r in rows
        ]
    }


@router.get("/inbox", dependencies=[Depends(require_admin_key)])
async def list_admin_inbox(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """List recent guest conversations and their messages."""
    async with _admin_conn(property_id, conn_override) as conn:
        conv_rows = await conn.fetch(
            """
            SELECT id, session_id, channel, guest_name, status, last_message_at AS updated_at
            FROM conversations
            ORDER BY last_message_at DESC
            LIMIT 30
            """
        )
        msg_rows = await conn.fetch(
            """
            SELECT id, conversation_id, role, content, created_at
            FROM messages
            ORDER BY created_at ASC
            LIMIT 200
            """
        )

    messages_by_conv: dict[str, list[dict[str, Any]]] = {}
    for m in msg_rows:
        cid = str(m["conversation_id"])
        messages_by_conv.setdefault(cid, []).append(
            {
                "id": str(m["id"]),
                "role": m["role"],
                "content": m["content"],
                "timestamp": m["created_at"].isoformat(),
            }
        )

    return {
        "conversations": [
            {
                "id": str(c["id"]),
                "session_id": c["session_id"],
                "channel": c["channel"],
                "guest_name": c["guest_name"] or "Guest",
                "status": c["status"],
                "updated_at": c["updated_at"].isoformat(),
                "messages": messages_by_conv.get(str(c["id"]), []),
            }
            for c in conv_rows
        ]
    }


@router.post("/inbox/{session_id}/reply", dependencies=[Depends(require_admin_key)])
async def send_staff_reply(
    session_id: str,
    body: StaffReplyRequest,
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Send a staff message in an existing conversation and mark it human_takeover."""
    safe_content, _ = redact_popia_pii(body.content)
    async with _admin_conn(property_id, conn_override) as conn:
        conv = await conn.fetchrow(
            "SELECT id FROM conversations WHERE session_id = $1",
            session_id,
        )
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found")

        await conn.execute(
            """
            UPDATE conversations
            SET status = 'human_takeover', last_message_at = now()
            WHERE id = $1
            """,
            conv["id"],
        )
        msg_row = await conn.fetchrow(
            """
            INSERT INTO messages (property_id, conversation_id, role, content)
            VALUES ($1, $2, 'staff', $3)
            RETURNING id, created_at
            """,
            property_id,
            conv["id"],
            safe_content,
        )

    return {
        "status": "sent",
        "session_id": session_id,
        "message_id": str(msg_row["id"]) if msg_row else None,
        "content": safe_content,
    }


@router.post("/inbox/{session_id}/takeover", dependencies=[Depends(require_admin_key)])
async def update_conversation_status(
    session_id: str,
    body: TakeoverRequest,
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Update conversation takeover/resolution status."""
    async with _admin_conn(property_id, conn_override) as conn:
        row = await conn.fetchrow(
            """
            UPDATE conversations
            SET status = $1, last_message_at = now()
            WHERE session_id = $2
            RETURNING id, status
            """,
            body.status,
            session_id,
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
    return {"session_id": session_id, "status": row["status"]}


@router.get("/knowledge", dependencies=[Depends(require_admin_key)])
async def list_knowledge_chunks(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """List property knowledge chunks."""
    async with _admin_conn(property_id, conn_override) as conn:
        rows = await conn.fetch(
            """
            SELECT id, category, title, content, token_count, updated_at
            FROM knowledge_chunks
            ORDER BY updated_at DESC
            LIMIT 100
            """
        )
    return {
        "chunks": [
            {
                "id": str(r["id"]),
                "category": r["category"],
                "title": r["title"],
                "content": r["content"],
                "token_count": int(r["token_count"]),
                "updated_at": r["updated_at"].isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/knowledge", dependencies=[Depends(require_admin_key)])
async def create_knowledge_chunk(
    body: CreateKnowledgeRequest,
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Insert a new knowledge chunk and generate its Gemini pgvector embedding when configured."""
    settings = get_settings()
    embedder = GeminiEmbeddingClient(api_key=settings.gemini_api_key)
    embedding = await embedder.embed(f"{body.title}\n{body.content}")
    vector_literal = (
        "[" + ",".join(f"{v:.8f}" for v in embedding) + "]" if embedding is not None else None
    )
    token_count = len(body.content.split())

    async with _admin_conn(property_id, conn_override) as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO knowledge_chunks (property_id, category, title, content, token_count, embedding)
            VALUES ($1, $2, $3, $4, $5, $6::vector)
            RETURNING id, created_at
            """,
            property_id,
            body.category,
            body.title,
            body.content,
            token_count,
            vector_literal,
        )

    return {
        "id": str(row["id"]) if row else None,
        "category": body.category,
        "title": body.title,
        "embedded": embedding is not None,
    }


@router.get("/rooms", dependencies=[Depends(require_admin_key)])
async def list_admin_rooms(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """List rooms and ZAR rates for the property."""
    async with _admin_conn(property_id, conn_override) as conn:
        rows = await conn.fetch(
            """
            SELECT id, code, name, description, max_guests, total_units,
                   base_rate_zar_cents, weekend_rate_zar_cents, perks, is_active
            FROM rooms
            ORDER BY base_rate_zar_cents ASC
            """
        )
    return {
        "rooms": [
            {
                "id": str(r["id"]),
                "code": r["code"],
                "name": r["name"],
                "description": r["description"],
                "max_guests": int(r["max_guests"]),
                "total_units": int(r["total_units"]),
                "base_rate_zar_cents": int(r["base_rate_zar_cents"]),
                "weekend_rate_zar_cents": int(r["weekend_rate_zar_cents"]),
                "perks": list(r["perks"] or []),
                "is_active": bool(r["is_active"]),
            }
            for r in rows
        ]
    }


@router.post("/bookings", dependencies=[Depends(require_admin_key)])
async def create_admin_booking(
    body: CreateManualBookingRequest,
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Create a manual admin booking with deterministic server-side ZAR pricing."""
    if body.check_out <= body.check_in:
        raise HTTPException(status_code=400, detail="check_out must be after check_in")

    async with _admin_conn(property_id, conn_override) as conn:
        room = await conn.fetchrow(
            """
            SELECT id, name, max_guests, base_rate_zar_cents, weekend_rate_zar_cents
            FROM rooms
            WHERE id = $1
            """,
            body.room_id,
        )
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if body.guests > int(room["max_guests"]):
            raise HTTPException(status_code=400, detail="Guest count exceeds room max_guests")

        prop = await conn.fetchrow(
            "SELECT deposit_percentage FROM properties WHERE id = $1",
            property_id,
        )
        deposit_pct = int(prop["deposit_percentage"]) if prop else 50
        nights = calculate_nightly_breakdown(
            check_in=body.check_in,
            check_out=body.check_out,
            base_rate_zar_cents=int(room["base_rate_zar_cents"]),
            weekend_rate_zar_cents=int(room["weekend_rate_zar_cents"]),
        )
        total_cents = sum(n.rate_zar_cents for n in nights)
        deposit_cents = calculate_deposit_cents(total_cents, deposit_pct)
        booking_ref = f"BS-{1000 + randbelow(9000)}"
        status = "confirmed" if body.deposit_paid else "pending_deposit"

        row = await conn.fetchrow(
            """
            INSERT INTO bookings (
                property_id, booking_ref, room_id, channel, guest_name, guest_email,
                guest_phone, check_in, check_out, guests, total_zar_cents,
                deposit_zar_cents, deposit_paid, status, notes
            )
            VALUES ($1, $2, $3, 'admin_manual', $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            RETURNING id, booking_ref, status
            """,
            property_id,
            booking_ref,
            body.room_id,
            body.guest_name,
            body.guest_email,
            body.guest_phone,
            body.check_in,
            body.check_out,
            body.guests,
            total_cents,
            deposit_cents,
            body.deposit_paid,
            status,
            body.notes,
        )

    return {
        "id": str(row["id"]) if row else None,
        "booking_ref": row["booking_ref"] if row else booking_ref,
        "room_name": room["name"],
        "total_zar_cents": total_cents,
        "deposit_zar_cents": deposit_cents,
        "deposit_paid": body.deposit_paid,
        "status": row["status"] if row else status,
    }


@router.patch("/bookings/{booking_id}/status", dependencies=[Depends(require_admin_key)])
async def update_admin_booking_status(
    booking_id: UUID,
    body: UpdateBookingStatusRequest,
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Update booking status and optional deposit_paid flag."""
    async with _admin_conn(property_id, conn_override) as conn:
        row = await conn.fetchrow(
            """
            UPDATE bookings
            SET status = $1,
                deposit_paid = COALESCE($2, deposit_paid),
                updated_at = now()
            WHERE id = $3
            RETURNING id, booking_ref, status, deposit_paid
            """,
            body.status,
            body.deposit_paid,
            booking_id,
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Booking not found")
    return {
        "id": str(row["id"]),
        "booking_ref": row["booking_ref"],
        "status": row["status"],
        "deposit_paid": bool(row["deposit_paid"]),
    }


@router.get("/channels", dependencies=[Depends(require_admin_key)])
async def get_admin_channels(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Return property channel and widget configuration."""
    async with _admin_conn(property_id, conn_override) as conn:
        prop = await conn.fetchrow(
            """
            SELECT name, whatsapp_number, whatsapp_phone_number_id,
                   supported_languages, widget_config, pms_provider
            FROM properties
            WHERE id = $1
            """,
            property_id,
        )
        if prop is None:
            raise HTTPException(status_code=404, detail="Property not found")

    raw_cfg = prop["widget_config"]
    widget_cfg = json.loads(raw_cfg) if isinstance(raw_cfg, str) else dict(raw_cfg or {})
    return {
        "property_id": str(property_id),
        "lodge_name": prop["name"],
        "whatsapp_number": prop["whatsapp_number"] or "",
        "whatsapp_phone_number_id": prop["whatsapp_phone_number_id"] or "",
        "supported_languages": list(prop["supported_languages"] or []),
        "widget_theme": widget_cfg.get("theme", "light"),
        "widget_greeting": widget_cfg.get("greeting", ""),
        "pms_provider": prop["pms_provider"],
    }


@router.put("/channels", dependencies=[Depends(require_admin_key)])
async def update_admin_channels(
    body: UpdateChannelsRequest,
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Persist property channel and widget settings."""
    widget_cfg = json.dumps({"theme": body.widget_theme, "greeting": body.widget_greeting})
    async with _admin_conn(property_id, conn_override) as conn:
        row = await conn.fetchrow(
            """
            UPDATE properties
            SET name = $1,
                whatsapp_number = $2,
                whatsapp_phone_number_id = $3,
                supported_languages = $4,
                widget_config = $5::jsonb,
                updated_at = now()
            WHERE id = $6
            RETURNING id, name
            """,
            body.lodge_name,
            body.whatsapp_number,
            body.whatsapp_phone_number_id,
            body.supported_languages,
            widget_cfg,
            property_id,
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Property not found")
    return {"status": "saved", "property_id": str(row["id"]), "lodge_name": row["name"]}


@router.get("/guardrails", dependencies=[Depends(require_admin_key)])
async def list_admin_guardrails(
    property_id: PropertyIdParam = DEFAULT_PROPERTY_ID,
    conn_override: ConnOverrideDep = None,
) -> dict[str, Any]:
    """Return guardrail audit logs and summary counts."""
    async with _admin_conn(property_id, conn_override) as conn:
        rows = await conn.fetch(
            """
            SELECT id, channel, event_type, severity, redacted_snippet, action_taken, created_at
            FROM guardrail_audit_logs
            ORDER BY created_at DESC
            LIMIT 50
            """
        )
    logs = [
        {
            "id": str(r["id"]),
            "timestamp": r["created_at"].strftime("%Y-%m-%d %H:%M"),
            "channel": r["channel"],
            "event_type": r["event_type"],
            "severity": r["severity"],
            "snippet": r["redacted_snippet"] or "",
            "action_taken": r["action_taken"],
        }
        for r in rows
    ]
    counts: dict[str, int] = {}
    for entry in logs:
        et = entry["event_type"]
        counts[et] = counts.get(et, 0) + 1
    return {"logs": logs, "counts": counts}
