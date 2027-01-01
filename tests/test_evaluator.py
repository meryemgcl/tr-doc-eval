from tr_doc_eval.evaluator import (
    evaluate_line_items,
    evaluate_pair,
    normalize_date,
    normalize_value,
    parse_number,
    values_match_normalized,
)


def test_normalize_turkish_currency_case_and_dates():
    assert normalize_value("12.500,50 TL") == "12500.50"
    assert normalize_value("İSTANBUL  A.Ş.") == "istanbul a.ş."
    assert normalize_date("15.03.2026") == "2026-03-15"
    assert normalize_date("15/03/2026") == "2026-03-15"
    assert normalize_date("2026-03-15") == "2026-03-15"
    assert normalize_date("99.99.2026") is None


def test_invalid_calendar_dates_are_not_normalized():
    assert normalize_date("29.02.2026") is None  # non-leap year
    assert normalize_date("31.04.2026") is None  # April has 30 days
    assert normalize_date("29.02.2024") == "2024-02-29"  # valid leap year


def test_negative_refund_and_turkish_thousands_grouping():
    assert parse_number("-1.250,50 TL") == -1250.5
    assert values_match_normalized("-1.250,50 TL", -1250.50, numeric_tolerance=0.01)
    assert not values_match_normalized("-1.250,50 TL", 1250.50, numeric_tolerance=0.01)
    # Turkish convention: single dot with 3 trailing digits means thousands separator
    assert parse_number("1.234") == 1234.0
    assert parse_number("1.234,50 ₺") == 1234.5


def test_numeric_tolerance_matching():
    assert values_match_normalized("24.000,00 TL", 24000.005, numeric_tolerance=0.01)
    assert not values_match_normalized("24.000,00 TL", 24000.50, numeric_tolerance=0.01)


def test_evaluate_pair_detects_missing_and_hallucination():
    gold = {
        "tedarikci": "Anadolu Çelik A.Ş.",
        "toplam_tutar": "12.500,50 TL",
        "vade_gunu": "60",
        "notlar": None,
    }
    pred = {
        "tedarikci": "anadolu çelik a.ş.",
        "toplam_tutar": "12500.50",
        "vade_gunu": "",
        "notlar": "Özel indirim uygulandı",
    }

    res, _ = evaluate_pair("sample-01", gold, pred)

    assert res.total_fields == 3
    assert res.exact_matches == 0
    assert res.normalized_matches == 2
    assert res.missing_fields == ["vade_gunu"]
    assert res.hallucinated_fields == ["notlar"]
    assert res.mismatched_fields == {}


def test_evaluate_line_items_order_independent():
    gold_items = [
        {"urun_kodu": "A-1", "adet": 2, "birim_fiyat": "100,00 TL"},
        {"urun_kodu": "B-2", "adet": 1, "birim_fiyat": "250,00 TL"},
    ]
    pred_items = [
        {"urun_kodu": "B-2", "adet": 1, "birim_fiyat": "250.00"},
        {"urun_kodu": "C-3", "adet": 4, "birim_fiyat": "50.00"},
    ]

    li = evaluate_line_items("kalemler", gold_items, pred_items)

    assert li.match_key == "urun_kodu"
    assert li.gold_count == 2
    assert li.matched_items == 1
    assert li.missing_items == 1
    assert li.extra_items == 1
    assert li.total_gold_subfields == 6
    assert li.normalized_subfields == 3


def test_evaluate_line_items_duplicate_item_code_picks_best_match():
    gold_items = [
        {"urun_kodu": "STK-101", "adet": 10, "birim_fiyat": "100,00 TL"},
        {"urun_kodu": "STK-101", "adet": 5, "birim_fiyat": "100,00 TL"},
    ]
    pred_items = [
        {"urun_kodu": "STK-101", "adet": 5, "birim_fiyat": "100.00"},
        {"urun_kodu": "STK-101", "adet": 10, "birim_fiyat": "100.00"},
    ]

    li = evaluate_line_items("kalemler", gold_items, pred_items)

    assert li.matched_items == 2
    assert li.missing_items == 0
    assert li.extra_items == 0
    assert li.total_gold_subfields == 6
    assert li.normalized_subfields == 6
