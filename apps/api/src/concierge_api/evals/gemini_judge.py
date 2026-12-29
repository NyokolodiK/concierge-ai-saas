"""Production-ready Gemini Free Tier LLM-as-a-Judge & optional DeepEval/Ragas adapters."""

import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, Field

from concierge_api.agent.guardrails import redact_popia_pii

DEFAULT_GEMINI_EVAL_MODEL = "gemini-3.5-flash-lite"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class JudgeVerdict(BaseModel):
    """Structured LLM-judge evaluation output."""

    faithfulness: float = Field(ge=0.0, le=1.0)
    answer_relevance: float = Field(ge=0.0, le=1.0)
    language_match: bool
    reason: str = Field(min_length=1, max_length=500)


@dataclass(frozen=True)
class GeminiJudgeConfig:
    """Configuration tuned for Google Gemini Free Tier rate limits."""

    api_key: str = ""
    model: str = DEFAULT_GEMINI_EVAL_MODEL
    base_url: str = GEMINI_API_BASE
    max_concurrency: int = 2
    max_retries: int = 3
    base_backoff_seconds: float = 1.5
    timeout_seconds: float = 25.0

    @classmethod
    def from_env(cls) -> "GeminiJudgeConfig":
        return cls(
            api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            model=os.getenv("GEMINI_EVAL_MODEL", os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_EVAL_MODEL)),
        )


def is_gemini_configured(api_key: str | None = None) -> bool:
    """Return True if a real-looking Gemini API key is configured."""
    key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
    return bool(key) and not key.startswith("AIza-replace")


class GeminiJudge:
    """Async Gemini Free Tier judge with POPIA redaction, concurrency cap, and 429 backoff."""

    def __init__(
        self,
        config: GeminiJudgeConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config or GeminiJudgeConfig.from_env()
        self._transport = transport
        self._semaphore = asyncio.Semaphore(max(1, self.config.max_concurrency))

    @staticmethod
    def _build_prompt(
        user_query: str,
        retrieved_contexts: list[str],
        actual_answer: str,
        expected_language: str,
    ) -> str:
        safe_query, _ = redact_popia_pii(user_query)
        safe_answer, _ = redact_popia_pii(actual_answer)
        safe_contexts = [redact_popia_pii(ctx)[0] for ctx in retrieved_contexts]
        context_block = "\n".join(f"- {c}" for c in safe_contexts) if safe_contexts else "(none)"

        return (
            "You are a strict hospitality AI quality evaluator. Score the assistant response "
            "using ONLY the provided retrieved context.\n\n"
            f"Expected language ISO code: {expected_language}\n"
            f"Guest query: {safe_query}\n"
            f"Retrieved context:\n{context_block}\n"
            f"Assistant answer: {safe_answer}\n\n"
            "Return a JSON object with exact keys:\n"
            '- "faithfulness": float in [0.0, 1.0] (1.0 = every factual claim is supported by context)\n'
            '- "answer_relevance": float in [0.0, 1.0] (1.0 = directly answers the guest query)\n'
            '- "language_match": boolean (true if assistant answer is in expected_language)\n'
            '- "reason": concise 1-sentence justification'
        )

    async def evaluate_case(
        self,
        user_query: str,
        retrieved_contexts: list[str],
        actual_answer: str,
        expected_language: str,
    ) -> JudgeVerdict:
        """Evaluate a single RAG/concierge response using Gemini structured JSON output."""
        if not is_gemini_configured(self.config.api_key):
            raise RuntimeError("GEMINI_API_KEY is not configured for live Gemini evaluation.")

        prompt = self._build_prompt(
            user_query=user_query,
            retrieved_contexts=retrieved_contexts,
            actual_answer=actual_answer,
            expected_language=expected_language,
        )
        url = f"{self.config.base_url.rstrip('/')}/models/{self.config.model}:generateContent"
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }

        async with self._semaphore:
            data = await self._post_with_retry(url, payload)

        return self._parse_verdict(data)

    async def _post_with_retry(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        async with httpx.AsyncClient(
            timeout=self.config.timeout_seconds,
            transport=self._transport,
        ) as client:
            for attempt in range(self.config.max_retries + 1):
                try:
                    resp = await client.post(
                        url,
                        params={"key": self.config.api_key},
                        json=payload,
                    )
                    if resp.status_code in (429, 503) and attempt < self.config.max_retries:
                        retry_after = resp.headers.get("Retry-After")
                        delay = (
                            float(retry_after)
                            if retry_after and retry_after.replace(".", "", 1).isdigit()
                            else self.config.base_backoff_seconds * (2**attempt)
                        )
                        await asyncio.sleep(delay)
                        continue
                    resp.raise_for_status()
                    return dict(resp.json())
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = exc
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.base_backoff_seconds * (2**attempt))
                        continue
                    raise
        if last_error is not None:
            raise last_error
        raise RuntimeError("Gemini evaluation request failed after retries.")

    @staticmethod
    def _parse_verdict(data: dict[str, Any]) -> JudgeVerdict:
        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini judge returned no candidates.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        raw_text = "".join(str(p.get("text", "")) for p in parts).strip()
        if not raw_text:
            raise ValueError("Gemini judge returned empty text.")
        parsed = json.loads(raw_text)
        return JudgeVerdict.model_validate(parsed)


def build_deepeval_gemini_model(config: GeminiJudgeConfig | None = None) -> Any:
    """Return a DeepEvalBaseLLM adapter backed by GeminiJudge if `deepeval` is installed."""
    try:
        from deepeval.models.base_model import DeepEvalBaseLLM
    except ImportError as exc:
        raise ImportError(
            "deepeval is not installed. Install with `uv sync --extra evals`."
        ) from exc

    judge = GeminiJudge(config=config)

    class _DeepEvalGeminiModel(DeepEvalBaseLLM):
        def load_model(self) -> GeminiJudge:
            return judge

        def generate(self, prompt: str, schema: type[BaseModel] | None = None) -> Any:
            return asyncio.run(self.a_generate(prompt, schema=schema))

        async def a_generate(self, prompt: str, schema: type[BaseModel] | None = None) -> Any:
            url = f"{judge.config.base_url.rstrip('/')}/models/{judge.config.model}:generateContent"
            gen_cfg: dict[str, Any] = {"temperature": 0.0}
            if schema is not None:
                gen_cfg["responseMimeType"] = "application/json"
            payload: dict[str, Any] = {
                "contents": [{"role": "user", "parts": [{"text": redact_popia_pii(prompt)[0]}]}],
                "generationConfig": gen_cfg,
            }
            async with judge._semaphore:
                data = await judge._post_with_retry(url, payload)
            parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
            raw_text = "".join(str(p.get("text", "")) for p in parts).strip()
            if schema is not None:
                return schema.model_validate_json(raw_text)
            return raw_text

        def get_model_name(self) -> str:
            return f"gemini/{judge.config.model}"

    return _DeepEvalGeminiModel()
