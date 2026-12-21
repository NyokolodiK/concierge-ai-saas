"""Standalone PostgreSQL PMS engine with RLS-enforced availability and quoting."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from secrets import randbelow
from uuid import UUID

import asyncpg

from concierge_api.db.pool import tenant_connection
from concierge_api.pms.base import PMSAdapter, PMSIntegrationError
from concierge_api.pms.ical import parse_ical_blocked_dates
from concierge_api.pms.models import (
    BookingConfirmation,
    ICalSyncResult,
    QuoteResult,
    RoomAvailability,
    StayRequest,
)
from concierge_api.pms.pricing import (
    calculate_deposit_cents,
    calculate_nightly_breakdown,
    iter_stay_dates,
)

ACTIVE_BOOKING_STATUSES = ("pending_deposit", "confirmed", "checked_in")
QUOTE_TTL_MINUTES = 30


class StandalonePMSAdapter(PMSAdapter):
    """PostgreSQL-backed room, rate, and availability engine."""

    def __init__(
        self,
        pool: asyncpg.Pool | None = None,
        conn: asyncpg.Connection | None = None,
    ) -> None:
        self._pool = pool
        self._conn = conn

    @asynccontextmanager
    async def _get_conn(self, property_id: UUID) -> AsyncIterator[asyncpg.Connection]:
        if self._conn is not None:
            yield self._conn
            return
        async with tenant_connection(property_id, pool=self._pool) as conn:
            yield conn

    async def _get_deposit_percentage(self, conn: asyncpg.Connection, property_id: UUID) -> int:
        row = await conn.fetchrow(
            "SELECT deposit_percentage FROM properties WHERE id = $1",
            property_id,
        )
        if row is None:
            raise PMSIntegrationError(f"Property {property_id} not found")
        return int(row["deposit_percentage"])

    async def _load_room_availability_context(
        self,
        conn: asyncpg.Connection,
        room_ids: list[UUID],
        check_in: date,
        check_out: date,
    ) -> tuple[dict[UUID, dict[date, int]], dict[UUID, dict[date, int]], dict[UUID, list[tuple[date, date]]]]:
        """Fetch rate overrides, blocked units, and overlapping bookings for candidate rooms."""
        if not room_ids:
            return {}, {}, {}

        override_rows = await conn.fetch(
            """
            SELECT room_id, stay_date, rate_zar_cents, blocked_units
            FROM room_rate_overrides
            WHERE room_id = ANY($1::uuid[])
              AND stay_date >= $2
              AND stay_date < $3
            """,
            room_ids,
            check_in,
            check_out,
        )

        rate_overrides: dict[UUID, dict[date, int]] = {}
        blocked_units: dict[UUID, dict[date, int]] = {}
        for row in override_rows:
            rid = row["room_id"]
            sdate = row["stay_date"]
            if row["rate_zar_cents"] is not None:
                rate_overrides.setdefault(rid, {})[sdate] = int(row["rate_zar_cents"])
            if row["blocked_units"]:
                blocked_units.setdefault(rid, {})[sdate] = int(row["blocked_units"])

        booking_rows = await conn.fetch(
            """
            SELECT room_id, check_in, check_out
            FROM bookings
            WHERE room_id = ANY($1::uuid[])
              AND status = ANY($2::text[])
              AND check_in < $4
              AND check_out > $3
            """,
            room_ids,
            list(ACTIVE_BOOKING_STATUSES),
            check_in,
            check_out,
        )

        bookings_by_room: dict[UUID, list[tuple[date, date]]] = {}
        for row in booking_rows:
            bookings_by_room.setdefault(row["room_id"], []).append((row["check_in"], row["check_out"]))

        return rate_overrides, blocked_units, bookings_by_room

    @staticmethod
    def _min_available_units(
        total_units: int,
        stay_dates: list[date],
        room_blocked: dict[date, int],
        room_bookings: list[tuple[date, date]],
    ) -> int:
        min_units = total_units
        for stay_date in stay_dates:
            booked_count = sum(1 for b_in, b_out in room_bookings if b_in <= stay_date < b_out)
            blocked_count = room_blocked.get(stay_date, 0)
            available_on_night = max(0, total_units - booked_count - blocked_count)
            if available_on_night < min_units:
                min_units = available_on_night
        return min_units

    async def check_availability(
        self,
        property_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> list[RoomAvailability]:
        stay = StayRequest(check_in=check_in, check_out=check_out, guests=guests)
        stay_dates = iter_stay_dates(stay.check_in, stay.check_out)

        async with self._get_conn(property_id) as conn:
            deposit_pct = await self._get_deposit_percentage(conn, property_id)
            room_rows = await conn.fetch(
                """
                SELECT id, code, name, description, max_guests, total_units,
                       base_rate_zar_cents, weekend_rate_zar_cents, perks, image_url
                FROM rooms
                WHERE is_active = true AND max_guests >= $1
                ORDER BY base_rate_zar_cents ASC
                """,
                stay.guests,
            )
            if not room_rows:
                return []

            room_ids = [row["id"] for row in room_rows]
            rate_overrides, blocked_units, bookings_by_room = (
                await self._load_room_availability_context(conn, room_ids, stay.check_in, stay.check_out)
            )

            results: list[RoomAvailability] = []
            for row in room_rows:
                rid = row["id"]
                available_units = self._min_available_units(
                    total_units=int(row["total_units"]),
                    stay_dates=stay_dates,
                    room_blocked=blocked_units.get(rid, {}),
                    room_bookings=bookings_by_room.get(rid, []),
                )
                if available_units <= 0:
                    continue

                breakdown = calculate_nightly_breakdown(
                    check_in=stay.check_in,
                    check_out=stay.check_out,
                    base_rate_zar_cents=int(row["base_rate_zar_cents"]),
                    weekend_rate_zar_cents=int(row["weekend_rate_zar_cents"]),
                    rate_overrides=rate_overrides.get(rid),
                )
                total_cents = sum(night.rate_zar_cents for night in breakdown)
                deposit_cents = calculate_deposit_cents(total_cents, deposit_pct)
                nights = len(breakdown)

                results.append(
                    RoomAvailability(
                        room_id=rid,
                        code=row["code"],
                        name=row["name"],
                        description=row["description"],
                        max_guests=int(row["max_guests"]),
                        available_units=available_units,
                        nights=nights,
                        nightly_rate_zar_cents=total_cents // nights,
                        total_zar_cents=total_cents,
                        deposit_zar_cents=deposit_cents,
                        deposit_percentage=deposit_pct,
                        perks=list(row["perks"] or []),
                        image_url=row["image_url"],
                    )
                )
            return results

    async def calculate_quote(
        self,
        property_id: UUID,
        session_id: str,
        room_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> QuoteResult:
        stay = StayRequest(check_in=check_in, check_out=check_out, guests=guests)
        stay_dates = iter_stay_dates(stay.check_in, stay.check_out)

        async with self._get_conn(property_id) as conn:
            deposit_pct = await self._get_deposit_percentage(conn, property_id)
            room_row = await conn.fetchrow(
                """
                SELECT id, name, max_guests, total_units,
                       base_rate_zar_cents, weekend_rate_zar_cents
                FROM rooms
                WHERE id = $1 AND is_active = true
                """,
                room_id,
            )
            if room_row is None:
                raise PMSIntegrationError("Selected room was not found or is inactive.")
            if int(room_row["max_guests"]) < stay.guests:
                raise PMSIntegrationError(
                    f"Room {room_row['name']} accommodates up to {room_row['max_guests']} guests."
                )

            rate_overrides, blocked_units, bookings_by_room = (
                await self._load_room_availability_context(conn, [room_id], stay.check_in, stay.check_out)
            )
            available_units = self._min_available_units(
                total_units=int(room_row["total_units"]),
                stay_dates=stay_dates,
                room_blocked=blocked_units.get(room_id, {}),
                room_bookings=bookings_by_room.get(room_id, []),
            )
            if available_units <= 0:
                raise PMSIntegrationError(
                    f"{room_row['name']} is no longer available for {stay.check_in} to {stay.check_out}."
                )

            breakdown = calculate_nightly_breakdown(
                check_in=stay.check_in,
                check_out=stay.check_out,
                base_rate_zar_cents=int(room_row["base_rate_zar_cents"]),
                weekend_rate_zar_cents=int(room_row["weekend_rate_zar_cents"]),
                rate_overrides=rate_overrides.get(room_id),
            )
            subtotal_cents = sum(night.rate_zar_cents for night in breakdown)
            deposit_cents = calculate_deposit_cents(subtotal_cents, deposit_pct)
            nights = len(breakdown)
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=QUOTE_TTL_MINUTES)

            quote_row = await conn.fetchrow(
                """
                INSERT INTO quotes (
                    property_id, session_id, room_id, check_in, check_out,
                    guests, nights, subtotal_zar_cents, deposit_zar_cents,
                    currency, status, expires_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'ZAR', 'pending', $10)
                RETURNING id, expires_at
                """,
                property_id,
                session_id,
                room_id,
                stay.check_in,
                stay.check_out,
                stay.guests,
                nights,
                subtotal_cents,
                deposit_cents,
                expires_at,
            )

            return QuoteResult(
                quote_id=quote_row["id"],
                property_id=property_id,
                room_id=room_id,
                room_name=room_row["name"],
                check_in=stay.check_in,
                check_out=stay.check_out,
                guests=stay.guests,
                nights=nights,
                nightly_breakdown=breakdown,
                subtotal_zar_cents=subtotal_cents,
                deposit_zar_cents=deposit_cents,
                deposit_percentage=deposit_pct,
                expires_at=quote_row["expires_at"],
            )

    async def confirm_booking(
        self,
        property_id: UUID,
        quote_id: UUID,
        channel: str,
        guest_name: str,
        guest_email: str | None = None,
        guest_phone: str | None = None,
        payfast_payment_id: str | None = None,
    ) -> BookingConfirmation:
        async with self._get_conn(property_id) as conn:
            quote_row = await conn.fetchrow(
                """
                SELECT id, room_id, check_in, check_out, guests,
                       subtotal_zar_cents, deposit_zar_cents, status, expires_at
                FROM quotes
                WHERE id = $1
                """,
                quote_id,
            )
            if quote_row is None:
                raise PMSIntegrationError("Quote not found.")
            if quote_row["status"] in ("expired", "cancelled"):
                raise PMSIntegrationError(f"Quote is {quote_row['status']}.")
            if quote_row["expires_at"] < datetime.now(timezone.utc) and payfast_payment_id is None:
                raise PMSIntegrationError("Quote has expired. Please request a fresh quote.")

            deposit_paid = payfast_payment_id is not None
            booking_status = "confirmed" if deposit_paid else "pending_deposit"
            quote_status = "paid" if deposit_paid else "payment_initiated"
            booking_ref = f"#BK-{1000 + randbelow(9000)}"

            booking_row = await conn.fetchrow(
                """
                INSERT INTO bookings (
                    property_id, booking_ref, quote_id, room_id, channel,
                    guest_name, guest_email, guest_phone, check_in, check_out,
                    guests, total_zar_cents, deposit_zar_cents, deposit_paid,
                    payfast_payment_id, status
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
                RETURNING id, booking_ref, status
                """,
                property_id,
                booking_ref,
                quote_id,
                quote_row["room_id"],
                channel,
                guest_name,
                guest_email,
                guest_phone,
                quote_row["check_in"],
                quote_row["check_out"],
                quote_row["guests"],
                quote_row["subtotal_zar_cents"],
                quote_row["deposit_zar_cents"],
                deposit_paid,
                payfast_payment_id,
                booking_status,
            )

            await conn.execute(
                "UPDATE quotes SET status = $1 WHERE id = $2",
                quote_status,
                quote_id,
            )

            return BookingConfirmation(
                booking_id=booking_row["id"],
                booking_ref=booking_row["booking_ref"],
                property_id=property_id,
                room_id=quote_row["room_id"],
                check_in=quote_row["check_in"],
                check_out=quote_row["check_out"],
                guests=int(quote_row["guests"]),
                total_zar_cents=int(quote_row["subtotal_zar_cents"]),
                deposit_zar_cents=int(quote_row["deposit_zar_cents"]),
                deposit_paid=deposit_paid,
                status=booking_row["status"],
                payfast_payment_id=payfast_payment_id,
            )

    async def sync_ical(
        self,
        property_id: UUID,
        room_id: UUID,
        ical_text: str,
    ) -> ICalSyncResult:
        events_parsed, blocked_dates = parse_ical_blocked_dates(ical_text)
        if not blocked_dates:
            return ICalSyncResult(room_id=room_id, events_parsed=events_parsed, dates_blocked=0)

        async with self._get_conn(property_id) as conn:
            for stay_date in blocked_dates:
                await conn.execute(
                    """
                    INSERT INTO room_rate_overrides (property_id, room_id, stay_date, blocked_units, source)
                    VALUES ($1, $2, $3, 1, 'ical')
                    ON CONFLICT (room_id, stay_date)
                    DO UPDATE SET
                        blocked_units = GREATEST(room_rate_overrides.blocked_units, 1),
                        source = 'ical'
                    """,
                    property_id,
                    room_id,
                    stay_date,
                )

        return ICalSyncResult(
            room_id=room_id,
            events_parsed=events_parsed,
            dates_blocked=len(blocked_dates),
        )
