from tr_doc_eval.evaluator import evaluate_pair, normalize_value


def test_normalize_turkish_currency_and_case():
    assert normalize_value("12.500,50 TL") == "12500.50"
    assert normalize_value("İSTANBUL  A.Ş.") == "istanbul a.ş."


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
