# tr-doc-eval

Türkçe belge çıkarım (fatura, teklif/RFQ, sözleşme özeti vb.) çıktılarının **gerçek (ground-truth) JSON** verisine karşı alan bazlı doğruluğunu ölçen hafif, deterministik değerlendirme aracı.

> Amaç: Prompt veya model değiştirdiğinizde "daha iyi görünüyor" yerine **ölçülebilir fark** görmek — sıfır dış bağımlılık, sıfır LLM-as-a-Judge şişkinliği.

## Ölçtüğü Metrikler (v0.2)

- **Exact Match:** Ground-truth ile birebir aynı alan oranı
- **Normalized Match:** Türkçe büyük/küçük harf, boşluk, para birimi, tarih (`GG.AA.YYYY` ↔ `YYYY-MM-DD`) ve sayısal tolerans (`--tolerance`, varsayılan `0.01`) ile eşleşme
- **Line-Items Evaluation:** İç içe kalem tabloları (`list[dict]`) için **sıra-bağımsız** eşleştirme (`urun_kodu` / `sku` / `kod` / `aciklama` vb.), eksik/fazla kalem ve alt-alan doğruluğu
- **Missing / Hallucinated Fields:** Eksik kalan veya ground-truth'ta `null` olup modelin uydurduğu alanlar
- **CI Threshold Gates:** `--min-exact`, `--min-normalized`, `--max-hallucinations` eşikleri sağlanmadığında exit code `1`

## Kurulum

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -e ".[dev]"
```

## Kullanım

```bash
tr-doc-eval --gold examples/gold --pred examples/pred --out reports/eval_report.json
```

CI regresyon kapısı olarak:

```bash
tr-doc-eval --gold examples/gold --pred examples/pred --min-normalized 0.80 --max-hallucinations 1
```

## Test ve Kalite Kontrol

```bash
ruff check src tests
pytest -v
```

## Bilinen Sınırlar (v0.2)

- Kalem tablosu eşleştirme tek anahtar alanı üzerinden çalışır; anahtarsız tablolarda liste sırasına düşer.
- Derin (2+ seviye) iç içe nesne karşılaştırması kapsam dışıdır.
- Örnek dosyalar sentetiktir; gerçek benchmark için anonimleştirilmiş en az 20 belge önerilir.
