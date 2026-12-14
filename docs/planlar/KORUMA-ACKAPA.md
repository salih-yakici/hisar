# KORUMA-ACKAPA — Anlamsal koruyucuyu operatör / kurum bazında açılır kapanır yapmak

TL (2026-11-06): "koruma modeli belleği az ve default herkese açık, eğer çok istek gelirse bu tıkanacağı için
asistanlar yavaş çalışabilir. Bunun operatör tarafından açılır kapanır olması gerekir, ya da kurum bazında".
Durum: **KS kapsadı (madde 4 hariç)** — `docs/planlar/KS.md` (Anayasa / ADR etkisi › KORUMA-ACKAPA ile ilişki);
madde 4 (kapasite kartı) açık, İleride.

## Bugün

- Koruyucu `infra/litellm/hisar_guard.py` (ADR-025 b'): LiteLLM özel koruyucusu, `config.vllm.yaml` › `guardrails`,
  **`default_on`, tek ortak koruyucu** — kurum başına değil, her model çağrısında çalışır.
- Kullanıcı mesajında `during_call` (asıl çağrıyla paralel, işaret), modelin cevabında `post_call` (engel; akışta
  akış sonunda). Model yanıt vermezse istek geçer (K2, `guard.unavailable`).
- GPU: Qwen3Guard-Gen-8B, pay 0,15 (2026-11-06; 0,17'den) → ~24k token önbellek; 8k'lık 3, tipik kısa kontrolden
  ~10–12 eşzamanlı. Kurum kelime kuralları (ADR-019, `guardrail_rules_per_tenant`) ayrı ve hafif; bu iş onlara
  dokunmaz.

## Sorun

Her asistan çağrısı (araç döngüsündeki her tur dahil) koruma modeline gider. Eşzamanlı koşu artınca koruma
modelinin önbelleği dolar, istekler sırada bekler: `post_call` cevabın tamamlanmasını, `during_call` paralel olsa da
kapasiteyi tüketir → asistanlar yavaşlar. Kapatma yolu bugün yalnızca yapılandırma dosyası (tüm kurumlar birden).

## Hedef (taslak, plan aşamasında netleşir)

1. **Operatör anahtarı (genel):** konsolda "Anlamsal koruma: açık / kapalı" — tüm platform için; LiteLLM yeniden
   başlamadan (koruyucunun kendi ayarı / `guardrails-sync` yolu).
2. **Kurum bazında:** kurum ayarlarında (operatör konsolu › Kurum › Ayarlar) aç / kapa; varsayılan açık. Bugünkü
   kurum koruma uzlaştırması (`guardrail_reconciler`, `litellm_guardrails`) kurumun anahtarıyla seçici koruyucu
   üretir — önce LiteLLM'in kendi mekanizması (anahtar / ekip bazlı `guardrails`, `default_on: false` + kuruma
   bağlama) incelenir, `LITELLM_MAX_CALLBACKS` sınırı ölçülür (§6, yama yok).
3. **Kapsam seçimi (isteğe bağlı):** yalnızca cevap (`post_call`) ya da yalnızca kullanıcı mesajı; ara araç
   turlarında atlama (yalnızca kullanıcıya giden son cevap).
4. **Gözlem:** koruma modelinin önbellek doluluğu ve kuyruk süresi operatör kokpitinde (canlı kapasite kartı);
   eşik aşılınca uyarı.
5. Kapalı kurumda denetim kaydı (kim, ne zaman kapattı) ve portalde "anlamsal koruma kapalı" bilgisi.

## Açık sorular

- Kurum kapatabilir mi, yoksa yalnızca operatör mü? (Öneri: yalnızca operatör; kurum talep eder.)
- Kapasite yetmezse sırada bekleme mi, atlayıp işaretleme mi (K2'nin "model yoksa geç" kuralının yük altında
  uzantısı)?
- FP8 koruma modeli (~8 GB ağırlık, pay ~0,10) değerlendirme setiyle ölçülsün mü — kapasiteyi ~2 katına çıkarır.
