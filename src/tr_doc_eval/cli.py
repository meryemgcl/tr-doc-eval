from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .evaluator import evaluate_directories


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="tr-doc-eval",
        description="Evaluate structured Turkish document extraction JSON outputs against gold JSON.",
    )
    parser.add_argument("--gold", required=True, type=Path, help="Directory with ground-truth JSON files")
    parser.add_argument("--pred", required=True, type=Path, help="Directory with predicted JSON files")
    parser.add_argument("--out", type=Path, default=None, help="Optional path to write JSON evaluation report")
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.01,
        help="Absolute numeric tolerance for normalized matching (default: 0.01)",
    )
    parser.add_argument(
        "--min-exact",
        type=float,
        default=None,
        help="Fail (exit 1) if exact_match_rate is below this threshold (0.0-1.0)",
    )
    parser.add_argument(
        "--min-normalized",
        type=float,
        default=None,
        help="Fail (exit 1) if normalized_match_rate is below this threshold (0.0-1.0)",
    )
    parser.add_argument(
        "--max-hallucinations",
        type=int,
        default=None,
        help="Fail (exit 1) if hallucination_count exceeds this limit",
    )
    args = parser.parse_args()

    summary = evaluate_directories(args.gold, args.pred, numeric_tolerance=args.tolerance)
    payload = summary.to_dict()

    line_items = summary.line_items_summary
    li_text = ""
    if line_items["gold_items"] > 0:
        li_text = (
            f" | LineItems: {line_items['matched_items']}/{line_items['gold_items']} "
            f"(extra: {line_items['extra_items']}, subfield: {line_items['subfield_accuracy']:.1%})"
        )

    print(
        f"Docs: {summary.documents_evaluated} | "
        f"Exact: {summary.exact_match_rate:.1%} | "
        f"Normalized: {summary.normalized_match_rate:.1%} | "
        f"Missing: {summary.missing_rate:.1%} | "
        f"Hallucinations: {summary.hallucination_count}"
        f"{li_text}"
    )

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Report written to: {args.out}")

    failures: list[str] = []
    if args.min_exact is not None and summary.exact_match_rate < args.min_exact:
        failures.append(
            f"exact_match_rate {summary.exact_match_rate:.4f} < min_exact {args.min_exact:.4f}"
        )
    if args.min_normalized is not None and summary.normalized_match_rate < args.min_normalized:
        failures.append(
            f"normalized_match_rate {summary.normalized_match_rate:.4f} "
            f"< min_normalized {args.min_normalized:.4f}"
        )
    if args.max_hallucinations is not None and summary.hallucination_count > args.max_hallucinations:
        failures.append(
            f"hallucination_count {summary.hallucination_count} "
            f"> max_hallucinations {args.max_hallucinations}"
        )

    if failures:
        for msg in failures:
            print(f"GATE FAILED: {msg}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
