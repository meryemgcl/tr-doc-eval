from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_TR_LOWER_MAP = str.maketrans(
    {"İ": "i", "I": "ı", "Ğ": "ğ", "Ü": "ü", "Ş": "ş", "Ö": "ö", "Ç": "ç"}
)
_CURR_RE = re.compile(r"\s*(tl|try|₺|eur|€|usd|\$)\s*$")
_ISO_DATE_RE = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$")
_TR_DATE_RE = re.compile(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$")
_ITEM_KEY_CANDIDATES = ("urun_kodu", "sku", "kod", "aciklama", "ad", "name")


def normalize_date(text: str) -> str | None:
    """Parse common ISO or Turkish calendar dates into YYYY-MM-DD."""
    s = text.strip()
    m = _ISO_DATE_RE.match(s)
    if m:
        year, month, day = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    else:
        m = _TR_DATE_RE.match(s)
        if not m:
            return None
        day, month, year = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    try:
        return dt.date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_number(value: Any) -> float | None:
    """Parse numeric values including Turkish formatted currency strings."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().translate(_TR_LOWER_MAP).lower()
    text = _CURR_RE.sub("", text).strip()
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", text):
        text = text.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d+,\d+", text):
        text = text.replace(",", ".")
    if re.fullmatch(r"-?\d+(\.\d+)?", text):
        return float(text)
    return None


def normalize_value(value: Any) -> str:
    """Normalize text, date, and number values for Turkish document field comparisons."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    raw = str(value).strip()
    if not raw:
        return ""
    iso_date = normalize_date(raw)
    if iso_date is not None:
        return iso_date
    text = re.sub(r"\s+", " ", raw.translate(_TR_LOWER_MAP).lower())
    text_no_curr = _CURR_RE.sub("", text).strip()
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", text_no_curr):
        return text_no_curr.replace(".", "").replace(",", ".")
    if re.fullmatch(r"-?\d+,\d+", text_no_curr):
        return text_no_curr.replace(",", ".")
    return text_no_curr


def values_match_normalized(gold: Any, pred: Any, numeric_tolerance: float = 0.01) -> bool:
    """Compare two scalar values using date, Turkish text, and numeric tolerance rules."""
    g_num = parse_number(gold)
    p_num = parse_number(pred)
    if g_num is not None and p_num is not None:
        return abs(g_num - p_num) <= numeric_tolerance
    return normalize_value(gold) == normalize_value(pred)


def _is_list_of_dicts(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, dict) for item in value)


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _pick_item_key(gold_items: list[dict[str, Any]], pred_items: list[dict[str, Any]]) -> str | None:
    sample = gold_items + pred_items
    for candidate in _ITEM_KEY_CANDIDATES:
        if any(not _is_empty(item.get(candidate)) for item in sample):
            return candidate
    return None


@dataclass
class FieldStats:
    total: int = 0
    exact_match: int = 0
    normalized_match: int = 0
    missing: int = 0
    hallucinated: int = 0


@dataclass
class LineItemsResult:
    field_name: str
    gold_count: int
    pred_count: int
    matched_items: int
    missing_items: int
    extra_items: int
    total_gold_subfields: int
    normalized_subfields: int
    match_key: str | None = None


@dataclass
class DocumentResult:
    doc_id: str
    total_fields: int
    exact_matches: int
    normalized_matches: int
    missing_fields: list[str] = field(default_factory=list)
    hallucinated_fields: list[str] = field(default_factory=list)
    mismatched_fields: dict[str, dict[str, Any]] = field(default_factory=dict)
    line_items: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class EvaluationSummary:
    documents_evaluated: int
    total_gold_fields: int
    exact_match_rate: float
    normalized_match_rate: float
    missing_rate: float
    hallucination_count: int
    line_items_summary: dict[str, Any]
    per_field: dict[str, dict[str, Any]]
    documents: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _score_item_match(
    g_item: dict[str, Any], p_item: dict[str, Any], numeric_tolerance: float
) -> int:
    score = 0
    for k, g_val in g_item.items():
        if _is_empty(g_val):
            continue
        p_val = p_item.get(k)
        if not _is_empty(p_val) and values_match_normalized(g_val, p_val, numeric_tolerance):
            score += 1
    return score


def evaluate_line_items(
    field_name: str,
    gold_items: list[dict[str, Any]],
    pred_items: list[dict[str, Any]],
    numeric_tolerance: float = 0.01,
) -> LineItemsResult:
    """Match nested line-item dicts independently of list order."""
    match_key = _pick_item_key(gold_items, pred_items)
    used_pred: set[int] = set()
    matched = 0
    missing = 0
    total_subfields = 0
    norm_subfields = 0

    for idx, g_item in enumerate(gold_items):
        matched_idx: int | None = None
        if match_key is not None and not _is_empty(g_item.get(match_key)):
            g_id = normalize_value(g_item.get(match_key))
            candidates = [
                p_idx
                for p_idx, p_item in enumerate(pred_items)
                if p_idx not in used_pred and normalize_value(p_item.get(match_key)) == g_id
            ]
            if candidates:
                matched_idx = max(
                    candidates,
                    key=lambda p_idx: _score_item_match(g_item, pred_items[p_idx], numeric_tolerance),
                )
        elif idx < len(pred_items) and idx not in used_pred:
            matched_idx = idx

        if matched_idx is None:
            missing += 1
            total_subfields += sum(1 for v in g_item.values() if not _is_empty(v))
            continue

        used_pred.add(matched_idx)
        matched += 1
        p_item = pred_items[matched_idx]
        for k, g_val in g_item.items():
            if _is_empty(g_val):
                continue
            total_subfields += 1
            p_val = p_item.get(k)
            if not _is_empty(p_val) and values_match_normalized(g_val, p_val, numeric_tolerance):
                norm_subfields += 1

    extra = len(pred_items) - len(used_pred)
    return LineItemsResult(
        field_name=field_name,
        gold_count=len(gold_items),
        pred_count=len(pred_items),
        matched_items=matched,
        missing_items=missing,
        extra_items=extra,
        total_gold_subfields=total_subfields,
        normalized_subfields=norm_subfields,
        match_key=match_key,
    )


def evaluate_pair(
    doc_id: str,
    gold: dict[str, Any],
    pred: dict[str, Any],
    numeric_tolerance: float = 0.01,
) -> tuple[DocumentResult, dict[str, FieldStats]]:
    stats: dict[str, FieldStats] = {}
    all_keys = sorted(set(gold.keys()) | set(pred.keys()))

    total_gold = 0
    exact_ok = 0
    norm_ok = 0
    missing_fields: list[str] = []
    hallucinated_fields: list[str] = []
    mismatched: dict[str, dict[str, Any]] = {}
    line_item_results: list[dict[str, Any]] = []

    for key in all_keys:
        g_val = gold.get(key)
        p_val = pred.get(key)

        if _is_list_of_dicts(g_val) or _is_list_of_dicts(p_val):
            g_list = g_val if _is_list_of_dicts(g_val) else []
            p_list = p_val if _is_list_of_dicts(p_val) else []
            if not g_list and not p_list:
                continue
            li_res = evaluate_line_items(key, g_list, p_list, numeric_tolerance)
            line_item_results.append(asdict(li_res))
            continue

        fs = stats.setdefault(key, FieldStats())
        g_empty = _is_empty(g_val)
        p_empty = _is_empty(p_val)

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
        elif values_match_normalized(g_val, p_val, numeric_tolerance):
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
        line_items=line_item_results,
    )
    return doc_result, stats


def evaluate_directories(
    gold_dir: Path,
    pred_dir: Path,
    numeric_tolerance: float = 0.01,
) -> EvaluationSummary:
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

    li_gold = 0
    li_matched = 0
    li_missing = 0
    li_extra = 0
    li_sub_total = 0
    li_sub_norm = 0

    for gold_path in gold_files:
        pred_path = pred_dir / gold_path.name
        gold_data = json.loads(gold_path.read_text(encoding="utf-8"))
        pred_data = json.loads(pred_path.read_text(encoding="utf-8")) if pred_path.exists() else {}

        doc_res, field_stats = evaluate_pair(gold_path.stem, gold_data, pred_data, numeric_tolerance)
        docs.append(asdict(doc_res))
        total_gold += doc_res.total_fields
        total_exact += doc_res.exact_matches
        total_norm += doc_res.normalized_matches
        total_missing += len(doc_res.missing_fields)
        total_hallucinated += len(doc_res.hallucinated_fields)

        for li in doc_res.line_items:
            li_gold += li["gold_count"]
            li_matched += li["matched_items"]
            li_missing += li["missing_items"]
            li_extra += li["extra_items"]
            li_sub_total += li["total_gold_subfields"]
            li_sub_norm += li["normalized_subfields"]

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

    line_items_summary = {
        "gold_items": li_gold,
        "matched_items": li_matched,
        "missing_items": li_missing,
        "extra_items": li_extra,
        "item_recall": round(li_matched / li_gold, 4) if li_gold else None,
        "subfield_accuracy": round(li_sub_norm / li_sub_total, 4) if li_sub_total else None,
    }

    return EvaluationSummary(
        documents_evaluated=len(gold_files),
        total_gold_fields=total_gold,
        exact_match_rate=round(total_exact / denom, 4),
        normalized_match_rate=round(total_norm / denom, 4),
        missing_rate=round(total_missing / denom, 4),
        hallucination_count=total_hallucinated,
        line_items_summary=line_items_summary,
        per_field=per_field_out,
        documents=docs,
    )
