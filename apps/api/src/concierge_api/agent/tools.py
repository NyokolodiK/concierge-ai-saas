"""Whitelisted deterministic tools with strict Pydantic v2 validation."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, ValidationError

from concierge_api.agent.models import HumanHandoffPayload, PaymentCTA, ToolTrace
from concierge_api.agent.rag import HybridKnowledgeRetriever
from concierge_api.pms.base import PMSAdapter, PMSIntegrationError
from concierge_api.pms.models import QuoteResult
from concierge_api.pms.pricing import format_zar


class SearchKnowledgeArgs(BaseModel):
    query: str = Field(min_length=2, max_length=300)


class CheckAvailabilityArgs(BaseModel):
    check_in: date
    check_out: date
    guests: int = Field(gt=0, le=20)


class CalculateQuoteArgs(BaseModel):
    room_id: UUID
    check_in: date
    check_out: date
    guests: int = Field(gt=0, le=20)


class CreatePaymentLinkArgs(BaseModel):
    quote_id: UUID
    guest_name: str = Field(min_length=1, max_length=120)
    guest_email: str | None = Field(default=None, max_length=180)
    guest_phone: str | None = Field(default=None, max_length=40)


class EscalateToHumanArgs(BaseModel):
    summary: str = Field(min_length=3, max_length=500)
    urgency: Literal["low", "medium", "high"] = "medium"


WHITELISTED_TOOL_NAMES = frozenset(
    {
        "search_property_knowledge",
        "check_availability",
        "calculate_quote",
        "create_payment_link",
        "escalate_to_human",
    }
)

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_property_knowledge",
            "description": "Search lodge policies, check-in/directions, solar/load-shedding backup, dining, and safari activities.",
            "parameters": SearchKnowledgeArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Check live room availability and ZAR rates for given check-in, check-out, and guest count.",
            "parameters": CheckAvailabilityArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_quote",
            "description": "Calculate an official server-side ZAR quote and 50% deposit for a specific room_id and dates.",
            "parameters": CalculateQuoteArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_payment_link",
            "description": "Create a PayFast 50% deposit link and pending booking for a valid quote_id.",
            "parameters": CreatePaymentLinkArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Escalate the conversation to human reception staff when requested or when unable to resolve.",
            "parameters": EscalateToHumanArgs.model_json_schema(),
        },
    },
]


@dataclass
class ToolExecutionContext:
    """Mutable per-turn state collected from deterministic tool calls."""

    property_id: UUID
    session_id: str
    channel: str
    reservations_manager: str
    whatsapp_number: str | None
    traces: list[ToolTrace] = field(default_factory=list)
    quotes: list[QuoteResult] = field(default_factory=list)
    payment_ctas: list[PaymentCTA] = field(default_factory=list)
    handoff: HumanHandoffPayload | None = None


PaymentLinkBuilder = Callable[[UUID, str, str | None, str | None, int], str]


def _default_payment_link_builder(
    quote_id: UUID,
    booking_ref: str,
    guest_name: str,
    guest_email: str | None,
    deposit_zar_cents: int,
) -> str:
    return f"https://sandbox.payfast.co.za/eng/process?m_payment_id={quote_id}&ref={booking_ref}&amount={deposit_zar_cents / 100:.2f}"


class ToolExecutor:
    """Validates and executes only the 5 whitelisted deterministic concierge tools."""

    def __init__(
        self,
        pms: PMSAdapter,
        retriever: HybridKnowledgeRetriever,
        payment_link_builder: PaymentLinkBuilder | None = None,
    ) -> None:
        self.pms = pms
        self.retriever = retriever
        self.payment_link_builder = payment_link_builder or _default_payment_link_builder

    async def execute(
        self,
        tool_name: str,
        raw_args: dict[str, Any],
        ctx: ToolExecutionContext,
    ) -> str:
        """Validate arguments and execute a whitelisted tool, returning JSON string."""
        if tool_name not in WHITELISTED_TOOL_NAMES:
            raise ValueError(f"Tool '{tool_name}' is not in the whitelisted toolset.")

        try:
            if tool_name == "search_property_knowledge":
                args = SearchKnowledgeArgs.model_validate(raw_args)
                matches = await self.retriever.search(ctx.property_id, args.query)
                payload = {
                    "matches": [
                        {
                            "category": m.category,
                            "title": m.title,
                            "content": m.content,
                            "score": m.score,
                        }
                        for m in matches
                    ]
                }
                ctx.traces.append(
                    ToolTrace(
                        tool_name=tool_name,
                        arguments=args.model_dump(mode="json"),
                        summary=f"Found {len(matches)} knowledge chunk(s)",
                    )
                )
                return json.dumps(payload)

            if tool_name == "check_availability":
                args = CheckAvailabilityArgs.model_validate(raw_args)
                rooms = await self.pms.check_availability(
                    property_id=ctx.property_id,
                    check_in=args.check_in,
                    check_out=args.check_out,
                    guests=args.guests,
                )
                payload = {
                    "available_rooms": [
                        {
                            "room_id": str(r.room_id),
                            "name": r.name,
                            "available_units": r.available_units,
                            "nights": r.nights,
                            "total_zar": format_zar(r.total_zar_cents),
                            "deposit_zar": format_zar(r.deposit_zar_cents),
                            "perks": r.perks,
                        }
                        for r in rooms
                    ]
                }
                ctx.traces.append(
                    ToolTrace(
                        tool_name=tool_name,
                        arguments=args.model_dump(mode="json"),
                        summary=f"{len(rooms)} room type(s) available",
                    )
                )
                return json.dumps(payload)

            if tool_name == "calculate_quote":
                args = CalculateQuoteArgs.model_validate(raw_args)
                quote = await self.pms.calculate_quote(
                    property_id=ctx.property_id,
                    session_id=ctx.session_id,
                    room_id=args.room_id,
                    check_in=args.check_in,
                    check_out=args.check_out,
                    guests=args.guests,
                )
                ctx.quotes.append(quote)
                payload = {
                    "quote_id": str(quote.quote_id),
                    "room_name": quote.room_name,
                    "nights": quote.nights,
                    "subtotal_zar": format_zar(quote.subtotal_zar_cents),
                    "deposit_zar": format_zar(quote.deposit_zar_cents),
                    "deposit_percentage": quote.deposit_percentage,
                }
                ctx.traces.append(
                    ToolTrace(
                        tool_name=tool_name,
                        arguments=args.model_dump(mode="json"),
                        summary=f"Quote {format_zar(quote.subtotal_zar_cents)} ({quote.nights} nights)",
                    )
                )
                return json.dumps(payload)

            if tool_name == "create_payment_link":
                args = CreatePaymentLinkArgs.model_validate(raw_args)
                booking = await self.pms.confirm_booking(
                    property_id=ctx.property_id,
                    quote_id=args.quote_id,
                    channel=ctx.channel,
                    guest_name=args.guest_name,
                    guest_email=args.guest_email,
                    guest_phone=args.guest_phone,
                    payfast_payment_id=None,
                )
                payment_url = self.payment_link_builder(
                    args.quote_id,
                    booking.booking_ref,
                    args.guest_name,
                    args.guest_email,
                    booking.deposit_zar_cents,
                )
                ctx.payment_ctas.append(
                    PaymentCTA(
                        quote_id=args.quote_id,
                        payment_url=payment_url,
                        deposit_zar_cents=booking.deposit_zar_cents,
                    )
                )
                payload = {
                    "booking_ref": booking.booking_ref,
                    "deposit_zar": format_zar(booking.deposit_zar_cents),
                    "payment_url": payment_url,
                }
                ctx.traces.append(
                    ToolTrace(
                        tool_name=tool_name,
                        arguments=args.model_dump(mode="json"),
                        summary=f"PayFast link created for {booking.booking_ref}",
                    )
                )
                return json.dumps(payload)

            # escalate_to_human
            args = EscalateToHumanArgs.model_validate(raw_args)
            ctx.handoff = HumanHandoffPayload(
                manager_name=ctx.reservations_manager,
                whatsapp_number=ctx.whatsapp_number,
                reason=args.summary,
                urgency=args.urgency,
            )
            ctx.traces.append(
                ToolTrace(
                    tool_name=tool_name,
                    arguments=args.model_dump(mode="json"),
                    summary=f"Escalated ({args.urgency}) to {ctx.reservations_manager}",
                )
            )
            return json.dumps(
                {
                    "status": "escalated",
                    "manager_name": ctx.reservations_manager,
                    "whatsapp_number": ctx.whatsapp_number,
                }
            )
        except (ValidationError, PMSIntegrationError, RuntimeError) as exc:
            return json.dumps({"error": str(exc)})
