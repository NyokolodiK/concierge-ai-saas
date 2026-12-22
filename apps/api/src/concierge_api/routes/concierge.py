"""Channel-agnostic concierge chat route."""

from uuid import UUID

from fastapi import APIRouter

from concierge_api.agent.engine import ConciergeEngine, GeminiChatClient, OpenAIChatClient
from concierge_api.agent.models import AgentReply, IncomingMessage
from concierge_api.agent.rag import HybridKnowledgeRetriever
from concierge_api.agent.tools import ToolExecutor
from concierge_api.config import get_settings
from concierge_api.pms.standalone import StandalonePMSAdapter
from concierge_api.routes.payments import get_payfast_adapter

router = APIRouter(prefix="/api/v1/concierge", tags=["concierge"])


def get_concierge_engine(property_id: UUID | None = None) -> ConciergeEngine:
    """Construct a ConciergeEngine with standalone PMS, RAG retriever, and PayFast signer."""
    settings = get_settings()
    pms = StandalonePMSAdapter()
    retriever = HybridKnowledgeRetriever()
    payfast = get_payfast_adapter()
    target_property = property_id or UUID("11111111-1111-1111-1111-111111111111")

    def build_payment_url(
        quote_id: UUID,
        booking_ref: str,
        guest_name: str,
        guest_email: str | None,
        deposit_zar_cents: int,
    ) -> str:
        result = payfast.create_deposit_link(
            property_id=target_property,
            quote_id=quote_id,
            booking_ref=booking_ref,
            amount_zar_cents=deposit_zar_cents,
            item_name=f"Lodge Deposit {booking_ref}",
            guest_name=guest_name,
            guest_email=guest_email,
        )
        return result.payment_url

    llm = (
        OpenAIChatClient()
        if settings.llm_provider.lower() == "openai"
        else GeminiChatClient(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
    )
    executor = ToolExecutor(pms=pms, retriever=retriever, payment_link_builder=build_payment_url)
    return ConciergeEngine(llm=llm, tool_executor=executor)


@router.post("/chat", response_model=AgentReply)
async def concierge_chat(message: IncomingMessage) -> AgentReply:
    """Handle an incoming message from Web Widget or WhatsApp."""
    engine = get_concierge_engine(property_id=message.property_id)
    return await engine.handle_message(message)
