"""PayFast ITN (Instant Transaction Notification) webhook route."""

from urllib.parse import parse_qsl
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from concierge_api.config import get_settings
from concierge_api.db.pool import tenant_connection
from concierge_api.payments.payfast import PayFastAdapter

router = APIRouter(prefix="/webhooks/payfast", tags=["payments"])


def get_payfast_adapter() -> PayFastAdapter:
    """Build PayFastAdapter from runtime settings."""
    settings = get_settings()
    return PayFastAdapter(
        merchant_id=settings.payfast_merchant_id,
        merchant_key=settings.payfast_merchant_key,
        passphrase=settings.payfast_passphrase,
        sandbox=settings.payfast_sandbox,
        return_url=settings.payfast_return_url,
        cancel_url=settings.payfast_cancel_url,
        notify_url=settings.payfast_notify_url,
    )


async def confirm_booking_from_itn(
    property_id: UUID,
    quote_id: UUID,
    pf_payment_id: str,
    amount_zar_cents: int,
) -> bool:
    """Mark booking confirmed & deposit_paid=true if quote/deposit amount matches."""
    async with tenant_connection(property_id) as conn:
        row = await conn.fetchrow(
            """
            SELECT id, deposit_zar_cents
            FROM bookings
            WHERE quote_id = $1
            """,
            quote_id,
        )
        if row is None:
            return False
        if int(row["deposit_zar_cents"]) != amount_zar_cents:
            raise HTTPException(status_code=400, detail="ITN amount_gross does not match deposit")

        await conn.execute(
            """
            UPDATE bookings
            SET deposit_paid = true,
                payfast_payment_id = $1,
                status = 'confirmed',
                updated_at = now()
            WHERE id = $2
            """,
            pf_payment_id,
            row["id"],
        )
        await conn.execute(
            "UPDATE quotes SET status = 'paid' WHERE id = $1",
            quote_id,
        )
        return True


@router.post("/itn")
async def payfast_itn_webhook(request: Request) -> dict[str, str]:
    """Verify PayFast ITN signature and confirm booking deposit."""
    raw_body = (await request.body()).decode("utf-8")
    payload = dict(parse_qsl(raw_body, keep_blank_values=True))

    adapter = get_payfast_adapter()
    try:
        event = adapter.verify_itn(payload)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Malformed ITN payload: {exc}") from exc

    if not event.verified:
        raise HTTPException(status_code=403, detail="Invalid PayFast ITN signature")

    if event.payment_status == "COMPLETE":
        await confirm_booking_from_itn(
            property_id=event.property_id,
            quote_id=event.quote_id,
            pf_payment_id=event.external_payment_id,
            amount_zar_cents=event.amount_zar_cents,
        )

    return {"status": "ok", "payment_status": event.payment_status}
