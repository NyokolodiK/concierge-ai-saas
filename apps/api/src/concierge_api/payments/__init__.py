"""Payment gateway adapters (PayFast + Ozow-ready interface)."""

from concierge_api.payments.base import (
    PaymentGatewayAdapter,
    PaymentLinkResult,
    PaymentWebhookEvent,
)
from concierge_api.payments.payfast import PayFastAdapter

__all__ = [
    "PayFastAdapter",
    "PaymentGatewayAdapter",
    "PaymentLinkResult",
    "PaymentWebhookEvent",
]
