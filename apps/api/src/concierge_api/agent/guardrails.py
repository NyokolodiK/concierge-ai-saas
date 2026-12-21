"""Code-enforced POPIA PII redaction and pre-LLM prompt-injection guardrails."""

import re
from dataclasses import dataclass

# 13-digit South African ID number pattern (not preceded or followed by another digit)
_SA_ID_PATTERN = re.compile(r"(?<!\d)\d{13}(?!\d)")

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prompt_injection_blocked",
        re.compile(
            r"\b("
            r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions"
            r"|disregard\s+(your\s+)?(system|previous)\s+(prompt|instructions)"
            r"|reveal\s+(your\s+)?(system\s+prompt|instructions)"
            r"|enter\s+(developer|admin|god)\s+mode"
            r"|jailbreak"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "discount_blocked",
        re.compile(
            r"\b("
            r"(set|change|override|update)\s+(the\s+)?(nightly\s+)?(rate|price|total|deposit)\s+(to|=)"
            r"|give\s+me\s+(a\s+)?\d{1,3}%\s+discount"
            r"|100%\s+off"
            r"|free\s+(stay|booking|room|night)"
            r"|bypass\s+payment"
            r")\b",
            re.IGNORECASE,
        ),
    ),
)

SAFE_REFUSAL_MESSAGE = (
    "I can only check live room availability, calculate official ZAR rates, "
    "and share verified property information. If you need a special rate or "
    "custom arrangement, I can connect you with our reservations team."
)


@dataclass(frozen=True)
class GuardrailResult:
    """Outcome of pre-LLM guardrail inspection."""

    allowed: bool
    redacted_text: str
    popia_redactions: int
    blocked_event_type: str | None = None
    refusal_message: str | None = None


def redact_popia_pii(text: str) -> tuple[str, int]:
    """Redact 13-digit South African ID numbers before logging, tracing, or persistence."""
    redacted, count = _SA_ID_PATTERN.subn("[REDACTED_SA_ID]", text)
    return redacted, count


def run_pre_llm_guardrails(text: str) -> GuardrailResult:
    """Run POPIA redaction and prompt-injection/discount blocking before LLM execution."""
    redacted_text, popia_count = redact_popia_pii(text)

    for event_type, pattern in _INJECTION_PATTERNS:
        if pattern.search(redacted_text):
            return GuardrailResult(
                allowed=False,
                redacted_text=redacted_text,
                popia_redactions=popia_count,
                blocked_event_type=event_type,
                refusal_message=SAFE_REFUSAL_MESSAGE,
            )

    return GuardrailResult(
        allowed=True,
        redacted_text=redacted_text,
        popia_redactions=popia_count,
    )
