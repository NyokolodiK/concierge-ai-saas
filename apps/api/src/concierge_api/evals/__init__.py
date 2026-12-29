"""Evaluation hooks for RAG faithfulness, tool-call precision, and multilingual accuracy."""

from concierge_api.evals.gemini_judge import (
    GeminiJudge,
    GeminiJudgeConfig,
    JudgeVerdict,
    build_deepeval_gemini_model,
    is_gemini_configured,
)
from concierge_api.evals.hooks import (
    EvalCase,
    EvalMetrics,
    evaluate_concierge_batch,
    evaluate_concierge_batch_async,
    score_multilingual_accuracy,
    score_rag_faithfulness,
    score_tool_call_precision,
)

__all__ = [
    "EvalCase",
    "EvalMetrics",
    "GeminiJudge",
    "GeminiJudgeConfig",
    "JudgeVerdict",
    "build_deepeval_gemini_model",
    "evaluate_concierge_batch",
    "evaluate_concierge_batch_async",
    "is_gemini_configured",
    "score_multilingual_accuracy",
    "score_rag_faithfulness",
    "score_tool_call_precision",
]
