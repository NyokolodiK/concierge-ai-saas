"""PMS domain models, adapters, and pricing utilities."""

from concierge_api.pms.base import PMSAdapter, PMSIntegrationError
from concierge_api.pms.factory import get_pms_adapter
from concierge_api.pms.models import (
    BookingConfirmation,
    ICalSyncResult,
    NightlyRate,
    QuoteResult,
    RoomAvailability,
)
from concierge_api.pms.nightsbridge import NightsBridgeAdapter
from concierge_api.pms.standalone import StandalonePMSAdapter

__all__ = [
    "BookingConfirmation",
    "ICalSyncResult",
    "NightlyRate",
    "NightsBridgeAdapter",
    "PMSAdapter",
    "PMSIntegrationError",
    "QuoteResult",
    "RoomAvailability",
    "StandalonePMSAdapter",
    "get_pms_adapter",
]
