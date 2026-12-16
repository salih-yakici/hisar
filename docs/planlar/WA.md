# WA — Asistanın internette araması: platform anahtarlı Brave Search, kurum başına sayaç ve aylık sınır

**Durum: sürüm 1 (2026-12-16); TL onayı 2026-12-16 "Onaylı, devam (Önerilen)"; K1–K3 karara bağlandı (TL
kararları tablosu); sır yolu yönetici kararı. Ek metin: `docs/planlar/WA-ekler.md` (ADR-107
taslağı, §8 satırı).**

## Sayfa 1 — TL için

- **TL isteği (aynen):** "biz kendimiz yapalım, token bizde dursun. Müşterinin işi görülsün". Kararlar: sağlayıcı
  Brave Search API; anahtar platformun (kurum girmez); sayfa açma bugünkü tarayıcıyla, değişmez.
- **Amaç:** asistan ayarında "İnternette ara" açılınca asistan internette arar ve sonuçla cevap verir. Kurulum yok.
- **Kabul:** (1) kapalıyken davranış ve tanım parmak izi aynı; (2) açıkken portal, önizleme, API, görev ve
  değerlendirmede arama çalışır, gömülü pencerede yok; (3) kurum ve asistan başına aylık arama sayılır, sorgu metni
  hiçbir yerde saklanmaz ya da loglanmaz; (4) ay sınırı dolunca model "Bu ayın web araması sınırı doldu" der, koşu
  sürer; (5) anahtar kasada, istek yalnızca `api.search.brave.com`'a gider; (6) ayarda "sorgu yurt dışındaki arama
  hizmetine gider" notu görünür.
- **Riskli alanlar:** güvenlik (yeni dış çıkış, sır, sorgu dışarı çıkar — security veto); veri (yeni tablo, göç);
  modüller arası sözleşme (studio araç listesi); üretilen şema (`features.web_search`, portal içi); dış API: şema
  değişmez, koşu adımında yeni araç adı görünür; kalite: kaynak koruması kuralına web araması eklenir (ai-quality).
- **Kapsam dışı:** ticari yansıtma ve fiyat; sonuç önbelleği (Brave koşulu, aşağıda); gömülü pencere ve ses
  kanalında arama; kurumun kendi anahtarı; arama sonucunun `metadata.sources`'a girmesi; SearXNG.
- **K1 — Çağrı yolu? (karar: öneri)** Öneri: kendi ince adaptörümüz Brave'e doğrudan, mevcut `mcp-egress` vekilinden; yalnızca
  agent-service ve runs-worker, yalnızca `api.search.brave.com:443`; anahtar kasada. Alternatif: LiteLLM'in hazır
  `search_tools` özelliği. Daha az altyapı ister, ama hata logunda sorgu metni tam adresle basılıyor (ölçüldü). Bu
  "içerik loglanmaz" kuralını bozar.
- **K2 — Sorgudaki kişisel veri? (karar: öneri)** Öneri: sorgu, kurumun koruma kurallarıyla (TCKN, IBAN …) maskelenerek gider;
  mevcut maskeleme sözleşmesi kullanılır. Alternatif: yalnızca ayardaki uyarı, karar kurumun.
- **K3 — Aylık sınırın önerilen varsayılanı? (karar: öneri)** Öneri: kurum başına 300; panel kuralıyla 0 = sınırsız; operatör
  değiştirir, kurum görür. Alternatif: 1000 (platformun aylık ücretsiz kredisi kadar).
- **Adım → sahip:** 0 TL (Brave hesabı, koşulların teyidi) · 1 platform-engineer · 2 agent-engineer ·
  3a integrations-engineer · 3b devops · 4 frontend-engineer.
- **Risk:** Brave'in Search planında sıfır veri saklama yok (yalnızca kurumsal plan). Sonuç saklamak özel plan
  istiyor. İzin listesi kipindeki kurumda sonuç sitesi tarayıcıyla açılamaz (bugünkü kural).

## Teknik ek

### Bugün (ölçüldü, main 73cff6f8)

- Yerleşik araçlar `modules/studio/contract/definition.py::BUILTIN_TOOLS` (4 araç). Tanımın `tools` listesi,
  `tools_per_assistant = 6`. Harness yürütmesi `modules/harness/services/toolbox.py` (`SCHEMAS`, `_run_builtin`).
  Ön yüz kutucukları `frontend/src/features/assistants/tools.ts::TOOLS`. Adım etiketleri
  `frontend/src/components/shared/chat/steps.tsx`.
- Tarayıcı: `ToolSetup.browser_tools`, `domain/policy.py::BROWSER_CHANNELS` (portal, preview, eval, api, task).
  Kurumun internet kipi `allowlist` ise yalnızca listedeki alanlar açılır (ADR-081). Google arama sayfası
  `net::ERR_ABORTED` alıyor (TL gözlemi).
- Kurulum bayrağı deseni: `BROWSER_ENABLED` (`apps/agent_service/config.py`, `apps/shared/config.py`) →
  `/auth/me` `features.browser` (`apps/portal_api/dependencies.py`, `api/platform/schemas.py::FeaturesOut`).
- Çıkış: agent-service ve runs-worker `egress` ağında değil. `mcp-egress` (squid) `egress` alt ağına genel 443
  tüneli veriyor (`infra/mcp-egress/squid.conf`). Yalnızca CONNECT satırı loglanıyor; adres yolu ve sorgu loglanmıyor.
- Kasa: servis sırları `infra/openbao/services.toml` › `[services.agent-service.env]`, `[services.runs-worker.env]`.
  `.env` tohum, `make bao-import` (docs/18).
- Kısıt: `hisar_core/limits/catalog.py` (`Limit`, `BOUNDS`) + `infra/limits.toml`. Panel etiketi
  `frontend/src/lib/limits/labels.ts` (`LIMIT_LABELS`, `CUSTOMER_LIMITS`). Koşu içi tekrar zaten sınırlı:
  `agent_calls_per_tool = 6`, `tool_call_timeout_s = 30`.
- Maskeleme: guard `TenantMasking.masker(tenant)` (`modules/guard/contract/masking.py`). Süreç içi çalışır,
  koruma servisi düşse de çalışır. Kullanıcısı: voice-service.
- Kaynak koruması: `modules/harness/domain/grounding.py::GROUNDED_WITHOUT_SOURCES`.
- **Ön doğrulama (LiteLLM v1.103.4 imajı, depo dışı):** `litellm/llms/brave/search/transformation.py` var.
  `/v1/search/{tool}` ucu ve `search_tools` yapılandırması çalıştı (`/v1/search/tools` → `web-search (brave)`).
  Sahte anahtarla istek Brave'e ulaştı: `SUBSCRIPTION_TOKEN_INVALID` 422. Ancak hata logu tam adresi basıyor:
  `…/res/v1/web/search?q=hisar+test&…`. `redact_messages_in_exceptions` bu yolu kapsamıyor. Fiyat tablosunda Brave
  satırı yok.
- **Brave (2026-12-16, brave.com/search/api ve api-dashboard › pricing):** Search planı 1000 istek 5 $. Aylık
  5 $ kredi ücretsiz. Kapasite 50 istek/sn. "LLM context" aynı planda; ayrı "Data for AI" planı artık yok.
  "Can I store results…? Yes, with a custom plan" → sonuç saklamak özel plan ister. Sıfır veri saklama yalnızca
  kurumsal planda. Ana sayfada "Up to $20 in free calls" yazıyor, fiyat sayfasında 5 $. Teyit: adım 0.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Arama aracı | `langchain_community` BraveSearch: kurulu değil, §8'de yok. LiteLLM `search_tools` (Brave, ölçüldü). Kendi adaptörümüz (httpx, §8'de) | K1 kararı: kendi adaptörümüz, tek dosya. LiteLLM hata logunda sorgu basıyor; düzeltmek LiteLLM'e ya da log hattına yama olur. Port `WebSearch`; sağlayıcı değişirse adaptör değişir |
| Biçim | (a) tanımda yeni bayrak; (b) connections REST bağlantısı (`api_connections_service.py`); (c) yerleşik araç `web_search` | (c): mevcut `tools` listesi; tanım alanı, şema ve parmak izi değişmez. (b) kurum başına bağlantı satırı ister: platform anahtarı her kurum satırına kopyalanır, kurum kurar, operatör onayına düşer. "Kurum kurmaz" şartına aykırı |
| Çıkış | `mcp-egress` (squid, ADR-021); ayrı `search-egress` (webhook-egress emsali) | `mcp-egress`: kaynak adresi ve hedef alanı dar kuralı. Yeni imaj yok; iç adres reddi aynı. Security ayrı vekil isterse YENİDEN |
| Sayaç | `runs.tool_calls` toplamı (KK `month_tokens` emsali); Redis kovası (`RateBucket`, ay penceresi yok); yeni tablo | Yeni tablo: aramadan önce tek UPDATE ile ayır-ve-say, eşzamanlı koşuda kesin. Ücretlendirme kaydı koşu sonuna ve koşu saklama süresine bağlı kalmaz |
| Önbellek | LiteLLM / Redis önbelleği | Yok. Brave koşulu: saklama özel plan ister. Koşu içi tekrar `agent_calls_per_tool` ile sınırlı (LangChain `ToolCallLimitMiddleware`) |
| Maskeleme | guard `TenantMasking` (mevcut sözleşme), yeni kod | K2 kararı: mevcut sözleşme. Yeni maskeleyici yok |

### Modül ve sözleşme (§2)

- **studio sözleşmesi:** `BUILTIN_TOOLS`'a `web_search`. Doğrulama aynı; kapalıyken tanım aynı (parmak izi aynı).
- **harness:** port `WebSearch` (sorgu, sonuç sayısı → başlık, adres, özet listesi; hata türü) + adaptör
  (httpx, `trust_env=False`, vekil açık, sabit adres, zaman aşımı `tool_call_timeout_s`). Logda yalnızca durum
  kodu ve süre. Araç `web_search` şunlar birlikteyse verilir: kurulumda açık (`WEB_SEARCH_ENABLED`), asistanın
  `tools`'unda var, kanal `BROWSER_CHANNELS`'ta. Sonuç modele kırpılmış metin olarak döner. Kaynak korumasında
  "dayanaklı adım" sayılır. Sınır dolunca, kurulumda kapalıyken ya da Brave hatasında Türkçe araç hatası döner,
  koşu sürer.
- **Tablo `web_search_usage`** (harness, göç 0120): `tenant_id`, `period_start` (kurumun saat diliminde ay başı),
  `assistant_slug`, `searches`. PK üçü, RLS, içerik yok. Kurum silinince gider (`multi-tenancy` listesi).
- **Kısıt:** `web_searches_per_month` (tenant; `BOUNDS` 0–100000; önerilen varsayılan 300, 0 = sınırsız; K3).
- **Portal içi şema:** `FeaturesOut.web_search: bool | None = None` (varsayılan değersiz yeni alan kuralı;
  daraltılmayacak, çünkü eski istemci alanı yok sayar). Dış API şeması değişmez. HTTP hata kodu eklenmez, çünkü
  sınır koşuyu kesmez. `errors.ts` değişmez.
- **Sır:** `BRAVE_API_KEY`. `.env` tohum → `make bao-import` → `hisar/agent-service`, `hisar/runs-worker`.
  Kodda ve testte değer yok.

### Etki haritası (§10, ADR-102 madde 4)

| Değişen | Tüketici | Adım |
|---|---|---|
| `BUILTIN_TOOLS` (studio sözleşmesi) | `studio/domain/dependencies.py::AGENT_TOOLS`, harness `toolbox.py` / `tool_setup.py`, katalog şablon doğrulaması, docs/03 tanım şeması | 1 (studio, docs/03), 2 (harness) |
| `GROUNDED_WITHOUT_SOURCES` | `answer_checks.py`, grounding testleri | 2 |
| `FeaturesOut` | `api-types.gen.ts`, `assistant-wizard.tsx` ve rota | 1 (üretilen dosya, bağlı dosya), 4 |
| Yeni kısıt anahtarı | `limits.toml` (bağlı dosya), `labels.ts`, docs/11, `make up-app` | 1, 4 |
| Araç adı `web_search` | `steps.tsx`, `lifecycle/diff-view.tsx`, `template-picker.tsx`, `step-try.tsx` (`TOOLS` tüketicileri) | 4 |
| Ağ ve vekil kuralı | `squid.conf`, `tests/test_egress_proxy.py` · `infra/compose.yml`, `test_compose_hardening` | 3a · 3b |

### Adımlar (sırayla; aynı dosya iki adımda yok)

0. **TL:** Brave hesabı (platform, ön ödemeli) ve kullanım koşullarının okunması. Konular: konuşma geçmişinde araç
   sonucunun kalması "saklama" sayılır mı, sonuçların LLM cevabında kullanımı. Anahtar `.env`'e operatör eliyle
   girer. Koşullar engelliyorsa dur.
   Aynı adımda ekler (`WA-ekler.md`: §8 satırı, ADR-107) TL onaylı commit ve anayasa değişikliği incelemesiyle
   yürürlüğe girer (yönetici). Kod adımları ondan sonra.
1. **platform-engineer:** `BUILTIN_TOOLS`, `Limit.WEB_SEARCHES_PER_MONTH` + `BOUNDS`, `apps/shared/config.py`
   `web_search_enabled`, `dependencies.py` + `FeaturesOut`. Bağlı dosyalar: `limits.toml`, `openapi.json`,
   `api-types.gen.ts`. Belgeler: docs/03, docs/11. Test: studio sözleşme testi (kabul / bilinmeyen araç),
   `test_openapi_contract`, `tsc -b` + `i18n-keys` / `enum-maps`.
2. **agent-engineer:** port, adaptör, araç, kanal kuralı, sayaç (göç 0120 + depo), `agent_service/config.py`,
   bağlama, grounding. Sorgu maskelemesi (K2). Belgeler: docs/02, docs/07. Test: birim (araç verilme koşulları, sınır
   mesajı, hata eşlemesi, logda sorgu yok); adaptör `MockTransport` (adres, başlık, vekil, `trust_env`); gerçek
   Postgres'te sayaç (eşzamanlı ayırma, RLS, ay sınırı kurum saat diliminde); göç gidiş-dönüş (otomatik).
3a. **integrations-engineer:** `squid.conf`: iki sabit kaynak → yalnızca `api.search.brave.com` 443.
   Test: `test_egress_proxy` (izinli alan geçer; başka alan ve iç adres 403).
3b. **devops** (compose: iki servise `egress` ağı ve sabit adres, `WEB_SEARCH_ENABLED`; `services.toml`;
   `.env.example`; `check-env`: bayrak açıkken anahtar şart; docs/18, docs/08). Test: `test_compose_hardening`.
4. **frontend-engineer:** Web tarayıcısı kartının yanında "İnternette ara" anahtarı (`tools`'a `web_search` ekler).
   Kurulumda kapalıysa bilgi notu, yurt dışı notu. `steps.tsx` etiketi, `LIMIT_LABELS` + `CUSTOMER_LIMITS`.
   Test: vitest (kart, adım etiketi, etiket listesi), `architecture` / `i18n-keys`.

### Doğrulama

Adım başı hedefli testler; teslimden önce tam takım bir kez, ön yüz kapıları ve `pip-audit.sh`. E2E yok.
Sunucuda TL: gerçek anahtarla bir arama. Vekil kaydında yalnızca `CONNECT api.search.brave.com:443`;
agent-service, runs-worker ve vekil loglarında sorgu metni yok. Kalite ölçümü sonda, güçlü modelle, TL.

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Çağrı yolu | TL 2026-12-16: "Kendi ince adaptörümüz (Önerilen)". Reddedilen: LiteLLM `search_tools` (hata logunda sorgu metni) |
| K2 | Sorgudaki kişisel veri | TL 2026-12-16: "Kurumun koruma kurallarıyla maskele (Önerilen)" — guard `TenantMasking`. Reddedilen: yalnızca uyarı |
| K3 | Aylık sınır varsayılanı | TL 2026-12-16: "300 (Önerilen)"; 0 = sınırsız. Reddedilen: 1000 |
| Plan | Onay | TL 2026-12-16: "Onaylı, devam (Önerilen)" |
| Sır yolu | Anahtarın kaynağı | Yönetici 2026-12-16: `.env` tohum → `make bao-import` → `hisar/agent-service`, `hisar/runs-worker`; `secrets-*` yan konteyner yok (o desen kasaya kendisi gitmeyen voice-agent / watermark için) |

### İzleme

| İstek | Madde |
|---|---|
| "biz kendimiz yapalım" | K1, hazır çözüm › Arama aracı, adım 2 |
| "token bizde dursun" | Sır (kasa), adım 0, 3b; biçim (c), kurum anahtar girmez |
| "Müşterinin işi görülsün" | Kabul 1–2, 6; adım 4; kanal kuralı |
| Sayaç ve aylık sınır | Tablo `web_search_usage`, `web_searches_per_month`, kabul 3–4, K3 |
| Önbellek | Hazır çözüm › Önbellek (yok, Brave koşulu) |
| Çıkış ve sır | Adım 3a, 3b, kabul 5 |
| Veri / KVKK | Kabul 6, K2, risk |
| Brave koşulları | Bugün › Brave, adım 0 |
