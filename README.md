# tr-doc-eval

Türkçe belge çıkarım (fatura, teklif/RFQ, sözleşme özeti vb.) çıktılarının **gerçek (ground-truth) JSON** verisine karşı alan bazlı doğruluğunu ölçen hafif, deterministik değerlendirme aracı.

> Amaç: Prompt veya model değiştirdiğinizde "daha iyi görünüyor" yerine **ölçülebilir fark** görmek.

## Ölçtüğü Metrikler (v0.1)

- **Exact Match:** Ground-truth ile birebir aynı alan oranı
- **Normalized Match:** Türkçe büyük/küçük harf, boşluk ve para birimi/ondalık farklarını normalize ederek eşleşme
- **Missing Fields:** Beklenen ama çıkarımda eksik/boş kalan alan sayısı
- **Hallucinated / Extra Fields:** Ground-truth'ta `null` veya olmayan ama modelin uydurduğu alan sayısı
- **Field-level Accuracy:** Her alan (`toplam_tutar`, `vergi_no`, `vade_gunu` vb.) için ayrı doğruluk dökümü

## Kurulum

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -e ".[dev]"
```

## Hızlı Kullanım

```bash
tr-doc-eval --gold examples/gold --pred examples/pred --out reports/eval_report.json
```

## Test ve Kalite Kontrol

```bash
ruff check src tests
pytest -v
```

## Proje Yapısı

```text
tr-doc-eval/
├── src/tr_doc_eval/
│   ├── __init__.py
│   ├── evaluator.py      # Çekirdek normalizasyon ve metrik hesaplama
│   └── cli.py            # Komut satırı arayüzü
├── examples/
│   ├── gold/             # Ground-truth örnek JSON dosyaları
│   └── pred/             # Model çıkarım örnek JSON dosyaları
├── tests/
│   └── test_evaluator.py # Birim testleri
└── .github/workflows/
    └── ci.yml            # ruff + pytest CI kapısı
```

## Bilinen Sınırlar (v0.1)

- Yalnızca düz (flat) JSON alanları desteklenir; iç içe kalem tabloları (line-items / array) v0.2 yol haritasındadır.
- Sayısal tolerans ve tarih formatı (`GG.AA.YYYY` ↔ `YYYY-MM-DD`) normalizasyonu henüz temel düzeydedir.
- Örnek dosyalar sentetiktir; gerçek benchmark için anonimleştirilmiş en az 20 belge eklenmelidir.
