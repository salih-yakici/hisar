# TL kararı — SA: şef / alt asistan seti için tutarlılık testi

Tarih: 2026-11-28

Bağlam: 7. tur denetmen önerisi (`docs/denetim/2026-11-28-sa-tasarim-7.md`): `evals/patterns/scenarios_delegate.yaml` için
tutarlılık testi yok; yöneticinin sürüm 7 sorusundaki "test_eval_patterns yakalıyor" gerekçesi yanlıştı (TL'ye
düzeltildi). SA tam koşusu (a5dfe88f) 3993 geçti.

TL'ye soru: "SA tam koşusu temiz: 3993 test geçti (ruff temiz). Teslim kapısından önce tek açık soru: şef/alt asistan
setini (scenarios_delegate.yaml) denetleyen test yok (önceki sorumda 'test_eval_patterns yakalıyor' demiştim,
yanlıştı). Sette bilinmeyen araç ya da uzman adı kalırsa ölçümde modelin hatası sayılır. Ne yapalım?" (seçenekler:
"test-engineer eklesin (Önerilen)", "Riski kabul et").

TL'nin sözü (aynen): "test-engineer eklesin (Önerilen)".

Karar: test-engineer `backend/tests/test_eval_patterns.py`'ye modelsiz set tutarlılığı testi ekler (araç ve uzman
adları, kart yazma aracı, `required` sahibi, `facts_not` ifadeleri); ayrı commit, `TL istisnası:` bu kayda atıf yapar.
