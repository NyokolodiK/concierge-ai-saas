"""NightsBridge PMSAdapter HTTP client (South Africa's leading lodge PMS)."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

import httpx

from concierge_api.pms.base import PMSAdapter, PMSIntegrationError
from concierge_api.pms.ical import parse_ical_blocked_dates
from concierge_api.pms.models import (
    BookingConfirmation,
    ICalSyncResult,
    NightlyRate,
    QuoteResult,
    RoomAvailability,
    StayRequest,
)
from concierge_api.pms.pricing import calculate_deposit_cents, iter_stay_dates

_NIGHTSBRIDGE_NAMESPACE = UUID("6b8a8d2c-5123-4c8d-9f44-9a4e73a1b201")


class NightsBridgeAdapter(PMSAdapter):
    """Partner HTTP adapter for NightsBridge API v5."""

    def __init__(
        self,
        bbid: str | None = None,
        api_key: str | None = None,
        base_url: str = "https://www.nightsbridge.co.za/bridge/api/v5",
        timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
        sample_mode: bool = False,
    ) -> None:
        self.bbid = bbid
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._transport = transport
        self.sample_mode = sample_mode

    def _require_credentials(self) -> None:
        if not self.bbid or not self.api_key:
            raise PMSIntegrationError(
                "NightsBridge partner credentials (bbid, api_key) are not configured."
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "X-NightsBridge-BBID": str(self.bbid),
            "Accept": "application/json",
        }

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        self._require_credentials()
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.request(method, url, headers=self._headers(), **kwargs)
                resp.raise_for_status()
                return dict(resp.json())
        except httpx.HTTPStatusError as exc:
            raise PMSIntegrationError(
                f"NightsBridge API returned HTTP {exc.response.status_code}: {exc.response.text}"
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise PMSIntegrationError(f"NightsBridge API request failed: {exc}") from exc

    @staticmethod
    def _stable_room_uuid(raw_id: Any) -> UUID:
        try:
            return UUID(str(raw_id))
        except ValueError:
            return uuid5(_NIGHTSBRIDGE_NAMESPACE, str(raw_id))

    async def check_availability(
        self,
        property_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> list[RoomAvailability]:
        stay = StayRequest(check_in=check_in, check_out=check_out, guests=guests)
        nights = (stay.check_out - stay.check_in).days
        if self.sample_mode:
            data: dict[str, Any] = {
                "deposit_percentage": 50,
                "rooms": [
                    {
                        "room_id": "aaaa1111-1111-1111-1111-111111111111",
                        "code": "BS-SAVANNA",
                        "name": "Savanna Luxury Tent",
                        "description": "Private deck, 100% solar backup, Starlink Wi-Fi, king bed.",
                        "max_guests": 2,
                        "available_units": 3,
                        "total_zar_cents": 480000 * nights,
                        "perks": ["100% Solar", "Starlink Wi-Fi", "Breakfast Included"],
                    },
                    {
                        "room_id": "aaaa2222-2222-2222-2222-222222222222",
                        "code": "BS-VILLA",
                        "name": "Big Five Safari Villa",
                        "description": "2-bedroom family villa with private plunge pool and game drive.",
                        "max_guests": 4,
                        "available_units": 1,
                        "total_zar_cents": 850000 * nights,
                        "perks": ["Private Plunge Pool", "100% Solar", "Morning Game Drive"],
                    },
                ],
            }
            return [
                r
                for r in self._parse_availability_rooms(data, nights, stay.guests)
                if r.max_guests >= stay.guests
            ]

        data = await self._request(
            "POST",
            "/availability",
            json={
                "bbid": self.bbid,
                "property_id": str(property_id),
                "check_in": stay.check_in.isoformat(),
                "check_out": stay.check_out.isoformat(),
                "guests": stay.guests,
            },
        )
        return self._parse_availability_rooms(data, nights, stay.guests)
    def _parse_availability_rooms(
        self, data: dict[str, Any], nights: int, guests: int
    ) -> list[RoomAvailability]:
        deposit_pct = int(data.get("deposit_percentage", 50))
        results: list[RoomAvailability] = []
        for item in data.get("rooms", []):
            total_cents = int(item.get("total_zar_cents") or round(float(item.get("total_zar", 0)) * 100))
            if total_cents <= 0:
                continue
            nightly_cents = int(item.get("nightly_rate_zar_cents") or round(total_cents / nights))
            deposit_cents = int(
                item.get("deposit_zar_cents") or calculate_deposit_cents(total_cents, deposit_pct)
            )
            results.append(
                RoomAvailability(
                    room_id=self._stable_room_uuid(item.get("room_id", item.get("code", "room"))),
                    code=str(item.get("code", "NB-ROOM")),
                    name=str(item.get("name", "Lodge Suite")),
                    description=str(item.get("description", "")),
                    max_guests=int(item.get("max_guests", guests)),
                    available_units=int(item.get("available_units", 1)),
                    nights=nights,
                    nightly_rate_zar_cents=nightly_cents,
                    total_zar_cents=total_cents,
                    deposit_zar_cents=deposit_cents,
                    deposit_percentage=deposit_pct,
                    perks=list(item.get("perks", [])),
                    image_url=item.get("image_url"),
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
        data = await self._request(
            "POST",
            "/quotes",
            json={
                "bbid": self.bbid,
                "property_id": str(property_id),
                "session_id": session_id,
                "room_id": str(room_id),
                "check_in": stay.check_in.isoformat(),
                "check_out": stay.check_out.isoformat(),
                "guests": stay.guests,
            },
        )
        stay_dates = iter_stay_dates(stay.check_in, stay.check_out)
        nights = len(stay_dates)
        subtotal_cents = int(data.get("subtotal_zar_cents") or round(float(data.get("subtotal_zar", 0)) * 100))
        if subtotal_cents <= 0:
            raise PMSIntegrationError("NightsBridge returned an invalid quote subtotal.")
        deposit_pct = int(data.get("deposit_percentage", 50))
        deposit_cents = int(
            data.get("deposit_zar_cents") or calculate_deposit_cents(subtotal_cents, deposit_pct)
        )
        per_night = round(subtotal_cents / nights)
        breakdown = [
            NightlyRate(
                stay_date=d,
                rate_zar_cents=per_night,
                is_weekend=d.weekday() in (4, 5),
            )
            for d in stay_dates
        ]
        quote_uuid = self._stable_room_uuid(data.get("quote_id", f"{session_id}:{room_id}"))
        return QuoteResult(
            quote_id=quote_uuid,
            property_id=property_id,
            room_id=room_id,
            room_name=str(data.get("room_name", "Lodge Suite")),
            check_in=stay.check_in,
            check_out=stay.check_out,
            guests=stay.guests,
            nights=nights,
            nightly_breakdown=breakdown,
            subtotal_zar_cents=subtotal_cents,
            deposit_zar_cents=deposit_cents,
            deposit_percentage=deposit_pct,
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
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
        data = await self._request(
            "POST",
            "/bookings",
            json={
                "bbid": self.bbid,
                "property_id": str(property_id),
                "quote_id": str(quote_id),
                "channel": channel,
                "guest_name": guest_name,
                "guest_email": guest_email,
                "guest_phone": guest_phone,
                "payfast_payment_id": payfast_payment_id,
            },
        )
        return BookingConfirmation(
            booking_id=self._stable_room_uuid(data.get("booking_id", quote_id)),
            booking_ref=str(data.get("booking_ref", f"NB-{str(quote_id)[:6].upper()}")),
            property_id=property_id,
            room_id=self._stable_room_uuid(data.get("room_id", quote_id)),
            check_in=date.fromisoformat(str(data["check_in"])),
            check_out=date.fromisoformat(str(data["check_out"])),
            guests=int(data.get("guests", 2)),
            total_zar_cents=int(data.get("total_zar_cents", 0)),
            deposit_zar_cents=int(data.get("deposit_zar_cents", 0)),
            deposit_paid=bool(data.get("deposit_paid", bool(payfast_payment_id))),
            status=str(data.get("status", "confirmed" if payfast_payment_id else "pending_deposit")),
            payfast_payment_id=payfast_payment_id,
        )

    async def sync_ical(
        self,
        property_id: UUID,
        room_id: UUID,
        ical_text: str,
    ) -> ICalSyncResult:
        events_parsed, blocked = parse_ical_blocked_dates(ical_text)
        await self._request(
            "POST",
            "/ical-sync",
            json={
                "bbid": self.bbid,
                "property_id": str(property_id),
                "room_id": str(room_id),
                "blocked_dates": [d.isoformat() for d in blocked],
            },
        )
        return ICalSyncResult(
            room_id=room_id,
            events_parsed=events_parsed,
            dates_blocked=len(blocked),
        )
