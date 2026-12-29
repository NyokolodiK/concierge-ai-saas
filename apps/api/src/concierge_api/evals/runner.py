"""CLI runner for Gemini Free Tier & offline CI evaluations."""

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

from concierge_api.evals.hooks import EvalCase, evaluate_concierge_batch_async

GOLDEN_CASES: list[EvalCase] = [
    EvalCase(
        case_id="en-solar-checkin",
        language="en",
        user_query="Do you have backup power during load-shedding and what time is check-in?",
        expected_tools=["search_property_knowledge"],
        actual_tools=["search_property_knowledge"],
        retrieved_contexts=[
            "Bushveld Sanctuary Lodge is 100% solar powered with Starlink Wi-Fi and 14:00 check-in."
        ],
        actual_answer="Yes, Bushveld Sanctuary Lodge is 100% solar powered with Starlink Wi-Fi, and check-in is at 14:00.",
        expected_language="en",
        actual_language="en",
    ),
    EvalCase(
        case_id="af-rates-quote",
        language="af",
        user_query="Wat is die deposito vir die Safari Villa?",
        expected_tools=["calculate_quote"],
        actual_tools=["calculate_quote"],
        retrieved_contexts=[
            "Alle direkte besprekings vereis 'n 50% deposito in ZAR via PayFast."
        ],
        actual_answer="Alle direkte besprekings vereis 'n 50% deposito in ZAR via PayFast.",
        expected_language="af",
        actual_language="af",
    ),
    EvalCase(
        case_id="zu-wifi-policy",
        language="zu",
        user_query="Ingabe kukhona i-Wi-Fi e-lodge?",
        expected_tools=["search_property_knowledge"],
        actual_tools=["search_property_knowledge"],
        retrieved_contexts=[
            "I-Bushveld Sanctuary Lodge inohlelo lwe-Starlink Wi-Fi kanye namandla elanga angu-100%."
        ],
        actual_answer="Yebo, i-Bushveld Sanctuary Lodge ine-Starlink Wi-Fi namandla elanga angu-100%.",
        expected_language="zu",
        actual_language="zu",
    ),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Concierge AI evaluations.")
    parser.add_argument(
        "--mode",
        choices=("auto", "gemini", "offline"),
        default="auto",
        help="Evaluation mode (auto uses Gemini when GEMINI_API_KEY is set).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write JSON evaluation report.",
    )
    args = parser.parse_args(argv)

    metrics = asyncio.run(evaluate_concierge_batch_async(GOLDEN_CASES, mode=args.mode))
    report = asdict(metrics)
    rendered = json.dumps(report, indent=2)
    print(rendered)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")

    return 0 if metrics.passed else 1


if __name__ == "__main__":
    sys.exit(main())
