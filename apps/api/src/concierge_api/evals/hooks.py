"""DeepEval & Ragas evaluation hooks with deterministic offline CI fallbacks."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvalCase:
    """Single evaluation scenario for the bounded concierge engine."""

    case_id: str
    language: str
    user_query: str
    expected_tools: list[str]
    actual_tools: list[str]
    retrieved_contexts: list[str]
    actual_answer: str
    expected_language: str
    actual_language: str


@dataclass(frozen=True)
class EvalMetrics:
    """Aggregated evaluation scores in [0.0, 1.0]."""

    rag_faithfulness: float
    tool_call_precision: float
    multilingual_accuracy: float
    passed: bool
    details: list[str] = field(default_factory=list)


def score_tool_call_precision(expected_tools: list[str], actual_tools: list[str]) -> float:
    """Compute precision of actual whitelisted tool calls against expected tools."""
    if not actual_tools and not expected_tools:
        return 1.0
    if not actual_tools:
        return 0.0
    expected_set = set(expected_tools)
    hits = sum(1 for tool in actual_tools if tool in expected_set)
    return hits / len(actual_tools)


def score_rag_faithfulness(retrieved_contexts: list[str], actual_answer: str) -> float:
    """Measure grounding of answer tokens against retrieved property knowledge chunks."""
    if not retrieved_contexts:
        return 1.0 if not actual_answer.strip() else 0.0
    context_tokens = {
        tok.strip(".,!?:;()[]{}").lower()
        for ctx in retrieved_contexts
        for tok in ctx.split()
        if len(tok.strip(".,!?:;()[]{}")) >= 4
    }
    answer_tokens = [
        tok.strip(".,!?:;()[]{}").lower()
        for tok in actual_answer.split()
        if len(tok.strip(".,!?:;()[]{}")) >= 4
    ]
    if not answer_tokens:
        return 0.0
    grounded = sum(1 for tok in answer_tokens if tok in context_tokens)
    return round(grounded / len(answer_tokens), 4)


def score_multilingual_accuracy(expected_language: str, actual_language: str) -> float:
    """Verify the concierge replied in the guest's detected language."""
    return 1.0 if expected_language.strip().lower() == actual_language.strip().lower() else 0.0


def evaluate_concierge_batch(
    cases: list[EvalCase],
    min_faithfulness: float = 0.5,
    min_tool_precision: float = 0.9,
    min_multilingual: float = 0.95,
) -> EvalMetrics:
    """Run batch evaluation across RAG faithfulness, tool precision, and multilingual accuracy.

    Note: In live LLM CI runs with `deepeval` / `ragas` installed and `OPENAI_API_KEY` set,
    this hook can be extended to call `deepeval.metrics.FaithfulnessMetric` and
    `ragas.metrics.faithfulness` directly.
    """
    if not cases:
        return EvalMetrics(1.0, 1.0, 1.0, True, ["No cases provided"])

    faith_scores = [score_rag_faithfulness(c.retrieved_contexts, c.actual_answer) for c in cases]
    tool_scores = [score_tool_call_precision(c.expected_tools, c.actual_tools) for c in cases]
    lang_scores = [score_multilingual_accuracy(c.expected_language, c.actual_language) for c in cases]

    avg_faith = round(sum(faith_scores) / len(faith_scores), 4)
    avg_tool = round(sum(tool_scores) / len(tool_scores), 4)
    avg_lang = round(sum(lang_scores) / len(lang_scores), 4)

    passed = (
        avg_faith >= min_faithfulness
        and avg_tool >= min_tool_precision
        and avg_lang >= min_multilingual
    )
    return EvalMetrics(
        rag_faithfulness=avg_faith,
        tool_call_precision=avg_tool,
        multilingual_accuracy=avg_lang,
        passed=passed,
        details=[f"Evaluated {len(cases)} case(s)"],
    )
