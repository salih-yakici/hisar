# Arama değerlendirmesi

`make eval-search` (infra/): geçici Postgres konteyneri, üretimle aynı göçler, gerçek ayrıştırıcı ve
parçalayıcı, gerçek gömme modeli (LiteLLM `embedding`, sistem anahtarı). Canlı veritabanına dokunmaz.

- `corpus/` — örnek Türkçe kurum dokümanları (kurgusal, müşteri verisi değil)
- `questions.json` — soru → beklenen dosya + başlığın son öğesi
- `run_eval.py` — liste birleşimlerine göre Recall@8 ve MRR tablosu; varsayılanda kaçanları listeler

Parçalama, gömme modeli, FTS kuralları veya RRF ağırlığı değişince yeniden koş; sonuç tablosu
`docs/06-rag-hatti.md › Ölçüm sonuçları`'nda.

## Uzun doküman (`make eval-long`)

- `long/yapim-isleri-genel-sartnamesi.pdf` — Yapım İşleri Genel Şartnamesi (mevzuat; FSEK md. 31 kapsamında
  serbest metin), 31 sayfa
- `long/questions.json` — soru → **kanıt cümlesi** (parça içeriği kanıtı içeriyorsa isabet; başlık tanımadan
  bağımsız)
- `run_long.py` — parça kalitesi tablosu (ağsız: `--yalniz-parcalama`, `--goster N` ile parçaları yazdırır,
  `--max-token N` ile boyut denemesi) + Recall@8 / Recall@3 / MRR

