"""Abstract PMSAdapter interface and domain exceptions."""

from abc import ABC, abstractmethod
from datetime import date
from uuid import UUID

from concierge_api.pms.models import (
    BookingConfirmation,
    ICalSyncResult,
    QuoteResult,
    RoomAvailability,
)


class PMSIntegrationError(Exception):
    """Raised when a PMS operation fails or is misconfigured."""


class PMSAdapter(ABC):
    """Channel-agnostic interface for property availability, quoting, and booking."""

    @abstractmethod
    async def check_availability(
        self,
        property_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> list[RoomAvailability]:
        """Return available rooms and deterministic ZAR pricing for the stay."""

    @abstractmethod
    async def calculate_quote(
        self,
        property_id: UUID,
        session_id: str,
        room_id: UUID,
        check_in: date,
        check_out: date,
        guests: int,
    ) -> QuoteResult:
        """Verify availability, persist a time-bound quote, and return exact ZAR totals."""

    @abstractmethod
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
        """Convert a valid quote into a booking record."""

    @abstractmethod
    async def sync_ical(
        self,
        property_id: UUID,
        room_id: UUID,
        ical_text: str,
    ) -> ICalSyncResult:
        """Block dates from an external iCalendar feed."""
