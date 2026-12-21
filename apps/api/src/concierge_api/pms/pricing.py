"""Deterministic integer-cents ZAR pricing and date-range helpers."""

from datetime import date, timedelta

from concierge_api.pms.models import NightlyRate

# South African hospitality weekend nights: Friday (4) and Saturday (5)
WEEKEND_WEEKDAYS = frozenset({4, 5})


def iter_stay_dates(check_in: date, check_out: date) -> list[date]:
    """Return each night's date in [check_in, check_out)."""
    if check_out <= check_in:
        raise ValueError("check_out must be after check_in")
    nights = (check_out - check_in).days
    return [check_in + timedelta(days=offset) for offset in range(nights)]


def calculate_nightly_breakdown(
    check_in: date,
    check_out: date,
    base_rate_zar_cents: int,
    weekend_rate_zar_cents: int,
    rate_overrides: dict[date, int] | None = None,
) -> list[NightlyRate]:
    """Compute exact per-night ZAR rates in integer cents."""
    overrides = rate_overrides or {}
    breakdown: list[NightlyRate] = []

    for stay_date in iter_stay_dates(check_in, check_out):
        is_weekend = stay_date.weekday() in WEEKEND_WEEKDAYS
        if stay_date in overrides:
            rate_cents = overrides[stay_date]
            is_override = True
        else:
            rate_cents = weekend_rate_zar_cents if is_weekend else base_rate_zar_cents
            is_override = False

        breakdown.append(
            NightlyRate(
                stay_date=stay_date,
                rate_zar_cents=rate_cents,
                is_weekend=is_weekend,
                is_override=is_override,
            )
        )
    return breakdown


def calculate_deposit_cents(subtotal_zar_cents: int, deposit_percentage: int = 50) -> int:
    """Compute deposit in integer ZAR cents using half-up integer rounding."""
    if subtotal_zar_cents <= 0:
        raise ValueError("subtotal_zar_cents must be positive")
    if not (10 <= deposit_percentage <= 100):
        raise ValueError("deposit_percentage must be between 10 and 100")
    return (subtotal_zar_cents * deposit_percentage + 50) // 100


def format_zar(cents: int) -> str:
    """Format integer ZAR cents as e.g. 'R4,800.00' or 'R4,800' when whole."""
    rands, rem = divmod(cents, 100)
    if rem == 0:
        return f"R{rands:,}"
    return f"R{rands:,}.{rem:02d}"
