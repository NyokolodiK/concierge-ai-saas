"""Evaluation hooks for RAG faithfulness, tool-call precision, and multilingual accuracy."""

from concierge_api.evals.hooks import (
    EvalCase,
    EvalMetrics,
    evaluate_concierge_batch,
    score_multilingual_accuracy,
    score_rag_faithfulness,
    score_tool_call_precision,
)

__all__ = [
    "EvalCase",
    "EvalMetrics",
    "evaluate_concierge_batch",
    "score_multilingual_accuracy",
    "score_rag_faithfulness",
    "score_tool_call_precision",
]
