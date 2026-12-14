# TL kararı — Q4: eski model adı için istek eşanlamlısı yok (anayasa boşluğu, 2026-12-05)

Bağlam: Q4 tasarım kapısı (docs/denetim/2026-12-05-q4-tasarim.md, bulgu 3). Ana model değişince dışarıya görünen ad
`hisar-qwen3.8-27b` → `hisar-qwen4-35b-a3b` olur. ANAYASA §13 ve ADR-099 madde 4 istekte eski değerin bir sürüm
eşanlamlı kabul edilmesini istiyor; model kataloğu adlarını ayırmıyor. Bu bir anayasa boşluğudur; karar TL'nindir.

Soru (AskUserQuestion, K2): "Deneme üretim sunucusunda, claude/q4 dalıyla mı yapılsın? Model geçişinde sohbet 10–15 dk
kapalı kalır, deneme boyunca anlamsal koruma kapalıdır, API model adı hisar-qwen4-35b-a3b olur (asistanlar rol
kullandığı için etkilenmez)."

TL cevabı: "Evet, üretimde (Önerilen)"

Karar:
- Eski adla gelen istek "model yok" hatası alır; eşanlamlı tutulmaz (LiteLLM takma adı adı models.toml dışına yazar,
  §7.5; `[vllm.aliases]` yeni modeli eski adla gösterir).
- Ad değişikliği docs/03 duyuru tablosuyla yapılır; metni public-api-engineer onaylar (§11).
- Asistanlar rol adı sakladığı için etkilenmez.
- Kalıcı kural için ADR-099 eki taslağı Q4 planında; kabulde TL onayıyla işlenir.
