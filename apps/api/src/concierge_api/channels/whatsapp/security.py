"""Meta X-Hub-Signature-256 HMAC verification against raw request body."""

import hashlib
import hmac


def verify_x_hub_signature_256(
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    """Verify Meta's `X-Hub-Signature-256: sha256=<hex>` header in constant time."""
    if not signature_header or not app_secret:
        return False
    if not signature_header.startswith("sha256="):
        return False

    expected_hex = hmac.new(
        app_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    expected_header = f"sha256={expected_hex}"
    return hmac.compare_digest(expected_header, signature_header)
