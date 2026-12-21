"""Tests for PayFast deposit link generation and verified ITN webhook."""

from unittest.mock import AsyncMock, patch
from urllib.parse import urlencode
from uuid import UUID

from fastapi.testclient import TestClient

from concierge_api.main import app
from concierge_api.payments.payfast import PayFastAdapter, compute_payfast_signature

PROPERTY_ID = UUID("11111111-1111-1111-1111-111111111111")
QUOTE_ID = UUID("99999999-9999-9999-9999-999999999999")


def test_payfast_create_deposit_link_and_verify_itn() -> None:
    adapter = PayFastAdapter(
        merchant_id="10000100",
        merchant_key="46f0cd694581a",
        passphrase="jt7NOE43FZPn",
        sandbox=True,
    )
    link = adapter.create_deposit_link(
        property_id=PROPERTY_ID,
        quote_id=QUOTE_ID,
        booking_ref="#BK-4012",
        amount_zar_cents=560000,
        item_name="Bushveld Sanctuary Deposit",
        guest_name="Sarah van Wyk",
        guest_email="sarah@example.co.za",
    )
    assert link.payment_url.startswith("https://sandbox.payfast.co.za/eng/process?")
    assert link.fields["amount"] == "5600.00"
    assert "signature" in link.fields

    itn_payload = {
        "m_payment_id": "#BK-4012",
        "pf_payment_id": "PF-998877",
        "payment_status": "COMPLETE",
        "amount_gross": "5600.00",
        "custom_str1": str(PROPERTY_ID),
        "custom_str2": str(QUOTE_ID),
    }
    itn_payload["signature"] = compute_payfast_signature(itn_payload, "jt7NOE43FZPn")

    event = adapter.verify_itn(itn_payload)
    assert event.verified is True
    assert event.amount_zar_cents == 560000
    assert event.payment_status == "COMPLETE"

    # Tampered amount must fail verification
    tampered = dict(itn_payload)
    tampered["amount_gross"] = "1.00"
    assert adapter.verify_itn(tampered).verified is False


def test_payfast_itn_webhook_rejects_bad_signature_and_accepts_valid() -> None:
    client = TestClient(app)
    itn_payload = {
        "m_payment_id": "#BK-4012",
        "pf_payment_id": "PF-998877",
        "payment_status": "COMPLETE",
        "amount_gross": "5600.00",
        "custom_str1": str(PROPERTY_ID),
        "custom_str2": str(QUOTE_ID),
    }

    bad_resp = client.post(
        "/webhooks/payfast/itn",
        content=urlencode({**itn_payload, "signature": "invalid"}),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert bad_resp.status_code == 403

    valid_sig = compute_payfast_signature(itn_payload, "jt7NOE43FZPn")
    with patch(
        "concierge_api.routes.payments.confirm_booking_from_itn",
        new=AsyncMock(return_value=True),
    ) as mock_confirm:
        ok_resp = client.post(
            "/webhooks/payfast/itn",
            content=urlencode({**itn_payload, "signature": valid_sig}),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"status": "ok", "payment_status": "COMPLETE"}
    mock_confirm.assert_awaited_once()
