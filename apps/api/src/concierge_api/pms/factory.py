"""Factory for selecting the configured PMSAdapter for a property."""

from typing import Any

from concierge_api.pms.base import PMSAdapter, PMSIntegrationError
from concierge_api.pms.nightsbridge import NightsBridgeAdapter
from concierge_api.pms.standalone import StandalonePMSAdapter


def get_pms_adapter(provider: str = "standalone", config: dict[str, Any] | None = None) -> PMSAdapter:
    """Instantiate the appropriate PMSAdapter based on property configuration."""
    cfg = config or {}
    normalized = provider.strip().lower()

    if normalized in ("standalone", "ical"):
        return StandalonePMSAdapter()
    if normalized == "nightsbridge":
        return NightsBridgeAdapter(
            bbid=cfg.get("bbid"),
            api_key=cfg.get("api_key"),
            sample_mode=bool(cfg.get("sample_mode", False)),
        )
    if normalized == "nightsbridge_sample":
        return NightsBridgeAdapter(sample_mode=True)
    raise PMSIntegrationError(f"Unsupported PMS provider: {provider}")
