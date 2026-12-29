"""Unit tests for PMS pricing, iCal parsing, StandalonePMSAdapter, and NightsBridge stub."""

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from concierge_api.pms import (
    NightsBridgeAdapter,
    PMSIntegrationError,
    StandalonePMSAdapter,
    get_pms_adapter,
)
from concierge_api.pms.ical import parse_ical_blocked_dates
from concierge_api.pms.models import StayRequest
from concierge_api.pms.pricing import (
    calculate_deposit_cents,
    calculate_nightly_breakdown,
    format_zar,
)

PROPERTY_ID = UUID("11111111-1111-1111-1111-111111111111")
ROOM_ID = UUID("aaaa1111-1111-1111-1111-111111111111")


def test_stay_request_rejects_invalid_dates_and_guests() -> None:
    with pytest.raises(ValueError, match="check_out must be after check_in"):
        StayRequest(check_in=date(2026, 7, 10), check_out=date(2026, 7, 10), guests=2)

    with pytest.raises(ValueError):
        StayRequest(check_in=date(2026, 7, 10), check_out=date(2026, 7, 12), guests=0)


def test_deterministic_zar_weekday_weekend_and_override_pricing() -> None:
    # 2026-07-09 (Thu, weekday), 2026-07-10 (Fri, weekend), 2026-07-11 (Sat, weekend)
    breakdown = calculate_nightly_breakdown(
        check_in=date(2026, 7, 9),
        check_out=date(2026, 7, 12),
        base_rate_zar_cents=480000,
        weekend_rate_zar_cents=560000,
        rate_overrides={date(2026, 7, 11): 620000},
    )
    assert len(breakdown) == 3
    assert breakdown[0].rate_zar_cents == 480000
    assert breakdown[0].is_weekend is False
    assert breakdown[1].rate_zar_cents == 560000
    assert breakdown[1].is_weekend is True
    assert breakdown[2].rate_zar_cents == 620000
    assert breakdown[2].is_override is True

    subtotal = sum(n.rate_zar_cents for n in breakdown)
    assert subtotal == 1660000
    assert calculate_deposit_cents(subtotal, 50) == 830000
    assert format_zar(subtotal) == "R16,600"
    assert format_zar(480050) == "R4,800.50"


def test_parse_ical_blocked_dates() -> None:
    ical = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
DTSTART;VALUE=DATE:20260801
DTEND;VALUE=DATE:20260804
SUMMARY:Reserved
END:VEVENT
BEGIN:VEVENT
DTSTART:20260810T140000Z
DTEND:20260812T100000Z
SUMMARY:OTA Block
END:VEVENT
END:VCALENDAR"""

    events, dates = parse_ical_blocked_dates(ical)
    assert events == 2
    assert dates == [
        date(2026, 8, 1),
        date(2026, 8, 2),
        date(2026, 8, 3),
        date(2026, 8, 10),
        date(2026, 8, 11),
    ]


@pytest.mark.asyncio
async def test_standalone_pms_check_availability_respects_bookings_and_blocks() -> None:
    conn = MagicMock()
    conn.fetchrow = AsyncMock(return_value={"deposit_percentage": 50})
    conn.fetch = AsyncMock(
        side_effect=[
            # rooms
            [
                {
                    "id": ROOM_ID,
                    "code": "LUX-CHALET",
                    "name": "Luxury Bushveld Chalet",
                    "description": "Private suite",
                    "max_guests": 2,
                    "total_units": 2,
                    "base_rate_zar_cents": 480000,
                    "weekend_rate_zar_cents": 560000,
                    "perks": ["Private plunge pool"],
                    "image_url": None,
                }
            ],
            # room_rate_overrides
            [
                {
                    "room_id": ROOM_ID,
                    "stay_date": date(2026, 7, 10),
                    "rate_zar_cents": None,
                    "blocked_units": 1,
                }
            ],
            # bookings (1 unit already booked on 2026-07-10 -> 2 - 1 - 1 = 0 available)
            [
                {
                    "room_id": ROOM_ID,
                    "check_in": date(2026, 7, 10),
                    "check_out": date(2026, 7, 12),
                }
            ],
        ]
    )

    adapter = StandalonePMSAdapter(conn=conn)
    rooms = await adapter.check_availability(
        property_id=PROPERTY_ID,
        check_in=date(2026, 7, 10),
        check_out=date(2026, 7, 12),
        guests=2,
    )
    assert rooms == []


@pytest.mark.asyncio
async def test_standalone_pms_calculate_quote_persists_exact_zar() -> None:
    quote_uuid = UUID("99999999-9999-9999-9999-999999999999")
    expires = datetime(2026, 7, 1, 12, 30, tzinfo=UTC)

    conn = MagicMock()
    conn.fetchrow = AsyncMock(
        side_effect=[
            {"deposit_percentage": 50},
            {
                "id": ROOM_ID,
                "name": "Luxury Bushveld Chalet",
                "max_guests": 2,
                "total_units": 4,
                "base_rate_zar_cents": 480000,
                "weekend_rate_zar_cents": 560000,
            },
            {"id": quote_uuid, "expires_at": expires},
        ]
    )
    conn.fetch = AsyncMock(side_effect=[[], []])

    adapter = StandalonePMSAdapter(conn=conn)
    quote = await adapter.calculate_quote(
        property_id=PROPERTY_ID,
        session_id="sess-123",
        room_id=ROOM_ID,
        check_in=date(2026, 7, 10),  # Fri
        check_out=date(2026, 7, 12),  # Sun (2 weekend nights)
        guests=2,
    )
    assert quote.quote_id == quote_uuid
    assert quote.nights == 2
    assert quote.subtotal_zar_cents == 1120000
    assert quote.deposit_zar_cents == 560000


@pytest.mark.asyncio
async def test_nightsbridge_stub_and_factory() -> None:
    adapter = get_pms_adapter("nightsbridge")
    assert isinstance(adapter, NightsBridgeAdapter)
    with pytest.raises(PMSIntegrationError, match="NightsBridge partner credentials"):
        await adapter.check_availability(PROPERTY_ID, date(2026, 7, 10), date(2026, 7, 12), 2)

    assert isinstance(get_pms_adapter("standalone"), StandalonePMSAdapter)
    with pytest.raises(PMSIntegrationError, match="Unsupported PMS provider"):
        get_pms_adapter("unknown_pms")


@pytest.mark.asyncio
async def test_nightsbridge_http_adapter_availability_quote_booking_and_ical() -> None:
    import json

    import httpx

    quote_id = UUID("bbbb1111-1111-1111-1111-111111111111")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/availability"):
            return httpx.Response(
                200,
                json={
                    "deposit_percentage": 50,
                    "rooms": [
                        {
                            "room_id": str(ROOM_ID),
                            "code": "NB-VILLA",
                            "name": "NightsBridge Villa",
                            "max_guests": 4,
                            "available_units": 2,
                            "total_zar_cents": 960000,
                        }
                    ],
                },
            )
        if request.url.path.endswith("/quotes"):
            return httpx.Response(
                200,
                json={
                    "quote_id": str(quote_id),
                    "room_name": "NightsBridge Villa",
                    "subtotal_zar_cents": 960000,
                    "deposit_percentage": 50,
                },
            )
        if request.url.path.endswith("/bookings"):
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={
                    "booking_id": str(quote_id),
                    "booking_ref": "NB-778899",
                    "room_id": str(ROOM_ID),
                    "check_in": "2026-07-10",
                    "check_out": "2026-07-12",
                    "guests": 2,
                    "total_zar_cents": 960000,
                    "deposit_zar_cents": 480000,
                    "deposit_paid": True,
                    "status": "confirmed",
                    "payfast_payment_id": body["payfast_payment_id"],
                },
            )
        if request.url.path.endswith("/ical-sync"):
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(500, text="server error")

    adapter = NightsBridgeAdapter(
        bbid="BB-1234",
        api_key="nb-secret-key",
        transport=httpx.MockTransport(handler),
    )

    rooms = await adapter.check_availability(PROPERTY_ID, date(2026, 7, 10), date(2026, 7, 12), 2)
    assert len(rooms) == 1
    assert rooms[0].total_zar_cents == 960000
    assert rooms[0].deposit_zar_cents == 480000

    quote = await adapter.calculate_quote(
        PROPERTY_ID, "sess-nb", ROOM_ID, date(2026, 7, 10), date(2026, 7, 12), 2
    )
    assert quote.quote_id == quote_id
    assert quote.subtotal_zar_cents == 960000

    booking = await adapter.confirm_booking(
        PROPERTY_ID, quote_id, "whatsapp", "Sipho Dlamini", payfast_payment_id="PF-999"
    )
    assert booking.booking_ref == "NB-778899"
    assert booking.deposit_paid is True

    ical = await adapter.sync_ical(
        PROPERTY_ID,
        ROOM_ID,
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nDTSTART:20260715\nDTEND:20260717\nEND:VEVENT\nEND:VCALENDAR",
    )
    assert ical.dates_blocked == 2


@pytest.mark.asyncio
async def test_nightsbridge_sample_mode_returns_sa_lodge_rooms_without_credentials() -> None:
    adapter = get_pms_adapter("nightsbridge_sample")
    rooms = await adapter.check_availability(PROPERTY_ID, date(2026, 7, 10), date(2026, 7, 12), 2)
    assert len(rooms) == 2
    assert rooms[0].code == "BS-SAVANNA"
    assert rooms[0].total_zar_cents == 960000

    large_group_rooms = await adapter.check_availability(
        PROPERTY_ID, date(2026, 7, 10), date(2026, 7, 12), 4
    )
    assert len(large_group_rooms) == 1
    assert large_group_rooms[0].code == "BS-VILLA"
