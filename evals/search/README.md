# Arama değerlendirmesi

`make eval-search` (infra/): geçici Postgres konteyneri, üretimle aynı göçler, gerçek ayrıştırıcı ve
parçalayıcı, gerçek gömme modeli (LiteLLM `embedding`, sistem anahtarı). Canlı veritabanına dokunmaz.

- `corpus/` — örnek Türkçe kurum dokümanları (kurgusal, müşteri verisi değil)
- `questions.json` — soru → beklenen dosya + başlığın son öğesi
- `run_eval.py` — liste birleşimlerine göre Recall@8 ve MRR tablosu; varsayılanda kaçanları listeler

Parçalama, gömme modeli, FTS kuralları veya RRF ağırlığı değişince yeniden koş; sonuç tablosu
`docs/06-rag-hatti.md › Ölçüm sonuçları`'nda.
