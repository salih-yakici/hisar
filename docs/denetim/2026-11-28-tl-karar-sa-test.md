# TL kararı — SA: uzun iş senaryoları ve tests/test_eval_patterns.py

Tarih: 2026-11-28

Bağlam: SA tam koşusunda `tests/test_eval_patterns.py::test_scenario_set_is_consistent` kırıldı: test
`evals/patterns/scenarios.yaml`'da tam beş senaryo türü (her biri 2) bekliyor; TL onaylı set (adım 3, b55dd41d)
`uzun_is` türünde 4 senaryo ekledi. Test dosyası planın dosya listesinde yok; sahibi test-engineer.

TL'ye soru: "SA tam koşusunda bir test kırık çıktı: tests/test_eval_patterns.py, scenarios.yaml'da tam olarak beş
senaryo türü bekliyor; onayladığın set (adım 3) 'uzun_is' türünde 4 senaryo ekledi. (Import hatası düzeldi; bu kırık
onun altından çıktı.) Test dosyası planda yok ve sahibi test-engineer. Nasıl kapatalım?" (seçenekler: "test-engineer
güncellesin (Önerilen)", "Uzun işleri ayrı sete taşı").

TL'nin sözü (aynen): "test-engineer güncellesin (Önerilen)".

Karar: test-engineer beklenen türlere `"uzun_is": 4` ekler; ayrı commit, `TL istisnası:` satırı bu kayda atıf yapar.
