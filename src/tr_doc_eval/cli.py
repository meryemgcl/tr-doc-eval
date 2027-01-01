from __future__ import annotations

import argparse
import json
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
    args = parser.parse_args()

    summary = evaluate_directories(args.gold, args.pred)
    payload = summary.to_dict()

    print(
        f"Docs: {summary.documents_evaluated} | "
        f"Exact: {summary.exact_match_rate:.1%} | "
        f"Normalized: {summary.normalized_match_rate:.1%} | "
        f"Missing: {summary.missing_rate:.1%} | "
        f"Hallucinations: {summary.hallucination_count}"
    )

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Report written to: {args.out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
