"""Pydantic v2 models for PMS availability, quoting, and booking."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class StayRequest(BaseModel):
    """Validated stay dates and guest count."""

    check_in: date
    check_out: date
    guests: int = Field(gt=0, le=20)

    @model_validator(mode="after")
    def validate_dates(self) -> "StayRequest":
        if self.check_out <= self.check_in:
            raise ValueError("check_out must be after check_in")
        return self


class NightlyRate(BaseModel):
    """Per-night deterministic ZAR rate breakdown."""

    stay_date: date
    rate_zar_cents: int = Field(gt=0)
    is_weekend: bool = False
    is_override: bool = False


class RoomAvailability(BaseModel):
    """Available room option with deterministic ZAR pricing."""

    room_id: UUID
    code: str
    name: str
    description: str
    max_guests: int
    available_units: int = Field(ge=0)
    nights: int = Field(gt=0)
    nightly_rate_zar_cents: int = Field(gt=0)
    total_zar_cents: int = Field(gt=0)
    deposit_zar_cents: int = Field(gt=0)
    deposit_percentage: int = Field(default=50, ge=10, le=100)
    currency: str = "ZAR"
    perks: list[str] = Field(default_factory=list)
    image_url: str | None = None


class QuoteResult(BaseModel):
    """Persisted, time-bound ZAR quote for a specific room and stay."""

    quote_id: UUID
    property_id: UUID
    room_id: UUID
    room_name: str
    check_in: date
    check_out: date
    guests: int
    nights: int
    nightly_breakdown: list[NightlyRate]
    subtotal_zar_cents: int = Field(gt=0)
    deposit_zar_cents: int = Field(gt=0)
    deposit_percentage: int = Field(default=50, ge=10, le=100)
    currency: str = "ZAR"
    expires_at: datetime


class BookingConfirmation(BaseModel):
    """Confirmed or pending-deposit booking record."""

    booking_id: UUID
    booking_ref: str
    property_id: UUID
    room_id: UUID
    check_in: date
    check_out: date
    guests: int
    total_zar_cents: int = Field(ge=0)
    deposit_zar_cents: int = Field(ge=0)
    deposit_paid: bool
    status: str
    payfast_payment_id: str | None = None


class ICalSyncResult(BaseModel):
    """Result of an iCal feed sync for a room."""

    room_id: UUID
    events_parsed: int = Field(ge=0)
    dates_blocked: int = Field(ge=0)
