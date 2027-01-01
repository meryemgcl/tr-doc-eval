from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


_TR_LOWER_MAP = str.maketrans({"İ": "i", "I": "ı", "Ğ": "ğ", "Ü": "ü", "Ş": "ş", "Ö": "ö", "Ç": "ç"})


def normalize_value(value: Any) -> str:
    """Normalize text/number values for Turkish document field comparisons."""
    if value is None:
        return ""
    text = str(value).strip().translate(_TR_LOWER_MAP).lower()
    text = re.sub(r"\s+", " ", text)
    # Remove common currency symbols/suffixes when comparing monetary strings
    text_no_curr = re.sub(r"\s*(tl|try|₺|eur|€|usd|\$)\s*$", "", text).strip()
    # Normalize Turkish decimal format (e.g., 12.500,50 -> 12500.50)
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", text_no_curr):
        return text_no_curr.replace(".", "").replace(",", ".")
    if re.fullmatch(r"\d+,\d+", text_no_curr):
        return text_no_curr.replace(",", ".")
    return text_no_curr


@dataclass
class FieldStats:
    total: int = 0
    exact_match: int = 0
    normalized_match: int = 0
    missing: int = 0
    hallucinated: int = 0


@dataclass
class DocumentResult:
    doc_id: str
    total_fields: int
    exact_matches: int
    normalized_matches: int
    missing_fields: list[str] = field(default_factory=list)
    hallucinated_fields: list[str] = field(default_factory=list)
    mismatched_fields: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class EvaluationSummary:
    documents_evaluated: int
    total_gold_fields: int
    exact_match_rate: float
    normalized_match_rate: float
    missing_rate: float
    hallucination_count: int
    per_field: dict[str, dict[str, Any]]
    documents: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_pair(doc_id: str, gold: dict[str, Any], pred: dict[str, Any]) -> tuple[DocumentResult, dict[str, FieldStats]]:
    stats: dict[str, FieldStats] = {}
    all_keys = sorted(set(gold.keys()) | set(pred.keys()))

    total_gold = 0
    exact_ok = 0
    norm_ok = 0
    missing_fields: list[str] = []
    hallucinated_fields: list[str] = []
    mismatched: dict[str, dict[str, Any]] = {}

    for key in all_keys:
        g_val = gold.get(key)
        p_val = pred.get(key)
        fs = stats.setdefault(key, FieldStats())

        g_empty = g_val is None or (isinstance(g_val, str) and g_val.strip() == "")
        p_empty = p_val is None or (isinstance(p_val, str) and p_val.strip() == "")

        if g_empty:
            if not p_empty:
                fs.hallucinated += 1
                hallucinated_fields.append(key)
            continue

        total_gold += 1
        fs.total += 1

        if p_empty:
            fs.missing += 1
            missing_fields.append(key)
            continue

        if g_val == p_val:
            fs.exact_match += 1
            fs.normalized_match += 1
            exact_ok += 1
            norm_ok += 1
        elif normalize_value(g_val) == normalize_value(p_val):
            fs.normalized_match += 1
            norm_ok += 1
        else:
            mismatched[key] = {"gold": g_val, "pred": p_val}

    doc_result = DocumentResult(
        doc_id=doc_id,
        total_fields=total_gold,
        exact_matches=exact_ok,
        normalized_matches=norm_ok,
        missing_fields=missing_fields,
        hallucinated_fields=hallucinated_fields,
        mismatched_fields=mismatched,
    )
    return doc_result, stats


def evaluate_directories(gold_dir: Path, pred_dir: Path) -> EvaluationSummary:
    gold_files = sorted(gold_dir.glob("*.json"))
    if not gold_files:
        raise FileNotFoundError(f"No .json files found in gold directory: {gold_dir}")

    merged_fields: dict[str, FieldStats] = {}
    docs: list[dict[str, Any]] = []
    total_gold = 0
    total_exact = 0
    total_norm = 0
    total_missing = 0
    total_hallucinated = 0

    for gold_path in gold_files:
        pred_path = pred_dir / gold_path.name
        gold_data = json.loads(gold_path.read_text(encoding="utf-8"))
        if pred_path.exists():
            pred_data = json.loads(pred_path.read_text(encoding="utf-8"))
        else:
            pred_data = {}

        doc_res, field_stats = evaluate_pair(gold_path.stem, gold_data, pred_data)
        docs.append(asdict(doc_res))
        total_gold += doc_res.total_fields
        total_exact += doc_res.exact_matches
        total_norm += doc_res.normalized_matches
        total_missing += len(doc_res.missing_fields)
        total_hallucinated += len(doc_res.hallucinated_fields)

        for k, v in field_stats.items():
            agg = merged_fields.setdefault(k, FieldStats())
            agg.total += v.total
            agg.exact_match += v.exact_match
            agg.normalized_match += v.normalized_match
            agg.missing += v.missing
            agg.hallucinated += v.hallucinated

    denom = total_gold or 1
    per_field_out = {
        k: {
            "total": v.total,
            "exact_match_rate": round(v.exact_match / v.total, 4) if v.total else None,
            "normalized_match_rate": round(v.normalized_match / v.total, 4) if v.total else None,
            "missing": v.missing,
            "hallucinated": v.hallucinated,
        }
        for k, v in sorted(merged_fields.items())
    }

    return EvaluationSummary(
        documents_evaluated=len(gold_files),
        total_gold_fields=total_gold,
        exact_match_rate=round(total_exact / denom, 4),
        normalized_match_rate=round(total_norm / denom, 4),
        missing_rate=round(total_missing / denom, 4),
        hallucination_count=total_hallucinated,
        per_field=per_field_out,
        documents=docs,
    )
