"""PayFast deposit link generator and MD5 ITN signature verification."""

import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from urllib.parse import quote_plus, urlencode
from uuid import UUID

from concierge_api.payments.base import (
    PaymentGatewayAdapter,
    PaymentLinkResult,
    PaymentWebhookEvent,
)

PAYFAST_SANDBOX_URL = "https://sandbox.payfast.co.za/eng/process"
PAYFAST_LIVE_URL = "https://www.payfast.co.za/eng/process"


def compute_payfast_signature(data: dict[str, str], passphrase: str | None = None) -> str:
    """Compute PayFast MD5 signature over non-empty fields in order."""
    pairs = [
        f"{key}={quote_plus(str(value).strip())}"
        for key, value in data.items()
        if key != "signature" and value is not None and str(value).strip() != ""
    ]
    if passphrase and passphrase.strip():
        pairs.append(f"passphrase={quote_plus(passphrase.strip())}")
    payload = "&".join(pairs)
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def parse_zar_to_cents(amount_str: str) -> int:
    """Convert a decimal ZAR string (e.g. '5600.00') into exact integer cents."""
    try:
        dec = Decimal(amount_str.strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"Invalid ZAR amount: {amount_str!r}") from exc
    return int((dec * 100).to_integral_value())


class PayFastAdapter(PaymentGatewayAdapter):
    """PayFast checkout URL builder and ITN signature verifier."""

    def __init__(
        self,
        merchant_id: str,
        merchant_key: str,
        passphrase: str | None = None,
        sandbox: bool = True,
        return_url: str = "http://localhost:3000/booking/success",
        cancel_url: str = "http://localhost:3000/booking/cancelled",
        notify_url: str = "http://localhost:8000/webhooks/payfast/itn",
    ) -> None:
        self.merchant_id = merchant_id
        self.merchant_key = merchant_key
        self.passphrase = passphrase
        self.sandbox = sandbox
        self.return_url = return_url
        self.cancel_url = cancel_url
        self.notify_url = notify_url

    @property
    def process_url(self) -> str:
        return PAYFAST_SANDBOX_URL if self.sandbox else PAYFAST_LIVE_URL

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
        if amount_zar_cents <= 0:
            raise ValueError("amount_zar_cents must be positive")

        amount_str = f"{amount_zar_cents / 100:.2f}"
        fields: dict[str, str] = {
            "merchant_id": self.merchant_id,
            "merchant_key": self.merchant_key,
            "return_url": self.return_url,
            "cancel_url": self.cancel_url,
            "notify_url": self.notify_url,
            "name_first": guest_name.strip(),
            "m_payment_id": booking_ref,
            "amount": amount_str,
            "item_name": item_name[:100],
            "custom_str1": str(property_id),
            "custom_str2": str(quote_id),
        }
        if guest_email:
            fields["email_address"] = guest_email.strip()

        signature = compute_payfast_signature(fields, self.passphrase)
        fields["signature"] = signature
        payment_url = f"{self.process_url}?{urlencode(fields)}"

        return PaymentLinkResult(
            provider="payfast",
            payment_url=payment_url,
            reference=booking_ref,
            amount_zar_cents=amount_zar_cents,
            fields=fields,
        )

    def verify_itn(self, payload: dict[str, str]) -> PaymentWebhookEvent:
        received_sig = (payload.get("signature") or "").strip().lower()
        expected_sig = compute_payfast_signature(payload, self.passphrase).lower()
        verified = bool(received_sig) and hmac.compare_digest(received_sig, expected_sig)

        property_id = UUID(payload["custom_str1"])
        quote_id = UUID(payload["custom_str2"])
        amount_cents = parse_zar_to_cents(payload.get("amount_gross", "0.00"))

        return PaymentWebhookEvent(
            provider="payfast",
            property_id=property_id,
            quote_id=quote_id,
            reference=payload.get("m_payment_id", ""),
            external_payment_id=payload.get("pf_payment_id", ""),
            amount_zar_cents=amount_cents,
            payment_status=payload.get("payment_status", "UNKNOWN").upper(),
            verified=verified,
        )
