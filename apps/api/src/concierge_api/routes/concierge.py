"""Channel-agnostic concierge chat route."""

from fastapi import APIRouter

from concierge_api.agent.engine import ConciergeEngine, OpenAIChatClient
from concierge_api.agent.models import AgentReply, IncomingMessage
from concierge_api.agent.rag import HybridKnowledgeRetriever
from concierge_api.agent.tools import ToolExecutor
from concierge_api.pms.standalone import StandalonePMSAdapter

router = APIRouter(prefix="/api/v1/concierge", tags=["concierge"])


def get_concierge_engine() -> ConciergeEngine:
    """Construct a ConciergeEngine with default standalone PMS and RAG retriever."""
    pms = StandalonePMSAdapter()
    retriever = HybridKnowledgeRetriever()
    executor = ToolExecutor(pms=pms, retriever=retriever)
    return ConciergeEngine(llm=OpenAIChatClient(), tool_executor=executor)


@router.post("/chat", response_model=AgentReply)
async def concierge_chat(message: IncomingMessage) -> AgentReply:
    """Handle an incoming message from Web Widget or WhatsApp."""
    engine = get_concierge_engine()
    return await engine.handle_message(message)
