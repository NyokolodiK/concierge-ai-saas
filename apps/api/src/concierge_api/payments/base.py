"""Ozow-ready PaymentGatewayAdapter interface and domain models."""

from abc import ABC, abstractmethod
from uuid import UUID

from pydantic import BaseModel, Field


class PaymentLinkResult(BaseModel):
    """Generated payment checkout URL and signed payload metadata."""

    provider: str
    payment_url: str
    reference: str
    amount_zar_cents: int = Field(gt=0)
    fields: dict[str, str] = Field(default_factory=dict)


class PaymentWebhookEvent(BaseModel):
    """Normalized verified payment webhook event."""

    provider: str
    property_id: UUID
    quote_id: UUID
    reference: str
    external_payment_id: str
    amount_zar_cents: int = Field(ge=0)
    payment_status: str
    verified: bool


class PaymentGatewayAdapter(ABC):
    """Interface for South African payment gateways (PayFast, Ozow)."""

    @abstractmethod
    def create_deposit_link(
        self,
        property_id: UUID,
        quote_id: UUID,
        booking_ref: str,
        amount_zar_cents: int,
        item_name: str,
        guest_name: str,
        guest_email: str | None = None,
    ) -> PaymentLinkResult:
        """Generate a signed deposit checkout URL."""

    @abstractmethod
    def verify_itn(self, payload: dict[str, str]) -> PaymentWebhookEvent:
        """Verify an incoming payment webhook and return normalized event."""
