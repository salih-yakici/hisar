# BK — Borç kapanışı: refactor tarafında kalan taban, sınır dosyası, lint ve ekran borçları tek planda kapanır

**Durum: sürüm 1 (2026-11-25). TL kararları verildi, denetmen tasarım kapısı bekliyor.** TL kararları (2026-11-25): K1, K3–K11, K14 "Hepsi kabul (Önerilen)"; K2 "Kurum saat dilimi (Önerilen)"; K12 "Hayır, güncellenmedi"; K15 "Rapordan sonra sil (Önerilen)" (§ "TL kararları"). TL onayı: — (plan commit'inde yazılır)

- **Kaynak / TL isteği (aynen, 2026-11-25):** "refactor tarafında kalan eksikleri bitir" (RM ölçümü hariç). Yönetici
  notu: TL süreden şikâyetçi. Tek plan, tek tasarım kapısı ve adım başı commit isteniyor. TL'nin ek sorusu (aynen):
  "engine için 400 satır istisnası mı, mimari bölme mi" (K3).
- **Boyut:** M–L. 1 anayasa adımı, 21 kod adımı (adım başı commit) ve 1 commit'siz temizlik adımı. Kod adımları 8 sahip ajana dağılır (voice, test, platform, rag, agent, integrations, frontend, devops). Göç yok, yeni bağımlılık yok.
  Dış API değişmez.
- **Sıra ve çakışma:** EN2 kapandı (2026-11-25, push edildi). Bu plan şunları devralır:
  - `docs/planlar/BS.md`: ertelenmişti (TL 2026-10-15). Tetikleyicisini beklemeden kapanır, K1.
  - EN2 › İleride ve K10.
  - DZ3 / DZ5 ekran notlarının kalanı.

  RM ölçümü kapsam dışıdır, TL sunucuda koşar. DZ6 bu planda değildir (K11). Aynı dosyaya dokunan açık plan yok.
  Aşağıdaki "Sıra" bölümü aşama içi paralelliği verir.

## Bugün (ölçüldü, HEAD d55c6c44)

### 1. Taban listeleri (§15; boş olmayanlar)

| Taban | Girdi | Ayrıntı |
|---|---|---|
| `backend/tests/baselines/cross_service.json` | **7 dosya, 25 satır** | `apps/ops_api/{api/ops.py 5, api/schemas.py 2, api/templates.py 1, cli.py 6, dependencies.py 6, main.py 3, views/health.py 2}` → `apps.portal_api.*` |
| `backend/tests/baselines/apps_layers.json` | 1 | `apps/portal_api/api/platform/security.py` → `modules.platform.ports` (`SessionStore`, yalnızca `current_session` imzasında) |
| `backend/tests/baselines/timezone_literals.json` | **2 dosya, 3 satır** | `conversations/adapters/pg_feedback.py` `ratings_daily`; `harness/adapters/pg_run_stats.py` `daily`, `channels_daily`. Üçü de `AT TIME ZONE 'UTC'` |
| `backend/tests/baselines/pyright_standard.json` | 5 | TL kararı "Standart kipte kalsın" (`docs/denetim/2026-11-23-tl-karar-dz45-teslim.md`). Strict ölçümü, oturum geçici dizininde (pyright 1.1.414) |
| `frontend/src/baselines/s17-duplicate-blocks.json` | 4 | Hepsi aynı satırlar: 7 üyeli `@/components/ui/dialog` içe aktarma listesi + `} from` satırı (8 satırlık pencere) |
| `frontend/src/baselines/handwritten-api-types.json` | 1 | `features/voice/api.ts` `transcriptQueryOptions` → elle `BatchTranscript` (`features/voice/types.ts:29`) |

`pyright_standard` strict ölçümünün dökümü:

| Dosya | Strict hatası | Hatanın kaynağı |
|---|---|---|
| `apps/sandbox_service/dependencies.py` | 4 | Dördü de `kubernetes_asyncio` ve `k8s_agent_sandbox` satırlarında (`:9`, `:10`, `:23`, `:25`) |
| `hisar_core/objectstore.py` | 10 | aiobotocore / botocore |
| `harness/adapters/simple_eval_calculator.py` | 4 | simpleeval |
| `studio/adapters/avatar_image.py` | 1 | Pillow `resize`; tipi numpy'ye dayanır |
| `sandbox/adapters/k8s_cluster.py` | 152 | kubernetes_asyncio |

`dialog` listesi ölçümü (`git grep`): aynı 8 satır 4 dosyada geçiyor. 6 üyeli (Footer'sız) varyantı 2 dosyada.
Kural (`frontend/src/test/rules/structure.ts` `significantLines`) yalnızca `import ` ile başlayan satırı atlıyor; çok
satırlı içe aktarmanın üye satırlarını sayıyor. Yani bugünkü 4 girdi gerçek kopya blok değil, kuralın yanlış pozitifi.
Kodu değiştirerek atlatmak yama olur (§1.1 madde 5).

Boş tabanlar: domain / services, ruff `noqa` (DZ2 kuralları), `type_ignore`, S2–S12, `pyright_errors`.

İzsiz eski `noqa` girdileri:
- Ruff `noqa` tabanı yalnızca DZ2 kodlarını sayıyor. DZ2 öncesi kurallarda izsiz `noqa` var: E402 76 (çoğu
  `evals/` betiklerinde `sys.path` sonrası içe aktarma), F403 4 (`voice/contract/__init__.py`), E731 3, E501 2,
  ASYNC240 1, `infra/voice-agent` BLE001 1.
- Bunlar §15 taban listesinde değil. BK kapsamına alınmıyor (K14).

### 2. 400 satır sınırı (`backend/tests/test_modules.py` `MAX_LINES`, `frontend/src/architecture.test.ts` `MAX_LINES`)

| Dosya | Satır | Sahip | İçerik (ölçüldü) |
|---|---|---|---|
| `backend/modules/harness/services/engine.py` | 400 | agent-engineer | Tek sınıf `AgentEngine`: `run` + 11 aşama yöntemi; tek kurucusu `services/agent_runner.py:172` |
| `backend/modules/harness/contract.py` | 400 | agent-engineer | Değer kümeleri, ajan tanımı, koşu, tablo okuma protokolleri, iş akışı adları. 53 ad dışarıdan içe aktarılıyor |
| `backend/apps/ops_api/cli.py` | 400 | platform-engineer | `argparse` + bağlama. Kökte, giriş noktası. 32 `print` |
| `backend/apps/agent_service/dependencies.py` | 400 | agent-engineer | FastAPI sağlayıcıları + altyapı kurucuları. `build_harness_agent` / `build_eval_runner` / yeniden dışa aktarılan adlar `evals/` (ai-quality) tarafından içe aktarılıyor |
| `backend/modules/connections/domain/api_tools.py` | 399 | integrations-engineer | OpenAPI ayrıştırma (`:114–270`), elle işlem, istek kurma, yanıt, satır dönüşümü |
| `frontend/src/lib/errors.ts` | 398 | frontend-engineer | `ERROR_MESSAGES` 300 satır. Alan dosyası emsali var: `errors-{access,sandbox,voice}.ts` |
| `backend/modules/connections/contract/__init__.py` | 397 | integrations-engineer | Veri tipleri + iş akışı adları (`:241–275`) + 8 Protocol (`:276–397`). Paket emsali `rules.py`, `values.py` |
| `backend/apps/portal_api/dependencies.py` | 396 | platform-engineer | Altyapı sağlayıcıları |
| 390–395 arası | 394–390 | çeşitli | `voice/contract/core.py` 394, `harness/services/tool_middleware.py` 393, `connections/services/mcp_service.py` 392, `hisar_core/durable.py` 392, `harness/services/harness.py` 390 (K3) |

300 satır üstü: backend 28, ön yüz 25 dosya (bölünme sinyali, sınır değil).

### 3. K10 (`!` / `as`)

`eslint.config.js` yalnızca `tseslint.configs.recommended` kullanıyor. Sayımlar ESLint 10.11.0 ve typescript-eslint
8.71.0 ile, kural komut satırından açılarak yapıldı:

- **`@typescript-eslint/no-non-null-assertion`:** ürün kodunda 17 bildirim, 15 satır, 12 dosya. EN2 "8 yer"
  demişti; ölçüm büyüdü. Yerler:
  - `components/shared/assistant-avatar.tsx:99,123`
  - `components/shared/chat/chat-conversation.tsx:265`
  - `features/access/components/role-assignments-sheet.tsx:59,62`
  - `features/analytics/components/quality-vs-feedback-chart.tsx:89,94,99,100`
  - `features/assistants/components/dependency-issues-parts.tsx:74`
  - `features/assistants/components/template-readiness-parts.tsx:160`
  - `features/assistants/components/wizard/step-try.tsx:93`
  - `lib/answer-format.ts:150`
  - `lib/voice-call/transport.ts:258`
  - `main.tsx:23`

  Test dosyalarında 37 bildirim (e2e 4).
- **`consistent-type-assertions` (`assertionStyle: never`; `as const` serbest):** ürün kodunda 132, testlerde 205.
- **`no-unsafe-type-assertion`:** tip bilgili lint (`projectService`) ister.
  - Ürün kodunda 109 bildirim, 76 dosya (`lib/sso.ts:31` dahil); testlerde 90.
  - Ölçülen süre: `eslint src` tip bilgisiz 9,8 sn, tip bilgili 12,8 sn.
- **ESLint 10'un toplu bastırması** (`--suppress-rule`, `eslint-suppressions.json`), kaynakta doğrulandı:
  - `node_modules/eslint/lib/cli.js:497–507`: artık oluşmayan bastırma varsa çıkış 2;
  - `lib/services/suppressions-service.js:172–182`: sayı aşılırsa bütün iletiler raporlanır.

  Yani tam eşitlikli cırcır, hazır.

### 4. EN2 › İleride kalemleri

| Kalem | Ölçüm |
|---|---|
| `CollectionAccess` | `features/collections/types.ts:12`, **hiç kullanılmıyor**: tek geçtiği yer tanımı. Üretilen karşılığı `collectionOutAccessValues`. S16 yalnızca `lib` / `components/shared`'e bakıyor |
| `roles.ts` `ROLES` | EN2'deki gerekçe değişmedi: yeni rol bir yetki tasarımı kararıdır (§7.18) |
| Guardrail 80 / 40 | Arka uç `modules/platform/contract/guardrails.py:35–36` (`KEYWORD_MIN, KEYWORD_MAX = 2, 80`, `PATTERN_MIN, PATTERN_MAX = 3, 40`) kod sabiti, `limits.toml`'da değil. Ön yüz `features/guardrails/schemas.ts:34–35` elle eşit tutuluyor; iletilere sayı gömülü (`"2–80 karakter"`, `"3–40 karakter"`). `custom-rules.tsx:114` `maxLength={24}`, `preview-panel.tsx:59` `maxLength={4000}` (`PREVIEW_MAX`) |
| docs/10 atfı | `docs/10-portal-tasarim.md:901` hâlâ "(ADR-094 ek 8, ADR-098 ek 2)" diyor; doğrusu "ADR-098 ek 3" |
| Eski hata kodu adları | `lib/errors.ts:164` "eski adlar … bir sürüm eşanlamlı, sonra silinir" yorumunun altında gerçekten eski olan yalnızca `mcp_url_not_public`, `mcp_url_unresolvable` (DZ4 adım 3; `errors.test.ts` `OTHER_CODES`). Yorumun altındaki kalan 70 satır güncel kodlar; yorum yanlış yerde (K12) |

### 5. Ekran kusurları

| Kusur | Kayıt | Durum |
|---|---|---|
| `features/mcp/components/api-connect-form.tsx`: 390 px'te 16 px yatay taşma (OpenAPI kaynak `fieldset` + `textarea`) | `docs/denetim/2026-11-25-en2-gorsel-dogrulama.md:14` | Açık. `fieldset`'in varsayılan `min-width: min-content`'i olası neden; adımda tarayıcıda doğrulanır |
| Analitik çağrı listesi 390 px taşması | Yazılı kayıt bulunamadı (`git grep` docs/denetim, docs/planlar) | Doğrulanacak: adım 17 önce ölçer |
| MCP bağlantı satırı 390 px (DZ3 H4) | DZ5 adım 11 | DZ5'te kapandı; adım 17'de yalnızca yeniden bakılır |

### 6. Diğer

- **Operatör konsolu (`http://ops.localhost:8088/ops`):** parola + TOTP (docs/18:125, :140). EN2 teslim kapısının
  2. turunda tarayıcı doğrulaması yapılamadı, TL §13 şartından vazgeçti (`docs/denetim/2026-11-25-en2-teslim-2.md`).
  Yığında TOTP kütüphanesi yok (`backend/pyproject.toml`). e2e'de operatör senaryosu yok.
- **Eski çalışma kopyaları (`git worktree list`):**
  - `…/scratchpad/rm-pe-wt` @ 9ce1dd75 (ayrık);
  - `…/scratchpad/wt` @ db9b907c (ayrık);
  - `.claude/worktrees/silly-goldstine-f7e11f` @ a0aa388b, dal `claude/silly-goldstine-f7e11f`.

  İzlenmeyen dosyalar: `evals/reports/2026-10-16-harness.md`, `hazir-sesler/`.
- **Süreç kökü listesi:** `tests/arch_rules.py:42` `ENTRY_POINTS` içindeki `ops_main` ve `ops_dependencies` adlı
  dosyalar depoda yok (`git ls-files | grep ops_main` 0). Bunlar M6 öncesinden kalma, ölü izin adları.
- **Sahiplik boşluğu:** `backend/pyproject.toml` `team-workflow` matrisinde yok. Dosya taşıyan adımda
  `[tool.pyright] strict` yol satırı değişmek zorunda; değişmezse yeni dosya standart kipe düşer ve
  `pyright_standard` kırılır.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| ops-api'nin portal-api iç modüllerinden kopması | (a) `apps/shared/` ortak bileşim paketi (BS K1 a); (b) `hisar_core`'a taşımak; (c) ops'u portal paketinin ikinci giriş noktası yapmak; (d) kopyalamak | (a). (b) B6'ya aykırı: ayarlar, şemalar ve sağlık görünümü iş kavramı taşır. (c) müşteri portalının operatör kodunu yüklememe güvencesini (`test_customer_portal_does_not_import_operator_modules`) ve BS'nin "ayrı imaj" yönünü tersine çevirir. (d) tekrar (§4.2.7). Yeni bağımlılık yok (K1) |
| Sınır dosyalarının bölünmesi | 400 satır istisnası (izin listesi); bölme | Bölme (K3). İstisna kuralı görünmez kılar (§1.1 madde 5). Paket emsali: `connections/contract/`, `platform/contract/` (M4). Bağlama emsali: `apps/portal_api/wiring/`. Komut emsali: `apps/ops_api/commands/{jobs,realms,limits}.py` |
| `!` / `as` lint kuralı | typescript-eslint 8.71.0 (kurulu): `no-non-null-assertion`, `no-unsafe-type-assertion`, `consistent-type-assertions`; taban için ESLint 10 toplu bastırma (`eslint-suppressions.json`) ya da `frontend/src/baselines` + elle sayım | Kurulu paketin kuralları ve ESLint'in kendi cırcırı (kaynakta doğrulandı, Bugün § 3). Kendi sayım kodumuzu yazmayız. Tip bilgili lint için ek paket gerekmez, `typescript-eslint`'in `projectService`'i yeter (K4) |
| S17 yanlış pozitifi | Kodu yeniden biçimlemek; kuralda içe aktarma bildirimlerini saymamak | Kural düzeltilir. Kod atlatması yama olur. `structure.ts` zaten TypeScript AST'si kullanıyor (`ts.ImportDeclaration` aralığı) |
| Elle `BatchTranscript` | Portal ucuna yanıt şeması (FastAPI `response_model`) → `gen:api` | Yığının mekanizması. Dış `/v1` ucu ve şeması dokunulmaz, `public-api-engineer` onayı gerekmez |
| Operatör ekranı tarayıcı doğrulaması | (a) yerel sınırlı test operatörü + TOTP kodu; (b) Playwright e2e senaryosu; (c) TL kendisi bakar (bugün) | (a) önerilir (K10). TOTP kodu RFC 6238 ve stdlib `hmac` ile üretilir (10 satır, `tools/`). `pyotp` yığında yok; tek kullanımlık geliştirme aracı için bağımlılık eklenmez (§6, `file-saver` emsali). (b) e2e yalnızca TL isteyince koşar, her ekranda kullanılamaz |
| Çalışma kopyası temizliği | `git worktree remove`, `git branch -d` | Git'in kendi komutu; TL onayıyla (K15) |

## Tasarım

### İlke

- **Davranış aynı, dış yüzey aynı.** Bölme ve taşıma adımlarında şunlar değişmez:
  - modülün `contract` paketinden içe aktarılabilen adlar;
  - HTTP uçları;
  - OpenAPI. `npm run gen:api` sonrasında `git diff --exit-code -- frontend/src/lib/{openapi.json,ops-openapi.json}` 0 olmalı.

  Tek görünür değişiklik saat dilimi adımında (adım 13–15, K2).
- **Taşınan sembol, tüketicileri adım sahibinin yollarında olduğu ölçüde taşınır.** Başka sahibin dosyasındaki
  içe aktarmayı değiştirmek gerekiyorsa üç adım uygulanır (B8 / §7.9):
  1. ekle: yeni yer, eski yerde yeniden dışa aktarım;
  2. tüketici geçer;
  3. kaldır.

  Aşama sonunda yeniden dışa aktarım kalmaz. **Yama değildir, çünkü** B8'in "ekle → taşı → kaldır" sırasıdır ve aynı
  aşamanın son adımında silinir; teslim kapısı bakar.
- **Sınır dosyası hedefi:** bölünen her dosya ≤ 300 satır (bölünme sinyalinin altı). Yeni dosya da ≤ 300.
- **Test:** davranış ölçülür, sabit tam dizi yok (EN2 3h dersi).
  - Taşıma adımlarında mevcut testler kanıttır.
  - Yeni kurallar kırmızı örnekle sınanır (§4.2 › Kod standardı).
  - Saat dilimi testleri beklenen günü `zoneinfo` ile testte hesaplar; elle yazılmış tarih listesi yok.

### D1 — `apps/shared/` (cross_service 25 → 0, K1)

Süreç değildir: `main.py` yok, `processes()` onu görmez. İki bileşimin ortak kodunu taşır. Kural (adım 2,
`tests/arch_rules.py`):
- süreçler `apps.shared`'i import edebilir;
- `apps.shared` hiçbir süreç paketini import etmez;
- alt katman tablosu (`APPS_LAYERS`) `apps/shared/<alt>` için de geçerli: `wiring/` "hepsi", `api/`, `views/`,
  `adapters/` tablodaki gibi;
- kökte yalnızca `__init__`, `config`, `http`.

Taşıma haritası (25 satırın her biri):

| Bugün (`apps.portal_api…`) | Hedef | Kullanan ops dosyaları (satır) |
|---|---|---|
| `config.PortalSettings`, `get_portal_settings` | `apps/shared/config.py` (`PortalSettings` adı aynı). `get_portal_settings` portal'da kalır | ops: `main`, `dependencies`, `cli`, `api/ops` (5) |
| `config.OpsSettings`, `get_ops_settings` | `apps/ops_api/config.py`. Böylece portal paketinde `get_ops_settings` hiç geçmez; `_OPS_FILES` boşalır, test sıkılaşır | ↑ |
| `api.platform.security.{cookie_name, client_ip, require_csrf}` | `apps/shared/http.py`. CSRF muaf yolları parametre olur: `csrf_guard(exempt, prefixes)`. Portal kendi listesini verir, ops boş liste. Ölçüldü: ops'ta muaf listesindeki yollardan hiçbiri yok, davranış aynı | `api/ops` (1), `main` (1) |
| `api.health.router` | `apps/shared/api/health.py` | `main` (1) |
| `api.schemas.{MetricsOut, NamedUsageOut, SsoConfigOut, UsageDayOut, AssistantHealthReportOut, LogoutOut}` | `apps/shared/api/schemas.py` (yalnızca bu altı şema ve bağımlıları; portal `api/schemas.py` geri kalanı tutar ve buradan içe aktarır) | `api/ops`, `api/schemas` (2) |
| `api.views.usage.{health_report_out, metrics_out}` | `apps/shared/api/usage.py` | `api/ops` (1) |
| `api.platform.sso.config_out` | `apps/shared/api/sso.py` | `api/ops` (1) |
| `api.studio.schemas.TemplateOut`, `api.studio.assistants.template_out`, `api.studio.template_export.render` | `apps/shared/api/templates.py` | `api/schemas`, `api/templates`, `cli` (3) |
| `views.assistant_health`, `views.assistant_health_service` | `apps/shared/views/` | `dependencies`, `views/health` (4) |
| `views.eval_setup_service` | `apps/ops_api/views/eval_setup_service.py` (yalnızca ops CLI kullanıyor) | `cli` (1) |
| `adapters.studio_collection_usage` | `apps/shared/adapters/`. Eski yerde geçici yeniden dışa aktarım; tüketicisi rag-engineer'ın `wiring/knowledge.py` dosyası (geçiş adım 4, silme adım 5) | `cli` (1) |
| `wiring.transaction.PgTenantScope`, `wiring.jobs.{build_model_reconciler, build_guardrail_reconciler}`, `dependencies.{assistant_roles, get_model_catalog, tenant_scope, usage_model_label}` | `apps/shared/wiring/{transaction,jobs,catalog}.py` | `cli`, `dependencies` (6) |

Notlar:
- Portal tarafındaki her içe aktarma yeni yola geçer. Kullanıcıların hepsi platform-engineer dosyası; tek istisna
  `wiring/knowledge.py` (rag-engineer).
- Testler: `tests/portal_api/api/test_eval_setup.py` ve `test_ops_api.py` test edilen kodun sahibine aittir
  (platform-engineer). `tests/contracts/knowledge/test_collections.py` rag-engineer'ındır (adım 3).
- Kesin sembol listesi adımda HEAD'den yeniden ölçülür. Ölçüt: `cross_service` boş, OpenAPI farkı yok.

**`apps_layers` (1 → 0):** `current_session` (`SessionStore` imzalı tek fonksiyon) `apps/portal_api/wiring/platform.py`'ye
taşınır. Bağlama "hepsi" iznindedir. `security.py` onu oradan içe aktarır; `api/` → `wiring/` içe aktarması zaten var
(`security.py:8`). Yönlendiriciler `current_principal`'ı yine `security.py`'den alır.

### D2 — Sınır dosyalarının bölünmesi (K3: istisna yok)

| Dosya | Bölme (koda bakılarak) | Dış yüzey |
|---|---|---|
| `harness/services/engine.py` 400 | `engine.py` (~110): `AgentEngine.__init__`, `run` (aşama sırası), `_start`. Kurucu, iki işbirlikçiyi bağımlılıklarıyla kurar.<br>`run_prepare.py` (yeni, ~140): `RunPreparation`, yani `select_tools`, `prompt`, `fit_context`, `prefetch` + `ATTACHMENT_MIN_RESERVE`; bağımlılıkları `limits`, `setup`, `search`, `library`, `mcp_tools`, `calculator`, `resolver`, `store`, `harness`, `router`, `wait_phrases`, `models`.<br>`run_graph.py` (yeni, ~140): `RunGraph`, yani `graph`, `tools`, `invoke`, `close_sessions`. Alt asistan araçları motorun `run`'ını çağırdığı için `run` kurucuda çağrılabilir olarak verilir (bugün `self.run`).<br>`run_resume.py` (var, 37 satır): `checkpoint`, `finish` buraya eklenir (~130). Kesintili çalıştırma, sürdürme ve bitiş tek dosyada; `resume_thread`, `sealed_thread` zaten burada | `AgentEngine(...)` imzası ve `AgentEngine.run` aynı; tek kurucusu `agent_runner.py`, dokunulmaz. `run_layers.py` ile birleştirme yapılmaz: 233 satır, eklenirse 300'ü geçer; yalnızca içe aktaran değişir |
| `harness/contract.py` 400 | `contract/` paketi (M4 emsali): `values.py` (5 `StrEnum`, `FIELD_TYPES`, `AGENT_SORTS`, `SAFE_TYPES`), `agents.py` (`ConfigField` … `AgentSource`, `fold_name`), `runs.py` (`StreamMode`, `STREAM_MODES`, `RunContext`, `RunValues`, `Runs`), `tables.py` (`GeneratedFile` … `HarnessTables`), `jobs.py` (iş akışı / kuyruk adları, `webhook_job`, `WORKFLOW_CLASSES`), `__init__.py` (belge dizesi + yeniden dışa aktarım, `platform/contract/__init__.py` biçimi; ~80) | `from modules.harness.contract import X` aynı. Adımda bir kez, oturum geçici dizininde ölçülür: önce / sonra genel ad kümesi eşit. Kalıcı test yazılmaz, sabit dizi yok. `pyproject.toml` strict satırı `modules/harness/contract.py` → `modules/harness/contract` (bağlı dosya, A1) |
| `apps/agent_service/dependencies.py` 400 | `apps/agent_service/wiring/infra.py` (yeni): `build_scaling`, `build_webhook_deliverer`, `build_sandbox`, `build_browser`, `build_file_store`, `build_marketplace_source`, `build_run_service`. Tüketicileri yalnızca agent-engineer yolları: `main`, `runs_worker`, `webhook_worker`, `tests/modules/{harness,sandbox}` | `evals/`'in içe aktardıkları (`build_harness_agent`, `build_eval_runner`, `CallerKey`, `PendingAction`, `StoredAssistant`, `input_budget`, `assistant_namespace`, `user_namespace`) ve başka modül testlerinin sağlayıcıları (`get_chat_service` …) `dependencies.py`'de kalır |
| `apps/ops_api/cli.py` 400 | `cli.py`: belge dizesi, `argparse`, yönlendirme, `operator_identity` (docs/18:111 atfı yerinde kalsın diye).<br>`apps/ops_api/wiring/` (yeni, bağlama "hepsi"): `eval_setup.py`, `templates.py` (dışa aktarma, paket yayımı), `tenants.py` (kurum / geçit / MCP komutlarının servis kurulumu).<br>Komut gövdeleri yalnızca sözleşme kullanıyorsa `commands/`'a gider (emsal `jobs.py`). `print` kuralı: `tests/test_logging.py` `CLI_PATTERN` `commands/`'ı kapsıyor; `wiring/` dosyası `print` etmez, sonucu döner | Komut satırı ve çıktılar aynı. Mevcut CLI testleri kanıt. D1'den sonra (aynı dosya, aynı sahip) |
| `apps/portal_api/dependencies.py` 396 | Kimlik / oturum / bildirim sağlayıcıları `wiring/platform.py`'ye (197 → ~280): `get_identity_provider`, `build_identity_providers`, `build_identity_provider`, `get_login_state_store`, `get_directory`, `smtp_security`, `get_notifier`, `get_identity_users`, `get_txt_resolver`. Tüketicileri yalnızca `main.py`, `wiring/platform.py`, `api/platform/security.py` (platform-engineer) | Kalan sağlayıcılar yerinde (tüketicileri birden çok sahipte). D1'in `assistant_roles` / `get_model_catalog` / `tenant_scope` / `usage_model_label` taşıması da buradan ~25 satır düşürür |
| `connections/domain/api_tools.py` 399 | `domain/openapi_spec.py` (yeni, ~170): `check_document`, `_Refs`, `_schema_of`, `parse_spec`, `_servers`, `_params`, `_request_body`, `_unique_name`, `_operation`, `ParseResult`, `SPEC_MAX_BYTES`, `OPERATIONS_MAX`, `REF_DEPTH`, `STRUCTURE_DEPTH`, `PARAM_LOCATIONS` | `api_tools.py`'de kalanlar: `Param`, `Operation`, sınıflandırma, `tool_name`, `DESCRIPTION_MIN` (`.claude/agents/integrations-engineer.md:122` atfı), `manual_operation`, `Request`, `build_request`, `render_response`, satır dönüşümü, `mcp_tool`, `bridge_token` (~230). `tests/db/test_api_connections_db.py` (test-engineer) `manual_operation`'ı buradan aldığı için o dosya değişmez. İçe aktaranlar `connections` içinde (`openapi_reader.py`, `ports.py`, `api_connections_service.py`) |
| `connections/contract/__init__.py` 397 | `contract/services.py` (yeni, ~125): 8 Protocol (`McpConnections` … `McpLookup`). `contract/jobs.py` (yeni, ~40): iş akışı / sınıf adları, `team_sync_job`, `provision_job`, `provision_job_id`, `WORKFLOW_CLASSES`. `__init__` yeniden dışa aktarır (~250) | Paket genel adları aynı (aynı tek seferlik ölçüm) |
| `frontend/src/lib/errors.ts` 398 | Alan dosyaları (emsal `errors-voice.ts`):<br>`errors-connections.ts`: MCP, REST API, araç kuralları, OAuth, onay bekleyen işlem kodları;<br>`errors-assistants.ts`: yaşam döngüsü, şablon, görev, koleksiyon kodları.<br>`errors.ts` kayıt defteri ve yardımcılarla ≤ 250. `errors.test.ts` alan dosyalarını `OTHER_CODES`'a ekler; yeni test: alan dosyalarının anahtarları ayrık (aynı kod iki dosyada yok) | `messageForCode`, `errorMessage`, `errorReference`, `guardRuleLabel` aynı |

390–395 arası beş dosya K3'e bağlı. Öneri kabul edilirse bu sürümde kapsam dışı ve izlemededir.

### D3 — Saat dilimi tabanı (3 → 0, K2)

`RunStats.daily` ve `channels_daily` (harness sözleşmesi) ile `FeedbackRepository.ratings_daily` (conversations
portu) günü UTC'ye göre grupluyor. Aynı depodaki `activity` ise kurumun dilimini parametre alıyor
(`pg_run_stats.py:62`). K2 önerisiyle (a):
- gün gruplaması kurumun diliminde: `AT TIME ZONE :tz`, değer `TenantAccount.timezone`'dan
  (`await uow.tenants.timezone()`, `usage_patterns.py:62` emsali);
- aralık sınırı da kurum gününde: `_p` yerine dilimli sınır kuran `_local_range(start, end, tz)`.

Görünür değişiklik: analitik ısı haritası, kanal grafiği ve memnuniyet günleri kurum gece yarısında bölünür.
LiteLLM'den gelen maliyet günleri (`litellm_usage.py:72` `/tag/daily/activity`) UTC kalır; satıcı API'si dilim almıyor.
Bu fark docs/11'e not edilir.

Sözleşme değişikliği B8 ile yapılır:
1. agent-engineer, `daily` / `channels_daily`'e anahtar sözcüklü `timezone: str | None = None` ekler. `None` iken
   bugünkü UTC davranışı sürer, taban satırı yerinde kalır.
2. platform-engineer görünümlerden dilimi geçirir; `ratings_daily` aynı adımda daralır, çünkü port, adaptör ve
   çağıranı aynı sahipte.
3. agent-engineer parametreyi zorunlu yapar, `None` dalını ve iki taban satırını siler.

Yama değildir, çünkü B8'in genişlet → taşı → daralt sırasıdır ve 3. adımda kalkar.

### D4 — Ön yüz

- **Ses dökümü tipi:** önce voice-engineer, portal ucu `GET /voice/batches/{id}/items/{item}/transcript`'e
  (`apps/portal_api/api/voice/batches.py:104`) `BatchTranscriptOut` yanıt şeması ekler:
  - `text: str`;
  - `duration: float | None`;
  - `segments: list[TranscriptSegmentOut] | None`.

  Alanların varsayılan değeri olmaz (`T | None = None` yok; üretilen tipte `number | null`, zorunlu anahtar). Bugünkü
  `dict` dönüşü ek alan taşıyorsa portalda düşer. Ön yüz yalnızca bu üç alanı okuyor (`types.ts:29–33`).

  Dış `/v1` ucu (`modules/voice/api/batches.py:77`) dokunulmaz. Ardından frontend-engineer üretilen tipe geçer,
  `BatchTranscript`'i siler ve taban satırını siler.
- **K10 lint:** `eslint.config.js`'e iki kural (K4):
  - `@typescript-eslint/no-non-null-assertion: error`;
  - tip bilgili `@typescript-eslint/no-unsafe-type-assertion: error`.

  İkisi de ürün koduna uygulanır. Test dosyalarının kapsamı K5. Yapılacaklar:
  - 15 `!` satırı düzeltilir: daraltma, erken dönüş ya da `?.` ile varsayılan. Davranış aynı; `main.tsx:23` kök
    öğesi yoksa açık hata fırlatır.
  - `lib/sso.ts:31` `SSO_STATUS[value as SsoStatus]` → `ssoStatusValues.includes(value)` tip yüklemiyle arama
    (EN2'deki `lookup` emsali, 88ab6808).
  - Kalan 108 tip dönüşümü `eslint-suppressions.json`'a yazılır (ESLint'in cırcırı).
  - Kural testi: `frontend/src/code-standard.test.ts`'e ESLint `Linter` ile kırmızı örnek (`x!` ve güvensiz `as`
    hata verir, `as const` vermez).
- **S17 kuralı:** `structure.ts` `significantLines`, `ts.ImportDeclaration` aralığındaki satırları saymaz. Kırmızı
  örnek iki şeyi ölçer: aynı içe aktarma listesi 3 dosyada → 0 ihlal; gerçek 8 satırlık kopya hâlâ 3. Taban 4 → 0.
- **Elle kopyalar:** `CollectionAccess` silinir (kullanılmıyor). Guardrail (K9 önerisi):
  - sayı tek yerde, `RULE_KIND` satırında `minLength` / `maxLength`;
  - iletilere `{{min}}–{{max}}` yer tutucu;
  - arka uçla eşitliği yorumda atıfla kalır (`modules/platform/contract/guardrails.py:35–36`).

  Kısıt değil biçim kuralı olduğu için `limits.toml`'a girmez.
- **Ekran:**
  - `api-connect-form.tsx`'te kaynak `fieldset`'ine `min-w-0` uygulanır (neden adımda tarayıcıda doğrulanır).
  - Analitik çağrı listesi 390 px'te ölçülür. Taşma varsa tablo kabı `overflow-x-auto` (tablo kendi içinde kayar,
    sayfa kaymaz; design-dna); yoksa kayda "taşma yok" yazılır.

### D5 — Anayasa adımı (A1, tek taslak, tek inceleme)

Taslağı planner yazar: `docs/planlar/BK-anayasa.md`. Yürürlük TL onaylı commit'le olur, ardından denetmenin anayasa
incelemesi gelir. Kod adımlarından 2, 8 ve 10'un ön koşuludur.
1. **ADR-069 eki + ANAYASA §4 ve §15.9:**
   - `apps/shared/` bileşim düzenine girer (D1 kuralı);
   - §15.9 "Kalan taban" satırı adım 4'ten sonra kapanır;
   - `BS.md` bu planla kapanır.
   - `ENTRY_POINTS` / §4'teki ölü `ops_main`, `ops_dependencies` adları kalkar. İzin listesi daralır, ama yine de
     kural kapsamı değişikliği sayılır.
2. **ADR-094 eki + ANAYASA §4.2 › Kod standardı tablosu ve §15:**
   - ön yüz satırına "`!` yok, güvensiz tip dönüşümü yok (typescript-eslint, tip bilgili)" eklenir;
   - §15 taban yerlerine `frontend/eslint-suppressions.json` eklenir (ESLint toplu bastırma, tam eşitlik:
     artık oluşmayan bastırma çıkış 2);
   - S17'de içe aktarma bildirimleri sayılmaz.
3. **ADR-098 eki + `.claude/skills/team-workflow`:**
   - matrise `backend/apps/shared` → platform-engineer eklenir;
   - `backend/pyproject.toml` → platform-engineer;
   - "Kaynağa bağlı dosyalar" kapalı listesine `backend/pyproject.toml` `[tool.pyright] strict` listesinde taşınan
     ya da bölünen dosyanın yol satırı eklenir.
4. **ANAYASA §13 Ekran + docs/18 (K10):** erişimi TL'de olan hesabın arkasındaki ekran yerel sınırlı test operatörüyle
   doğrulanır (devops aracı; hesap yalnızca yerel yığında, sunucuda açılmaz).

## Adımlar (adım başı commit)

Ortak kapılar:
- **Arka uç adımları:** `backend-gates` › Kapı komutları (ruff ×2, tam `uv run --frozen pytest -q`; pyright testi
  dahil) ve `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- **Ön yüz adımları:** `frontend-gates` › Kapı komutları (`gen:types` + `git diff --exit-code`, `tsc -b --noEmit`,
  `lint`, `prettier --check src e2e`, `vitest run`).
- **Şema dokunan arka uç adımı:** ek olarak `npm run gen:api` ve `npx tsc -b --noEmit && npx vitest run
  src/i18n-keys.test.ts src/enum-maps.test.ts` (ADR-098 ek 2).

Her commit'te `TL onayı:` ve `Denetim:` satırları; taban satırı silinen her commit'te
`Bağlı dosya: <yol> (sahip: test-engineer, danışıldı)`.

| # | Sahip | İş | Dosyalar | Kabul ve test (§9) | Belge |
|---|---|---|---|---|---|
| A1 | planner taslağı → TL commit'i | D5 (1–4) | `docs/ANAYASA.md`, `docs/adr/` (ADR-069, -094, -098 ekleri), `.claude/skills/team-workflow/SKILL.md`, `docs/planlar/BK-anayasa.md` | TL onaylı commit; denetmen anayasa incelemesi UYGUN | — |
| 1 | voice-engineer | D4: portal döküm ucuna `BatchTranscriptOut` | `apps/portal_api/api/voice/{batches,schemas}.py`, `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı) | API testi, `tests/portal_api/api/` döküm ucu: mutlu yol alanları, yetkisiz, çapraz kiracı 404 (var olanlar geçer, şema eklenir); `test_openapi_contract.py`; ön yüz `tsc -b` + S18 yeşil | docs/03 portal ses bölümü (üretilen) |
| 2 | test-engineer | D1 kuralı: `apps/shared` alt katmanı ve süreç dışı paket; `ENTRY_POINTS` ölü adlar | `backend/tests/arch_rules.py`, `backend/tests/test_architecture.py` | Kırmızı örnekler `tmp_path`'te: `apps/shared` → süreç içe aktarması yakalanır; `apps/shared/api` → `modules.x.adapters` yakalanır; süreç → `apps.shared` serbest. A1'den sonra | — |
| 3 | platform-engineer | D1 taşıma (yeniden dışa aktarım yalnızca `adapters/studio_collection_usage.py`) | `backend/apps/shared/**` (yeni), `backend/apps/{ops_api,portal_api}/**` (platform-engineer satırları), `tests/portal_api/api/{test_eval_setup,test_ops_api}.py`, `backend/tests/baselines/cross_service.json` (bağlı) | Kabul ölçütleri aşağıda (D1 kabul) | docs/08 › ops-api bölümü (ortak paket cümlesi) |
| 4 | rag-engineer | `wiring/knowledge.py` ve sözleşme testi yeni yola | `backend/apps/portal_api/wiring/knowledge.py`, `backend/tests/contracts/knowledge/test_collections.py` | `tests/contracts/knowledge`, `tests/modules/knowledge` yeşil | — |
| 5 | platform-engineer | Yeniden dışa aktarımı sil; `current_session` → `wiring/platform.py` (apps_layers) | `apps/portal_api/adapters/studio_collection_usage.py` (silinir), `api/platform/security.py`, `wiring/platform.py`, `backend/tests/baselines/apps_layers.json` (bağlı) | Tam takım; `apps_layers` boş; `git grep "portal_api.adapters.studio_collection_usage"` 0 | — |
| 6 | platform-engineer | D2 `ops_api/cli.py` | `apps/ops_api/{cli.py,wiring/**,commands/**}` | Komut testleri (`tests/portal_api/…ops…`, `test_logging` `print`); `cli.py` ≤ 300 | — |
| 7 | platform-engineer | D2 `portal_api/dependencies.py` | `apps/portal_api/{dependencies.py,wiring/platform.py,main.py}` | Tam takım; dosya ≤ 300 | — |
| 8 | agent-engineer | D2 `harness/contract` paketi | `modules/harness/contract/**` (yeni), `modules/harness/contract.py` (silinir), `backend/pyproject.toml` strict satırı (bağlı, A1) | Genel ad kümesi önce = sonra (tek seferlik ölçüm, rapora); `tests/contracts/harness`, `tests/test_modules.py` (sözleşme paketi kuralı), pyright testi | — |
| 9 | agent-engineer | D2 `engine.py` | `modules/harness/services/{engine,run_prepare,run_graph,run_resume}.py` | `tests/modules/harness` (koşu, onay, sürdürme, alt asistan, akış: davranış testleri değişmeden geçer); dört dosya ≤ 300; C901 / PLR0915 yeni `noqa` yok | `docs/07` motor bölümü dosya adları (varsa) |
| 10 | agent-engineer | D2 `agent_service/dependencies.py` | `apps/agent_service/{dependencies.py,main.py,runs_worker.py,webhook_worker.py,wiring/infra.py}`, `tests/modules/{harness,sandbox}` içindeki `build_sandbox` başvuruları | `tests/agent_service`, `tests/modules/{harness,sandbox}`, `tests/test_evals_import.py` (evals'in içe aktardıkları yerinde) | — |
| 11 | integrations-engineer | D2 `api_tools.py` → `openapi_spec.py` | `modules/connections/{domain,adapters,services,ports}`, `tests/modules/connections/test_api_tools.py` | `tests/modules/connections`, `tests/contracts/connections`; iki dosya ≤ 300 | — |
| 12 | integrations-engineer | D2 `connections/contract` | `modules/connections/contract/{__init__,services,jobs}.py` | Genel ad kümesi önce = sonra; `tests/contracts/connections` | — |
| 13 | agent-engineer | D3 genişlet (`timezone` anahtar sözcüklü, isteğe bağlı) | `modules/harness/contract/tables.py`, `modules/harness/adapters/pg_run_stats.py`, `tests/contracts/harness` sahtesi (`fakes/`, desen test-engineer) | Sözleşme testi gerçek Postgres + sahte: aynı kayıt kümesinde dilim verilince gün `zoneinfo` ile testte hesaplanan güne eşit (gece yarısı sınırının iki yanında birer kayıt); verilmeyince bugünkü sonuç | — |
| 14 | platform-engineer | D3 tüketici: görünümler dilimi geçirir; `ratings_daily` dilimli (port, adaptör, görünüm) | `apps/portal_api/views/{assistant_health_service,assistant_insights_service,usage_patterns}.py`, `modules/conversations/{ports.py,adapters/pg_feedback.py}`, `tests/contracts/conversations`, `backend/tests/baselines/timezone_literals.json` (bağlı, `pg_feedback` satırı) | Görünüm testi: kurum dilimi `Europe/Istanbul` iken 21:30 UTC kaydı ertesi güne düşer (beklenen gün testte `zoneinfo`'dan); `ratings_daily` sözleşme testi aynı yöntem | docs/11 (gün sınırı kurumdan, maliyet günleri UTC) |
| 15 | agent-engineer | D3 daralt: `timezone` zorunlu, `None` dalı silinir | `modules/harness/contract/tables.py`, `adapters/pg_run_stats.py`, sahte, `timezone_literals.json` (bağlı) | `timezone_literals` boş; `test_code_standard` saat dilimi kuralı yeşil | — |
| 16 | agent-engineer | `pyright_standard` 5 → 4 (K6): kubernetes istemcisi kurulumu `k8s_cluster.py`'de `in_cluster()` bağlam yöneticisine | `modules/sandbox/adapters/k8s_cluster.py`, `apps/sandbox_service/dependencies.py`, `backend/pyproject.toml` strict satırı (bağlı), `pyright_standard.json` (bağlı) | Adımın ilk işi ölçüm: dosya strict'e alınınca pyright 0 hata. Değilse adım durur, yöneticiye. `tests/modules/sandbox` | — |
| 17 | frontend-engineer | D4 ekran: `api-connect-form` taşması; analitik çağrı listesi 390 ölçümü; MCP bağlantı satırı yeniden bakış | `features/mcp/components/api-connect-form.tsx`, gerekirse `features/analytics/components/calls-list.tsx` | **Görsel doğrulama:** 1440×900 ve 390×844, açık / koyu, klavye; yatay kaydırma yok (`document.documentElement.scrollWidth <= innerWidth`, tarayıcıda ölçülür); kayıt `docs/denetim/<tarih>-bk-gorsel-dogrulama.md` (yönetici) | — |
| 18 | frontend-engineer | D4 ses dökümü tipi (1'den sonra); `CollectionAccess` silinir; guardrail yer tutucuları (K9); docs/10:901 atfı; `errors.ts` bölme; iki eski ad (`mcp_url_not_public`, `mcp_url_unresolvable`) **silinmez** (K12), "eski adlar" yorumu yalnızca bu iki satırın üstüne taşınır | `features/voice/{api,types}.ts`, `features/collections/types.ts`, `features/guardrails/{schemas.ts,components/guardrails-panel/custom-rules.tsx}`, `lib/errors*.ts`, `lib/errors.test.ts`, `locales/en/*`, `docs/10-portal-tasarim.md`, `frontend/src/baselines/handwritten-api-types.json` (bağlı) | `vitest run src/features/{voice,guardrails,collections} src/lib`; kural testleri; `errors.ts` ≤ 300; guardrail testi sınırı `RULE_KIND` satırından okur (`schemas.test.ts:76` deseni), sayı yazmaz | docs/10:901 |
| 19 | frontend-engineer | D4 K10 lint (A1'den sonra): kurallar, 15 `!`, `sso.ts`, `eslint-suppressions.json`, kural testi | `frontend/eslint.config.js`, `frontend/eslint-suppressions.json` (yeni), 12 dosya (Bugün § 3), `lib/sso.ts`, `src/code-standard.test.ts` | `npm run lint` 0; kırmızı örnek; **görsel spot kontrol:** avatar, kalite-geri bildirim grafiği, rol atama sayfası 1440×900 (davranış aynı) | docs/10 › Kod standardı |
| 20 | test-engineer | D4 S17 kuralı (A1'den sonra) | `frontend/src/test/rules/structure.ts`, `frontend/src/baselines/s17-duplicate-blocks.json` | Kırmızı örnek (D4); taban boş | — |
| 21 | devops | Yerel test operatörü (K10, A1'den sonra) | `infra/Makefile` (`kc-operator-test`), `tools/totp/` (stdlib RFC 6238), docs/18 | Yalnızca yerel yığında çalışır, `MODEL_BACKEND` / sunucu ortamında reddeder; TOTP aracının RFC 6238 ek B test vektörleri (`tools/` testi); operatör konsolu bu hesapla tarayıcıda açılır (ekran görüntüsü, kayıt) | docs/18 |
| 22 | devops | Çalışma kopyası temizliği (K15 "Rapordan sonra sil"): önce rapor (her çalışma kopyasının ve `claude/silly-goldstine-f7e11f` dalının `main`'e girmemiş commit'leri, `git log main..<ref>`; kirli dosyaları) yöneticiye, sonra silme (commit yok). İzlenmeyen `evals/reports/2026-10-16-harness.md`, `hazir-sesler/` dokunulmaz | `git worktree remove`, `git branch -d claude/silly-goldstine-f7e11f` | `git worktree list` yalnızca ana kopya | — |

**D1 kabul (adım 3):**
- `cross_service` boş.
- `test_customer_portal_does_not_import_operator_modules` ve `test_only_operator_processes_load_ops_settings` yeşil.
  İkincisinde `_OPS_FILES` boşalır.
- `gen:api` sonrası OpenAPI farkı yok.
- `apps/shared` dosyaları ≤ 300.

## Sıra ve paralellik (tek aşama)

```text
A1 ──┬─► 2 ─► 3 ─► 4 ─► 5 ─► 6 ─► 7            (platform hattı; 3–7 sıralı, 6–7 aynı dosyalara dokunur)
     ├─► 8 ─► 9 ─► 10 ─► 13 ─► [14] ─► 15 ─► 16  (agent hattı; 14 platform-engineer, 7'den sonra)
     ├─► 19, 20, 21
1 ─► 18
11 ─► 12            (connections hattı; A1'e bağlı değil)
17                  (bağımsız)
```

- **Paralel yürüyebilir** (farklı sahip, ortak dosya yok): platform hattı (3–7), agent hattı (8–10), connections
  (11–12), 1, 17, 20, 21.
- **Üretilen dosyalar:** yalnızca adım 1 OpenAPI üretir. Adım 3 ve 7 üretip farkın sıfır olduğunu gösterir, commit'e
  koymaz. Paralel commit sırasında üretilen dosya çakışmaz.
- **Bekleyen bağımlılıklar:**
  - Adım 14, 7'yi bekler (`apps/portal_api/views/*` D1'de `apps/shared/views`'e taşınan sağlık görünümünü içe
    aktarıyor).
  - 13, 8'i bekler (`contract/tables.py`).
- **Teslim kapısı:** 1–21 bitince tek kapı. Adım 22 (rapor → silme) kapıdan bağımsız.

## Anayasa / ADR etkisi

- A1: ADR-069 eki, ADR-094 eki, ADR-098 eki; ANAYASA §4, §4.2 tablosu, §13, §15 (giriş paragrafı taban yerleri,
  §15.9 kapanış); `.claude/skills/team-workflow`; docs/18.
- `docs/mimari-harita.md` ve etkileşimli harita: `apps/shared` girdiği için adım 3'le aynı aşamada güncellenir. Harita
  artifact'i yöneticinin; `docs/mimari-harita.md` alan belgesi olarak adım 3'ün commit'ine girer (platform-engineer).

## Doğrulama

- **Aşama sonu (yönetici, teslim kapısından önce):**
  - arka uç ve ön yüz kapı komutlarının tamamı (yukarıda), çıkış kodlarıyla;
  - `cd infra/voice-agent && uv run --frozen pytest -q` (dokunulmaz, kanıt);
  - `python3 .github/scripts/tl_approval.py origin/main HEAD`.
- **Taban hedefi:**

  | Taban | Önce | Sonra |
  |---|---|---|
  | `cross_service` | 25 | 0 |
  | `apps_layers` | 1 | 0 |
  | `timezone_literals` | 3 | 0 |
  | `pyright_standard` | 5 | 4 |
  | `s17-duplicate-blocks` | 4 | 0 |
  | `handwritten-api-types` | 1 | 0 |
  | `eslint-suppressions.json` (yeni kural) | — | 108 |

- **Sınır:** 400'e ≥ 395 satırla yaklaşan dosya kalmaz (K3 önerisi). Ölçüm: `git ls-files … | xargs wc -l`.
- **Görsel doğrulama:** adım 17 ve 19 (ekran görüntülü kayıt), adım 21 (operatör konsolu). E2E yok (TL istemedikçe).
- **Ölçüm (RAG / asistan):** yok. Motor bölmesi davranışı değiştirmiyor; kanıt `tests/modules/harness`.

## TL kararları / soruları

**Verilen kararlar (TL, 2026-11-25; her biri TL'nin sözüyle):**

| No | Konu | TL'nin sözü | Karar | Reddedilen |
|---|---|---|---|---|
| K1 | ops-api / portal-api ortak kodu | "Hepsi kabul (Önerilen)" | `apps/shared/` (D1, adım 2–5) | `hisar_core`'a taşımak (B6); ops'u portal paketinin giriş noktası yapmak; kopya |
| K2 | Günlük grafiklerde gün sınırı | "Kurum saat dilimi (Önerilen)" | Gün ve aralık sınırı kurumun diliminde (D3, adım 13–15); LiteLLM maliyet günleri UTC, docs/11 notu | UTC referans günü + izin listesi girdisi |
| K3 | Sınır dosyaları: istisna mı, bölme mi | "Hepsi kabul (Önerilen)" | Bölme, istisna yok; eşik ≥ 395 satır (8 dosya, D2); 390–394 arası beş dosya izlemede | eşik ≥ 390; `engine.py` için 400 satır istisnası |
| K4 | `as` kuralı | "Hepsi kabul (Önerilen)" | Tip bilgili `no-unsafe-type-assertion` + ESLint toplu bastırma tabanı (108, yalnızca küçülür) | yalnızca `!` kuralı; `consistent-type-assertions: never` |
| K5 | Lint kuralları testlere | "Hepsi kabul (Önerilen)" | Uygulanmaz: `*.test.*`, `src/test/**`, `e2e/**` dışarıda | testler dahil (taban `!` 37, `as` 90) |
| K6 | `pyright_standard` | "Hepsi kabul (Önerilen)" | Yalnızca `apps/sandbox_service/dependencies.py` strict'e; 5 → 4 (adım 16) | hiçbiri değişmez |
| K7 | `ROLES` | "Hepsi kabul (Önerilen)" | BK'ye girmez, not kalır (yetki planı) | değer listesini `enumMap(roleValues)`'a çekmek |
| K8 | `CollectionAccess` | "Hepsi kabul (Önerilen)" | Silinir (adım 18) | — |
| K9 | Guardrail 80 / 40 | "Hepsi kabul (Önerilen)" | Biçim kuralı, kısıt değil; ön yüzde sayı `RULE_KIND`'de tek yerde, iletiler `{{min}}–{{max}}` (adım 18) | `limits.toml` + panel |
| K10 | Erişimi TL'de olan ekranın tarayıcı doğrulaması | "Hepsi kabul (Önerilen)" | Yerel sınırlı test operatörü (`make kc-operator-test`, stdlib TOTP; adım 21), §13'e kural (A1) | Playwright operatör senaryosu; TL her seferinde bakar |
| K11 | DZ6 | "Hepsi kabul (Önerilen)" | Ayrı plan, BK'den sonra | BK'ye eklemek |
| K12 | Eski hata kodu eşanlamlıları | "Hayır, güncellenmedi" | Sunucu DZ4 sonrası güncellenmedi: `mcp_url_not_public`, `mcp_url_unresolvable` bu planda silinmez; yorum bu iki satırın üstüne taşınır (adım 18). Silme § "İleride"de | BK'de silmek |
| K14 | İzsiz eski `noqa` girdileri | "Hepsi kabul (Önerilen)" | BK'ye girmez; sahipleriyle ayrı küçük plan (§ "İleride") | BK'ye eklemek |
| K15 | Eski çalışma kopyaları ve izlenmeyen dosyalar | "Rapordan sonra sil (Önerilen)" | Önce rapor (girmemiş commit, kirli dosya), sonra üç çalışma kopyası ve dal silinir (adım 22); izlenmeyen iki yol dokunulmaz | hiçbirine dokunmamak |

Aşağıdaki sorular kararın gerekçe kaydı olarak kalır.

- **K1 — ops-api / portal-api ortak kodu nereye?** Öneri: `apps/shared/` (D1).
  - Gerekçe: süreç değil; BS'de zaten önerilmiş; müşteri portalı operatör kodunu yine yüklemez; sınır kuralla korunur.
  - Alternatif: `hisar_core`'a taşımak. Reddedilir: B6'ya aykırı, ayar ve şema iş kavramı taşır.
  - Alternatif: ops'u portal paketinin ikinci giriş noktası yapmak. Reddedilir: güvenlik ayrımını geri alır.
- **K2 — Günlük grafiklerde gün sınırı.** Öneri (a): kurumun diliminde (D3); maliyet günleri LiteLLM'de UTC kalır,
  docs/11'e not.
  - (b): UTC "referans gün" olarak kalır; `AT TIME ZONE 'UTC'` izin listesine gerekçeyle girer (ADR-094 eki).
    Davranış değişmez ama "saat dilimi kurumdan" kuralına istisna açar.
- **K3 — Sınır dosyaları: istisna mı, bölme mi?** (TL'nin sorusu.) Öneri: **bölme, istisna yok.** Sınırdaki
  dosyalar istisnasız bölünür (D2).
  - Eşik: ≥ 395 satır, envanterdeki 8 dosya. 390–394 arası beş dosya izlemede kalır.
  - Alternatif (i): eşik ≥ 390. Beş dosya daha bölünür: `voice/contract/core.py` (voice-engineer),
    `tool_middleware.py`, `harness.py` (agent-engineer), `mcp_service.py` (integrations-engineer), `durable.py`
    (platform-engineer). Bölme tasarımları sürüm 2'de yazılır, plan büyür.
  - Alternatif (ii): `engine.py` için 400 satır istisnası. Reddedilir: §1.1 madde 5, kural görünmez olur.
- **K4 — `as` için kural.** Öneri: tip bilgili `no-unsafe-type-assertion` + ESLint toplu bastırma (108 taban, yalnızca
  küçülür).
  - Gerekçe: TS2538'i susturan `as` yeni kodda yakalanır; lint +3 sn.
  - Alternatif: yalnızca `!` kuralı; `as` inceleme maddesi kalır (bugünkü ara önlem).
  - Alternatif: `consistent-type-assertions: never` (132 taban). Güvenli dönüşümü de yasaklar, gürültü.
- **K5 — Lint kuralları testlere de uygulansın mı?** Öneri: hayır; test dosyaları (`*.test.*`, `src/test/**`, `e2e/**`)
  dışarıda. Testte `!` boşsa test zaten kırılır (37 + 90 yer).
  - Alternatif: testler dahil, taban büyür (`!` 37, `as` 90).
- **K6 — `pyright_standard`.** Öneri: yalnızca `apps/sandbox_service/dependencies.py` strict'e (dört hatası
  kubernetes satırlarında, adaptöre taşınır; taban 5 → 4). Kalan dördü 2026-11-23 TL kararıyla standart kalır
  (kütüphaneler tip yayımlamıyor; saplama bağımlılığı §8 dışı).
  - Alternatif: hiçbiri değişmez.
- **K7 — `ROLES` (`features/users/roles.ts`) BK'ye girsin mi?** Öneri: **girmez, not kalır.** Yeni rol yetki tasarımı
  kararıdır (§7.18); `enumMap(roleValues)`'a çekme o planın ilk adımı.
  - Alternatif: yalnızca değer listesi `enumMap(roleValues)`'a; açıklama ve sıra satırda. Yetki planından bağımsız,
    davranış aynı.
- **K8 — `CollectionAccess`.** Öneri: silinir (ölü kod, §4.2.8; adım 18). Alternatif yok, bilgi için.
- **K9 — Guardrail 80 / 40 sınırlarının kaynağı.** Öneri: biçim kuralıdır, kısıt değil; `limits.toml`'a girmez.
  - Yapılacak: ön yüzde sayı tek yerde (`RULE_KIND`), iletiler `{{min}}–{{max}}` yer tutuculu.
  - Alternatif: `limits.toml` + panel (§7.10). Arka uç sözleşmesi, LiteLLM koruyucu kalıp uzunluğu ve ön yüz kısıt
    okuması değişir; kurumdan kuruma değişmesi için bir talep yok.
- **K10 — Erişimi yalnızca TL'de olan ekranın tarayıcı doğrulaması (§13 boşluğu).** Öneri: yerel sınırlı test
  operatörü.
  - Nasıl: `make kc-operator-test`, yalnızca yerel yığın; tohum yerel üretilir, sunucuda komut reddeder. TOTP kodu
    stdlib aracıyla üretilir (adım 21). §13'e kural olarak yazılır (A1).
  - Alternatif: Playwright operatör senaryosu. e2e yalnızca TL isteyince koştuğu için her ekranda kullanılamaz.
  - Alternatif: TL her seferinde kendisi bakar (bugün).
- **K11 — DZ6 (dış `/v1` ve model çıktısına değen Türkçe değerler) BK'ye mi?** Öneri: **ayrı plan, BK'den sonra.**
  Dış sözleşme, docs/03 › Hata kodu değişiklikleri duyurusu ve `public-api-engineer` onayı ister.
  - Alternatif: BK'ye eklenir; tasarım kapısı dış sözleşme incelemesiyle uzar.
- **K12 — Eski hata kodu eşanlamlıları (`mcp_url_not_public`, `mcp_url_unresolvable`).** DZ4 "bir sürüm" dedi.
  - Öneri: sunucuya DZ4'lü sürüm gittiyse silinir; gitmediyse BK'de silinmez. Yorum her durumda yalnızca bu iki satırın
    üstüne taşınır.
  - Soru: sunucu DZ4 sonrası güncellendi mi?
- **K13** — (kullanılmadı; dış şema değişikliği yok.)
- **K14 — İzsiz eski `noqa` girdileri (E402 76, F403 4, E731 3, E501 2, ASYNC240 1, voice-agent BLE001 1).** Öneri: BK'ye
  girmez. `evals/` (ai-quality) ve `infra/` sahipleriyle ayrı küçük plan; önce §15'e taban olarak mı izin olarak mı
  gireceği karar.
  - Alternatif: BK'ye eklenir, sahipler: ai-quality, devops, voice-engineer.
- **K15 — Eski çalışma kopyaları ve izlenmeyen dosyalar.** Öneri: üç çalışma kopyası ve
  `claude/silly-goldstine-f7e11f` dalı silinir (adım 22). Dalın `main`'e girmemiş commit'i varsa önce rapor edilir.
  `evals/reports/2026-10-16-harness.md` ve `hazir-sesler/` silinmez, TL söyler.
  - Alternatif: hiçbirine dokunulmaz.

## İleride (ayrı iş; BK kapsamı genişlemez)

- **Eski hata kodu eşanlamlılarının silinmesi (K12, TL 2026-11-25: "Hayır, güncellenmedi"):** `frontend/src/lib/errors.ts`
  `mcp_url_not_public`, `mcp_url_unresolvable` ve `errors.test.ts` `OTHER_CODES`'taki iki satır, sunucu DZ4'lü
  sürümle güncellendikten sonra frontend-engineer'ın küçük planıyla silinir (DZ4 adım 3: "bir sürüm eşanlamlı").
- **İzsiz eski `noqa` girdileri (K14):** E402 76, F403 4, E731 3, E501 2, ASYNC240 1, voice-agent BLE001 1; sahipleri
  ai-quality (`evals/`), devops (`infra/`), voice-engineer (`infra/voice-agent`, `modules/voice`); önce §15'e taban mı
  izin mi kararı.
- **390–394 satır arası beş dosya (K3):** `voice/contract/core.py`, `harness/services/tool_middleware.py`,
  `connections/services/mcp_service.py`, `hisar_core/durable.py`, `harness/services/harness.py`; dokunan plan böler.
- **DZ6 (K11)** ve **`ROLES` (K7):** ayrı planlar.

## İzleme

| İstek / girdi | Madde |
|---|---|
| "refactor tarafında kalan eksikleri bitir" (RM ölçümü hariç) | Bugün § 1–6; adımlar 1–22; ölçüm yok |
| "tek plan + tek tasarım kapısı + adım başı commit; her adımın sahibi belli" | Tek aşama; tablo sahip sütunu; Sıra |
| Taban borcu (cross_service, pyright_standard, timezone, apps_layers, s17, handwritten) | D1, D3, D4; adım 2–5, 13–16, 18, 20; K1, K2, K6 |
| "engine için 400 satır istisnası mı, mimari bölme mi" | K3; D2 (`engine.py`); adım 9 |
| 400 satır sınırındaki dosyalar | D2; adım 6–12, 18; K3 |
| K10 `!` / `as`, `sso.ts` lookup, ADR-094 eki | D4, D5-2; adım 19, A1; K4, K5 |
| EN2 › İleride (`CollectionAccess`, `ROLES`, guardrail, docs/10:901) | adım 18; K7, K8, K9 |
| Ekran kusurları | adım 17 |
| Anayasa boşluğu (operatör konsolu) | D5-4, adım 21; K10 |
| DZ6 | K11 (ayrı plan; § İleride) |
| Eski çalışma kopyaları | adım 22; K15 |
| "Testler davranış ölçsün, sabit tam dizi yok" | Tasarım › İlke; adım 13–14 (`zoneinfo`), 8 / 12 (tek seferlik ad kümesi ölçümü), 18 (sınır satırdan) |
| TL kararları 2026-11-25 (K1–K15) | § "TL kararları" › Verilen kararlar; adım 18 (K12), 22 (K15); § "İleride" (K12, K14) |
