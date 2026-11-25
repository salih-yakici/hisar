# TL kararı — EN2 `enum-maps.test.ts` CI süresi (2026-11-25)

Bağlam: EN2 teslim kapısı (`docs/denetim/2026-11-25-en2-teslim.md`) bulgu 2 — plan adım 6, S18 testinin CI süresinin
teslimden önce ölçülmesini istiyor; EN2 henüz CI'da koşmadı. Yerelde S18a 13 071 ms, `TRIAL_TIMEOUT_MS = 120_000`.

Soru: "Plan, yeni S18 testinin (enum-maps.test) süresinin push'tan önce CI'da ölçülmesini istiyor. Test yerelde 13 sn
sürüyor, zaman aşımı sınırı 120 sn. Nasıl ilerleyelim?"

TL cevabı (aynen): "Push sonrası ölç (Önerilen)"

Seçeneğin metni: push'tan sonraki ilk CI koşusunda süre kayda yazılır; süre 60 sn'yi aşarsa ayar K10 lint planında
düzeltilir.
