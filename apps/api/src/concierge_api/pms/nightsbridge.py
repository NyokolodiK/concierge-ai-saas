"""Stubbed NightsBridge PMSAdapter ready for partner API credentials."""

from datetime import date
from uuid import UUID

from concierge_api.pms.base import PMSAdapter, PMSIntegrationError
from concierge_api.pms.models import (
    BookingConfirmation,
    ICalSyncResult,
    QuoteResult,
    RoomAvailability,
)


class NightsBridgeAdapter(PMSAdapter):
    """Partner adapter stub for NightsBridge (South Africa's leading lodge PMS)."""

    def __init__(
        self,
        bbid: str | None = None,
        api_key: str | None = None,
        base_url: str = "https://www.nightsbridge.co.za/bridge/api/v5",
    ) -> None:
        self.bbid = bbid
        self.api_key = api_key
        self.base_url = base_url

    def _require_credentials(self) -> None:
        if not self.bbid or not self.api_key:
            raise PMSIntegrationError(
                "NightsBridge partner credentials (bbid, api_key) are not configured."
            )

    async def check_availability(
        self,
        property_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> list[RoomAvailability]:
        self._require_credentials()
        raise NotImplementedError("NightsBridge live availability endpoint requires partner certification.")

    async def calculate_quote(
        self,
        property_id: UUID,
        session_id: str,
        room_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> QuoteResult:
        self._require_credentials()
        raise NotImplementedError("NightsBridge live quote endpoint requires partner certification.")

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
        self._require_credentials()
        raise NotImplementedError("NightsBridge live booking endpoint requires partner certification.")

    async def sync_ical(
        self,
        property_id: UUID,
        room_id: UUID,
        ical_text: str,
    ) -> ICalSyncResult:
        raise PMSIntegrationError("NightsBridge uses native XML/JSON sync rather than iCal.")
