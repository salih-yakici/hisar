# LHR — LiteLLM hata yolunda istem içeriği saklanmasın, `/v1/completions` koruma açığı kapansın

**Durum: sürüm 3 (2026-12-20), TL onaylı (K5 §10). Sürüm 1 TL onaylıydı (K1–K3); sürüm 2 tasarım kapısı YENİDEN
(`docs/denetim/2026-12-20-lhr.md` §9 bulgu 1: K5 maliyeti); TL kararı §10: `disable_error_logs` eklenmez.**

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "dostum ayrı iş planla kullanıcı özel proje alanı, litellm işi, genel sohbetin düzenllenmesi asistan tasarım arayüzünün sadeleşmesi, yine asistan arayüzün araç seçimi alt asistan bunların hepsini düzeletelim." — bu plan "litellm işi". Ön yüz yok.
- **Amaç:** geçit, reddettiği isteğin metnini hiçbir yerde saklamasın (§7.7); `/v1/completions`'taki koruma atlatması kapansın.
- **Kabul (sürüm 1'den farkı kalın):** işaretli metin **dört yerde** 0: konteyner logu, Loki, **Langfuse hata izi, LiteLLM harcama / hata kaydı** (sürüm 1: yalnız log); sohbet hatasında mesaj önizlemesi yok; **karışık dizi istem dışarıdan modele ulaşmaz**; `/v1/completions` dışarıdan kapalı (Traefik düz metin 403); yapılandırma testi kırmızı örnekli. **İç ağdan biçimsiz istem logda kalır: açık risk olarak yazılır** (sürüm 1'deki "iç ağda 0" beklentisi yanlıştı).
- **Yeni bulgu (security):** `["zararsız", {sözlük}]` biçiminde sözlükteki metin koruma denetimine girmeden modele gidebiliyor; uç bugün dışarıya açık. Bu yüzden sıra: **önce ölçüm (bugün, kod beklemez) → kapatma**.
- **Riskli alanlar:** güvenlik (`security` veto: içerik saklama, koruma atlatması) · dış API (`public-api-engineer`) · veri: Langfuse ve harcama kaydı (silme TL kararı) · kiracı, kalite: yok.
- **Kapsam dışı:** LiteLLM yükseltmesi, LiteLLM koduna dokunma (yama), ön çağrı kancası (B; gerekirse ayrı sürüm ve kapı), guard-service satırsız dal temizliği.
- **Adım → sahip:** 0 ölçüm + ağ kanıtı → TL · 1 ayarlar + test → devops · 2 kapatma → devops, docs/03 → public-api-engineer, ADR-104 eki taslağı → planner · 3 sunucu doğrulaması → TL · teslim: reviewer, auditor, security, public-api-engineer.
- **Değişen kararlar:** K1 aynı (A). **K2 değişti:** B bu planda yok; kullanım çıkarsa ya da ölçüm 90 günü kapsamazsa B yeni plan sürümüyle gelir. **K3 değişti:** tarama dört yerde; silme aracı soruluyor. **K4, K5 yeni.**
- **K3 — Geçmiş kayıtlar?** Öneri: dört yerde iki desen sayılır (yalnız sayı); Loki'de `make log-forget`; Langfuse ve harcama / hata kaydında eşleşme çıkarsa silme yolu (Langfuse iz silme API'si / LiteLLM tablosunda satır silme) sayıyla birlikte TL'ye sunulur, kendiliğinden silinmez; konteyner json logu adım 2 dağıtımında konteyner yeniden kurulunca gider. Alternatif: yalnız Loki silinir, ötekiler saklama süresine bırakılır.
- **K4 — Ölçüm sürerken açık risk ve kapsam yetmezse?** Öneri: adım 0 bugün koşar; uç açık kaldığı süre (bugünden kapatma gününe) tarihiyle kayda girer ve TL yazılı risk kabulü verir. Harcama kaydı ≥ 90 günde kurum kullanımı 0 ama erişim logu 90 günü kapsamıyorsa (Loki varsayılanı 7 gün) **TL istisnasıyla hemen kapat** (public-api şart 1'den sapma, kayda yazılır). Alternatif: şart 1'e uy → K2 yolu (B yeni sürüm + 30 gün duyuru), açık o süre boyunca sürer.
- **K5 — karar verildi (TL, §10, "K5 önerinle uygundur"):** `disable_error_logs` **eklenmez**, hata kaydı varsayılan kalır (ayar portal analitiğindeki "Hatalı" oranını ve kopan akışın kısmi harcamasını siliyordu, §9); `failure_callback: langfuse_otel` kalır. Gerekçe ikisinde aynı: önizleme `redact_messages_in_exceptions` ile kalkar, dış `prompt=` yolu K1 A ile kapanır, kalan metin `_sanitize_error_information_for_spend_logs`'tan geçer. Adım 3 (iii) ve (iv) her denemede ölçer; dışarıdan denemede eşleşme çıkarsa dur. Reddedilen: `disable_error_logs: true`; `failure_callback` kaldırma.

## Teknik ek

### Bugün (ölçüldü)

Kaynak yerel imajdan: `ghcr.io/berriai/litellm:v1.103.4` (`8a372e5c22ac`, `infra/compose.yml:276` sabitlemesiyle aynı),
yol `/app/.venv/lib/python3.13/site-packages/litellm`. Denetmen ve security ölçümleri (kayıt §3, §5) aynı imajda.

| Konu | Ölçüm |
|---|---|
| Hata metnine istem | `main.py:7457` ham `raise Exception(f"… prompt={prompt} …")`; dal: istem dize değil, ilk öğe dize değil (ve `openai` / `azure` / `text-completion-*` dışında tamsayı / liste değil), `main.py:7433-7458`. → `APIConnectionError` 500, `num_retries` 2 (vllm), 1 (ollama) |
| Karışık dizi | `main.py:7434-7437`: ilk öğe dize ise her öğe `content`'e konur, sözlük öğesi de; koruma (`llms/openai/completion/guardrail_translation/handler.py:76-110`) yalnız dize öğeleri görür, hiç dize yoksa çağrılmaz. Modele ulaşıp ulaşmadığı canlıda ölçülmedi (sağlayıcı önekine bağlı) |
| Loga yazan | `proxy/common_request_processing.py:1531` `log_llm_api_exception`; `post_call_failure_hook` ondan sonra (`:3545` / `:3547`) |
| Mesaj önizlemesi | `exception_mapping_utils.py:2402` ``Messages: `<ilk 100>` ``, `redact_messages_in_exceptions` False iken; ayar `__init__.py:211`, `proxy_server.py:6158` `setattr` ile uygulanır. `main.py:7457`'ye etkisiz |
| Langfuse | `integrations/opentelemetry.py:2170`, `:2181` `_record_exception_on_span` → `:2217` `span.record_exception`, `:2268` `ERROR_MESSAGE`; `turn_off_message_logging` yalnız içerik yakalama kipini seçer (`:618`), hata metnini kesmez; `LangfuseOtelLogger` bunu devralır. Hata metnini kesen ayar yok (aranan: `opentelemetry.py` içinde `redact`, `message_logging`, `record_exception`) |
| Harcama / hata kaydı | `litellm_logging.py:3424`, `:5905-5917` `error_str=_redact_string(str(exception))`; `_redact_string` (`_logging.py:70`) yalnız sır gizler; süzgeç `spend_tracking_utils.py:1162-1177` `prompt=[…]` ve ``Messages: ` `` biçimini kaçırır. Hata satırı yazımı `proxy/hooks/proxy_track_cost_callback.py:155` `_should_track_errors_in_db()`; `general_settings.disable_error_logs: true` iken yazılmaz (`:548-560`), ama bu başarısız isteğin harcama yükünü tümüyle keser: kısmi akış harcaması (`:240-250`) ve portal "Hatalı" oranı (`backend/modules/platform/adapters/litellm_usage.py:24`, `:59`; `frontend/src/features/analytics/components/entity-explorer.tsx:214`) kaybolur (§9) |
| Bizim kullanım | LiteLLM harcama kaydının başarısız satırlarını portal analitiği okur (`litellm_usage.py:24`, `:59` → `entity-explorer.tsx:214` "Hatalı"); sürüm 2'deki "okuyan kod yok" ölçümü yanlıştı |
| Log süzgeci | `_logging.py` `StdoutLogTruncationFilter` yalnız base64 kırpar ve uzunluk sınırlar |
| Bizim yapılandırma | `infra/litellm/config.{vllm,ollama}.yaml`: `turn_off_message_logging: true`, `success_callback` / `failure_callback: ["langfuse_otel"]`; `redact_messages_in_exceptions` ve `disable_error_logs` yok |
| Dış yüz | `infra/traefik/dynamic.yml:203-210` `litellm-public`; geri kalanı `litellm-closed` `deny` (`ipAllowList` 255.255.255.255/32, `:21-23`, `:239-244`) → Traefik düz metin 403. `api.*/v1/chat/completions` agent-service'e (`:169`) |
| Ölçüm kaynakları | Traefik erişim logu JSON (`infra/traefik/traefik.yml:42`, `traefik.prod.yml.tmpl:70`) → Loki, saklama `OBS_RETENTION` (varsayılan 7 gün, `infra/compose.yml:1442`); LiteLLM harcama kaydı başarılı çağrıyı ve başarısız çağrıyı (`status = 'failure'`) yazar |
| Önceki karar | ADR-104 madde 11 "uç açık kalır"; Reddedilenler "kapatmak (çalışmayı bozar)" (`docs/adr/README.md:5801`, `:5816`) |
| İç kullanım | kodda `/v1/completions` çağıran yok; guard-service satırsız dal (`backend/modules/guard/services/redirect_stage.py:16`) |
| Doğrulanmayan | sunucudaki sağlayıcı öneki; `STORE_MODEL_IN_DB` ile DB ayarlarının yaml'ı ezip ezmediği (davranışla ölçülür, adım 3 c); konteyner json logunda `logging:` sınırı yok; `main.py:6759` Ollama gömme yolu girdiyi yazar (yalnız yerel) |

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Hata iletisinde mesaj önizlemesi | `redact_messages_in_exceptions` (var); `turn_off_message_logging` (açık, kapatmıyor) | `redact_messages_in_exceptions: true`; istisna metninin kendisinden kalktığı için log, Langfuse ve harcama kaydında birlikte temizler |
| Harcama / hata kaydı | `general_settings.disable_error_logs` (var, `proxy_track_cost_callback.py:558`); harcama süzgeci `_sanitize_error_information_for_spend_logs` | K5 (TL §10): ayar eklenmez — maliyeti "Hatalı" oranı ve kısmi akış harcaması (§9). Kaynak `redact_messages_in_exceptions` + K1 A ile kurutulur, kalan metin süzgeçten geçer; adım 3 (iv) ölçer |
| Langfuse hata izi | `turn_off_message_logging` (hata metnine etkisiz); OTEL içinde gizleme ayarı (yok); `failure_callback` kaldırma (var, yapılandırma) | K5 (TL §10): kalır, adım 3 (iii) ölçer; kaldırma reddedildi (hata izinin kaybı). Langfuse sunucu tarafında maskeleme kendi kodumuz olurdu, yok |
| `main.py:7457` ve koruma atlatması | LiteLLM ayarı (yok); log süzgeci (yalnız base64); `post_call_failure_hook` (logdan sonra); hazır koruyucular (dize olmayanı görmez); Loki satır düşürme (yama); Traefik kapatma; ön çağrı kancası | K1 A: Traefik kapatma (yapılandırma). Kanca (B) kendi kodumuz, bu planda yok (security şart 6) |
| Kullanım ölçümü | harcama kaydı (`call_type` `text_completion` + `atext_completion`); Traefik erişim logu (durum koduna göre) | ikisi birden, yalnız sayı (public-api şart 1, security şart 8) |
| Geçmiş silme | Loki `make log-forget` (`infra/Makefile:389`); Langfuse iz silme; LiteLLM tablosu | Loki var olan araçla; ötekiler K3 |

### Modül ve sözleşme

Modül kodu yok; `infra/litellm`, `infra/traefik` (devops). Dış sözleşme: `api.*` üzerinde `POST /v1/completions` kapalı,
Traefik'in düz metin 403'ü (JSON gövdesi yok; OpenAI istemcisi `PermissionDeniedError` görür); yeni Hisar hata kodu
yok, 404 / 410 için ara katman yazılmaz. Dizi istemde 500 dışarıda kalmaz; iç ağda 500 kalır (değiştirmek yama).

### Etki haritası (§10, ADR-102 madde 4)

| Tüketici | Etki | Adım |
|---|---|---|
| `infra/litellm/config.{vllm,ollama}.yaml` | `redact_messages_in_exceptions` (yalnız bu; `disable_error_logs` eklenmez, K5) | 1 |
| `backend/tests/test_litellm_config.py` `test_traces_go_through_otel_without_content` | `redact_messages_in_exceptions is True` iddiası; mevcut `turn_off_message_logging` iddiası korunur; `disable_error_logs` iddiası yok (security §7 şart 1'in bu kısmı K5 kararıyla geçersiz) | 1 |
| `docs/05-litellm-gateway.md` içerik / iz bölümü; `:162`, `:225`, `:272`, `:276` | ayar notu; `/v1/completions` satırları | 1, 2 |
| `infra/traefik/dynamic.yml` `litellm-public` | yalnız `Path(/v1/completions)` çıkar; yeni yol / önek yok | 2 |
| `infra/traefik/check-routes.sh` (`make proxy-test`) | kapalı: POST ve GET `/v1/completions`, `/v1/completions/`, `/completions`, `/engines/x/completions`, `/openai/deployments/x/completions`, `/V1/completions`, `%2F` biçimi; açık: `/v1/embeddings` (yoksa eklenir), `/v1/models`, `/health/liveliness` | 2 |
| `docs/08-dagitim.md:193` | yol tablosu | 2 |
| `docs/03-api-sozlesmesi.md:2499-2503`, `:2979-2980`, › Dış sözleşme değişiklikleri | uç listeden çıkar, "akışlı çıktı denetlenmez" kalkar, 403 düz metin yazılır, duyuru satırı (kayıt §4 metni); geçmiş satırlar (`:2944`) değişmez | 2 |
| `docs/adr/README.md` ADR-104 madde 11 | ek: gerekçe ölçümle düştü, pencere, iki kaynak, sayı, yerine `/v1/chat/completions`; madde metni değişmez | 2 (ayrı commit, anayasa incelemesi) |
| guard-service satırsız dal ve testi | dışarıdan ölü, kod kalır; temizlik ayrı soru | yok |

### Adımlar

0. **TL (sunucu, bugün, kod beklemez)** — (a) Kullanım: harcama kaydında `text_completion` + `atext_completion`,
   kurum takımı ve `status` (success / failure) kırılımı, sistem / ana anahtar ayrı; Traefik erişim logunda `api.*` `/v1/completions`, HTTP durumuna
   göre; iki kaynağın kapsadığı gün sayısı. Yalnız sayı, istem ve hata alanı okunmaz. (b) Ağ: sandbox ve MCP
   konteynerlerinden `litellm:4000`'e erişim denemesi, komut çıktısı kayda (erişebiliyorsa tetik: dur). (c) Deneme
   5(g) öncesi: anahtarla karışık dizi `["zararsız", {"type":"text","text":"<engellenecek işaret>"}]`; sonuç (engel /
   model cevabı) kayda. Açık kalma başlangıcı ve TL risk kabulü kayda (K4).
1. **devops** — iki yapılandırmaya `redact_messages_in_exceptions: true`; test iddiası; ayar kaldırılınca kırmızı çıktığı iki dosya için
   commit iletisinde; docs/05 notu. Test: `uv run pytest -q tests/test_litellm_config.py`, iki ruff. Danış: security.
2. **devops / public-api-engineer / planner** (K1 A, adım 0 sonucuna ve K4'e göre) — devops: `dynamic.yml`,
   `check-routes.sh`, docs/05 uç satırları, docs/08; public-api-engineer: docs/03 satırları ve duyuru; planner: ADR-104
   eki taslağı (ayrı commit). Test: `make proxy-test` (yerel yığın, 403 çıktısı), yapılandırma testi. Kullanım çıkarsa
   ya da K4 alternatifi seçilirse bu adım durur, B yeni sürüm.
3. **TL (sunucu doğrulaması)** — `update.sh` sonrası deneme anahtarıyla; her denemede işaret dört yerde sayılır:
   (i) `docker compose logs litellm guard-service`, (ii) Loki, (iii) Langfuse hata izi (exception olayı, `error.message`),
   (iv) harcama / hata kaydı: `status = 'failure'` satırında `error_information` içinde işaret 0 (security §7 şart 6'nın
   "failure satırı farkı 0" ölçümünün yerine; DB ayarının yaml'ı ezmesi (c)'deki önizleme sayımıyla görülür); yalnız
   sayı. Denemeler: (a) dışarıdan `/v1/completions` dizi istem → 403; iç ağdan anlamsız işaretle → `main.py:7457`
   istisnası loga, Langfuse hata izine ve süzgeçten geçerek harcama kaydına gidebilir: işaretin görüldüğü her yer
   sayıyla "iç ağ açık risk" diye yazılır, bu deneme durdurmaz; (b) karışık dizi dışarıdan → 403;
   (c) sohbet yolunda bilinen hata (kapalı model, aşırı bağlam, geçersiz parametre) → önizleme yok; (d) akışlı sohbette
   kopma; (e) `/v1/embeddings` sözlük dizisi; (f) sohbette geçersiz `content` parçası (sağlayıcı gövdesi yansıtabilir);
   (g) adım 0 (c)'nin kapatma sonrası tekrarı → 403. Dışarıdan yapılan denemelerde (a'nın dış kısmı, b–g) herhangi
   bir yerde işaret görünürse dur, yeni tur. Ardından K3
   geçmiş taraması (`Unmapped prompt format`, ``Messages: ` ``) dört yerde. Anahtar silinir.

### Doğrulama

Yerel: adım 1–2 testleri, `make proxy-test`, yerel yığında 3 (a)–(c) aynı desenle. Sunucu: adım 0 ve 3 (TL). Teslim
kapısı: reviewer, auditor, security (veto), public-api-engineer.

### İzleme

| İstek | Madde |
|---|---|
| "litellm işi" | Amaç, kabul, adım 0–3 |
| "bunların hepsini düzeletelim" (ayrı iş) | LHR ayrı plan; GR planı değişmez |
| Denetmen bulgu 1 (dört düzeltme) | Kabul (dört yer), adım 3 (i)–(iv), K3, hazır çözüm notu + K5 |
| Denetmen §9 bulgu 1 + TL §10 "K5 önerinle uygundur" | K5 kararı, hazır çözüm notu, Bugün tablosu, adım 0 (a) `status`, adım 1, adım 3 (iv) ve (a) iç ağ |
| security şart 1–8 | 1: adım 1 · 2: etki haritası check-routes · 3: adım 0 (b), 3 (a) · 4: adım 3, K3 · 5: 3 (e)–(g) · 6: kapsam dışı, K2 · 7: etki haritası docs/03 · 8: adım 0, K4 |
| public-api şart 1–8 | 1: adım 0 (a), K4 · 2: Modül ve sözleşme · 3: check-routes satırı · 4: docs/03 / 05 / 08 satırları · 5, 7: B ayrı sürüm · 6: ADR-104 eki · 8: kabul (iç ağ) |
| "500 yerine 400" notu | Modül ve sözleşme (dışarıda yok, iç ağda kalır) |
