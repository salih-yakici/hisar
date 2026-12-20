# LHR — LiteLLM hata yolunda istem içeriği loga düşmesin

**Durum: sürüm 1 (2026-12-20), TL onaylı (K1–K3 önerildiği gibi).**

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "dostum ayrı iş planla kullanıcı özel proje alanı, litellm işi, genel sohbetin düzenllenmesi asistan tasarım arayüzünün sadeleşmesi, yine asistan arayüzün araç seçimi alt asistan bunların hepsini düzeletelim." — bu plan "litellm işi" (GR kaydı §6, §7).
- **Amaç:** model geçidi bir isteği reddederken müşterinin yazdığı metni kendi loguna yazmasın (§7.7).
- **Kabul:** sunucuda dizi istem ve bilinen hata yollarında LiteLLM logunda soru metni 0; sohbet hatasında mesaj önizlemesi yok; `/v1/completions` K1'e göre kapalı ya da biçimsiz istemde 400; yapılandırma testi ayarın kaldırılmasını kırmızı yakalar.
- **Riskli alanlar:** güvenlik (içerik loglama, `security` veto) · dış API (`/v1/completions`, `public-api-engineer`) · kiracı, veri, kalite: yok.
- **Kapsam dışı:** LiteLLM sürüm yükseltmesi, LiteLLM koduna dokunma (yama, §1.1), GR resim işi.
- **Adım → sahip:** 1 ayar + test → devops · 2 kullanım ölçümü → TL · 3 K1 → devops + public-api-engineer (docs/03 duyurusu) + planner (ADR eki taslağı) · 4 sunucu doğrulaması → TL.
- **Risk:** kapatırsak bu ucu kullanan müşteri kırılır (önce ölçüm); açık kalırsa LiteLLM'in ayarı bu hatayı kapatmıyor.
- **K1 — `/v1/completions` dışarıya kapansın mı?** Öneri A: ölçüm 0 kullanım derse Traefik'te kapat (kod yok; ADR-104 madde 11 "açık kalır" kararına ek, duyuru). Alternatif B: açık kalır, LiteLLM'in ön çağrı kancasıyla "dize değilse 400" (kendi kodumuz geçide girer). C: yalnız adım 1, açık risk kabul (önerilmez).
- **K2 — Ölçümde kullanım çıkarsa?** Öneri: 30 gün tarihli duyuru (ADR-099 model emekliliği emsali), o süre B. Alternatif: doğrudan B, kapatma yok.
- **K3 — Geçmiş log satırları?** Öneri: adım 4'te Loki saklama süresinde iki desen sayılır; müşteri satırı çıkarsa `make log-forget` + security'ye bildirim. Alternatif: tarama yok, saklama dolunca gider.

## Teknik ek

### Bugün (ölçüldü)

Kaynak yerel imajdan okundu: `ghcr.io/berriai/litellm:v1.103.4` (`8a372e5c22ac`, `infra/compose.yml:276` sabitlemesiyle
aynı özet), yol `/app/.venv/lib/python3.13/site-packages/litellm`.

| Konu | Ölçüm |
|---|---|
| Hata metnine istem | `main.py:7457` `raise Exception(f"Unmapped prompt format … prompt={prompt} …")`; dalı: istem dize değil, ilk öğesi dize / tamsayı / liste değil (`main.py:7434-7455`). Ham `Exception` → `APIConnectionError` (500), yönlendirici `num_retries: 2` ile 2 kez yeniden dener |
| Loga yazan | `proxy/common_request_processing.py:1531` `log_llm_api_exception` → `verbose_proxy_logger.error/exception("… %s", e)`; `post_call_failure_hook` (satır 1540'tan sonra) logdan **sonra** çalışır, logu değiştiremez |
| Mesaj önizlemesi | `litellm_core_utils/exception_mapping_utils.py:2402` `redact_messages_in_exceptions is False` ise ``Messages: `<ilk 100 karakter>` `` ekler (`utils.py:5223` `get_first_chars_messages`); sohbet yolunu da kapsar |
| Ayar | `__init__.py:211` `redact_messages_in_exceptions: Optional[bool] = False`; kullanıldığı tek iki yer `exception_mapping_utils.py:2402` ve `integrations/SlackAlerting/slack_alerting.py:279`. `main.py:7457`'ye etkisi yok |
| Bizim yapılandırma | `infra/litellm/config.{vllm,ollama}.yaml` `litellm_settings`: `turn_off_message_logging: true` var, `redact_messages_in_exceptions` yok. `turn_off_message_logging` yalnız geri çağrı yükünü kapatır, hata iletisini değil |
| Log süzgeci | `_logging.py` `StdoutLogTruncationFilter`: yalnız base64 koşusunu kırpar (`MAX_BASE64_LENGTH_STDOUT_LOG`) ve uzunluğu sınırlar (`MAX_STRING_LENGTH_STDOUT_LOG` 4096); metni gizlemez. `JSON_LOGS: "True"` (`infra/compose.yml:288`) |
| Koruma bu yolu görmüyor | `llms/openai/completion/guardrail_translation/handler.py:76-110`: dizideki yalnız dize öğeler denetlenir; hepsi sözlükse koruyucu hiç çağrılmaz. Yani hazır koruyucular (generic guardrail, `custom_code`) ön denetim yapamaz |
| Dış yüz | `infra/traefik/dynamic.yml:203-210` `litellm-public`: `/v1/completions`, `/v1/embeddings`, `/v1/models`, `/health/liveliness`; geri kalanı `litellm-closed` (`deny`, `:239-244`). `api.*/v1/chat/completions` agent-service'e gider (`:169`), müşteri sohbeti LiteLLM'e doğrudan ulaşmaz |
| Önceki karar | ADR-104 madde 11 (S1, TL): "`/v1/completions` uç açık kalır"; reddedilenler: "kapatmak (çalışmayı bozar)" (`docs/adr/README.md:5801`, `:5816`) |
| İç kullanım | `git grep "v1/completions"`: kodda çağıran yok; yalnız guard-service satırsız istek dalı (`backend/modules/guard/services/redirect_stage.py:16`, testi `backend/tests/modules/guard/test_guard_service_redirect.py:137`) |
| Daha yeni sürüm | yerel `main-stable` 1.103.2 (daha eski), aynı satır; daha yeni sürümde düzeltme ölçülmedi (kapsam dışı) |

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Hata iletisinde mesaj önizlemesi | LiteLLM `redact_messages_in_exceptions` (v1.103.4'te var, `__init__.py:211`); `turn_off_message_logging` (zaten açık, bunu kapatmıyor) | `redact_messages_in_exceptions: true` — yığının kendi ayarı, kod yok |
| `main.py:7457` ham istem | LiteLLM ayarı (yok: ayarsız `raise`); log süzgeci (yalnız base64); `post_call_failure_hook` (logdan sonra); hazır koruyucular (dize olmayan öğeyi görmez); Loki / Alloy satır düşürme (docker json logu yine yazar, yama); Traefik'te kapatma; LiteLLM ön çağrı kancası | K1: A Traefik (yapılandırma, kod yok) önerilir; B ön çağrı kancası LiteLLM'in belgelenmiş eklenti noktası, kendi kodumuz; LiteLLM kaynağına dokunmak yama (§1.1), yok |
| Kullanım ölçümü | LiteLLM harcama kaydı (`/spend/logs`, `call_type` metin tamamlama, takım kırılımı); Traefik erişim logu | harcama kaydı: zaten var, kurum kırılımı verir; içerik yok |
| Geçmiş satır silme | `make log-forget` (Loki silme API'si, `infra/Makefile:389`) | var olanı kullan (K3) |

### Modül ve sözleşme

Modül kodu yok; yalnız `infra/litellm` (devops) ve `infra/traefik` (devops). Dış sözleşme: K1 A'da `/v1/completions`
dışarıdan kapalı (Traefik `deny` yanıtı, öteki kapalı yollarla aynı); B'de biçimsiz istem 400 (hata gövdesi LiteLLM
biçiminde, istem içermez; kod adı uygulamada public-api-engineer ile). C'de dizi istem 500 kalır (yalnız LiteLLM
kaynağıyla değişir, yama → yapılmaz).

### Etki haritası (§10, ADR-102 madde 4)

| Tüketici | Etki | Adım |
|---|---|---|
| `backend/tests/test_litellm_config.py` | yeni ayar iddiası (iki yapılandırma) | 1 |
| `infra/litellm/config.{vllm,ollama}.yaml` | ayar satırı | 1 |
| `docs/05-litellm-gateway.md` (içerik / log bölümü; `/v1/completions` satırları `:162`, `:225`, `:272`, `:276`) | ayar notu; K1'e göre uç satırları | 1, 3 |
| `infra/traefik/dynamic.yml` `litellm-public` | K1 A: yol çıkar | 3 |
| `infra/traefik/check-routes.sh` (`make proxy-test`) | K1 A: `/v1/completions` kapalı denetimi | 3 |
| `docs/08-dagitim.md:193` yol tablosu | K1 A: satır | 3 |
| docs/03 `:2499-2503` ve › Dış sözleşme değişiklikleri | K1 A / B: davranış ve duyuru satırı (public-api-engineer) | 3 |
| `docs/adr/README.md` ADR-104 madde 11 | K1 A: ek taslağı (planner, TL) | 3 |
| guard-service satırsız istek dalı ve testi (`redirect_stage.py:16`) | K1 A'da yol dışarıdan ölü; kod kalır (iç çağrı mümkün), kaldırma ayrı iş | yok (not) |
| `docs/01-mimari.md` LiteLLM satırı | uygulamada `git grep` ile bakılır | 1 / 3 |

### Adımlar

1. **devops** — iki yapılandırmaya `redact_messages_in_exceptions: true`; `test_litellm_config.py`'ye iddia (kırmızı
   örnek: ayar kaldırılınca test düşer, commit iletisinde kanıt); docs/05 notu. Test: birim (yapılandırma testi),
   `uv run pytest -q tests/test_litellm_config.py`, iki ruff. Danış: security.
2. **TL (sunucu)** — son 90 gün `/v1/completions` kullanımı: harcama kaydında metin tamamlama çağrı sayısı, takım
   kırılımı (yalnız sayı). Sonuç K1 / K2'yi belirler; kayda yazılır.
3. **devops** (K1'e göre) — A: `litellm-public`'ten yol çıkar, `check-routes.sh`'a kapalı denetimi, docs/08; docs/03
   duyuru ve davranış satırı public-api-engineer'ın adımı (aynı aşamada ayrı dosya), ADR-104 ek taslağı planner. B:
   ayrı ön doğrulama (kanca dize olmayan öğede 400 dönüyor mu, kanca logdan önce mi) sonra kod; kapsam genişlerse yeni
   sürüm. Test: yapılandırma testi + `make proxy-test` (yerel yığın).
4. **TL (sunucu doğrulaması)** — `update.sh` sonrası, bir deneme anahtarıyla: (a) `/v1/completions` dizi istem
   `[{"type":"text","text":"<işaretli soru>"}]` (A: dışarıdan kapalı yanıtı; iç ağdan da denenir, 500 ama logda işaret
   0), (b) karışık dizi `["…", {…}]`, (c) sohbet yolunda bilinen hata (kapalı model / aşırı bağlam / geçersiz parametre),
   (d) akışlı sohbette kopma. Her denemede `docker compose logs litellm guard-service` ve Loki'de işaretli soru metni ve
   ``Messages: ` `` sayısı 0. K3 taraması. Anahtar silinir.

### Doğrulama

Yerel: adım 1 ve 3 testleri + `make proxy-test`; yerel yığında 4(a)–(c) aynı desenle (logda işaret 0). Sunucu: adım 4
(TL). Teslim kapısı: reviewer, auditor, security (veto), public-api-engineer (K1 A / B).

### İzleme

| İstek | Madde |
|---|---|
| "litellm işi" | Amaç, kabul ölçütleri, adım 1–4 |
| "bunların hepsini düzeletelim" (ayrı iş) | LHR ayrı plan; GR planı değişmez (GR kaydı §7) |
| security kapsam önerisi (a) / (b) / (c) | adım 1 / K1 + adım 3 / adım 4 |
| "500 yerine 400" notu | Modül ve sözleşme (A: dışarıda yok, B: 400, C: 500 kalır) |
