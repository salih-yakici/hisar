# BK — Borç kapanışı: refactor tarafında kalan taban, sınır dosyası, lint ve ekran borçları tek planda kapanır

**Durum: sürüm 6 (2026-11-25). Sürüm 5 @ 5d64ba53 UYGUN (`docs/denetim/2026-11-25-bk-v5-tasarim.md`); A1 anayasa incelemesi UYGUN (`docs/denetim/2026-11-25-bk-a1-anayasa-incelemesi.md`). Adım 3'te platform-engineer durdu: tüketici ölçümü planla birebir uyuştu, ama plan taşınan tanımların portal içi bağımlılıklarını (kapanış) saymamıştı. TL kararı K18 (2026-11-25): "Önerilerle sürüm 6 (Önerilen)". Kapanış § D1 › "Taşınan tanımların kapanışı" ve § "Sürüm 5 → 6"; TL kararı K19 (2026-11-25): "Evet, genel kural (Önerilen)" — kodu taşıyan / bölen her commit `.claude` örnek yolunu aynı commit'te günceller (A1 eki § 0); `.claude` çapa değişiklikleri A1 ekinde (`docs/planlar/BK-anayasa-A1-ek1.md`), anayasa incelemesi aynı turda. Plan değiştiği için sürüm 5'in kararı düşer (§10); denetmen tasarım kapısı (6. tur) bekliyor. Commit zamanlaması yöneticide (öteki hatlar sürüm 5 kaydıyla commit atıyor). Önceki sürümler: § "Sürüm 4 → 5" … § "Sürüm 1 → 2".** TL kararları (2026-11-25): K1, K3–K11, K14 "Hepsi kabul (Önerilen)"; K2 "Kurum saat dilimi (Önerilen)"; K12 "Hayır, güncellenmedi"; K15 "Rapordan sonra sil (Önerilen)"; K16 "test-engineer (Önerilen)"; K17 "Hepsi onay, tek tur (Önerilen)"; K18 "Önerilerle sürüm 6 (Önerilen)"; K19 "Evet, genel kural (Önerilen)" (§ "TL kararları"). TL onayı (sürüm 6): — (plan commit'inde yazılır)

- **Kaynak / TL isteği (aynen, 2026-11-25):** "refactor tarafında kalan eksikleri bitir" (RM ölçümü hariç). Yönetici
  notu: TL süreden şikâyetçi. Tek plan, tek tasarım kapısı ve adım başı commit isteniyor. TL'nin ek sorusu (aynen):
  "engine için 400 satır istisnası mı, mimari bölme mi" (K3).
- **Boyut:** L. 1 anayasa adımı, 28 kod adımı (adım başı commit) ve 1 commit'siz temizlik adımı. Kod adımları 8 sahip ajana dağılır (voice, test, platform, rag, agent, integrations, frontend, devops). Göç yok, yeni bağımlılık yok.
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

- **`@typescript-eslint/no-non-null-assertion`:** ürün kodunda 17 bildirim, 15 satır, 10 dosya. EN2 "8 yer"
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
| Operatör ekranı tarayıcı doğrulaması | (a) yerel sınırlı test operatörü + TOTP kodu; (b) Playwright e2e senaryosu; (c) TL kendisi bakar (bugün) | (a) seçildi (K10). TOTP kodu RFC 6238 ve stdlib `hmac` ile üretilir (`infra/totp_code.py`, testi `backend/tests/test_totp_code.py`, CI'da koşar; sürüm 2). Hesap Keycloak'un kendi `partialImport`'uyla `otp` kimlik bilgisiyle kurulur. `pyotp` yığında yok; tek kullanımlık geliştirme aracı için bağımlılık eklenmez (§6, `file-saver` emsali). (b) e2e yalnızca TL isteyince koşar, her ekranda kullanılamaz |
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

  **Tek istisna (sürüm 6, K18): `OutModel` kalıcı yeniden dışa aktarım.**
  - Tanım `apps/shared/api/schemas.py`'ye taşınır. `_Changed` da taşınır; yalnızca `OutModel.of` kullanıyor, tüketicisi
    yok.
  - `apps/portal_api/api/schemas.py` `OutModel`'i kalıcı olarak, açıkça yeniden dışa aktarır (`OutModel as OutModel`).
    Yorum: `# portal API şemalarının ortak tabanı; tanım apps/shared (ADR-069 ek 1)`. "Silinir" işareti taşımaz.
  - 23 tüketici değişmez (6 sahip: platform, integrations, agent, rag, voice; ölçüldü).

  Gerekçe ve **yama değildir, çünkü:**
  - `apps/portal_api/api/schemas.py` portal yönlendiricilerinin belgelenmiş ortak şema modülüdür (`Page`, `page`
    orada kalır; `backend-gates` › Ortak yardımcılar). `OutModel` bu tabanın parçasıdır. Tanımın `apps/shared`'e
    inmesinin tek nedeni ops-api'nin de aynı tabanı kullanmasıdır.
  - Portal modülü kendi yönlendiricilerine bu tabanı vermeyi sürdürür. Bu bir geçiş kalıntısı değil, modülün kalıcı
    yüzüdür.
  - Hiçbir kuralı görünmez kılmaz: portaldan `apps.shared`'e içe aktarma süreçler arası sayılmaz (`arch_rules.py`
    `processes()`). Taban ya da izin listesi değişmez. `tests/arch_rules.py` ve `test_architecture.py` aynı şeyi ölçmeye
    devam eder.
  - Alternatif: 23 dosyayı 6 sahibe dağıtıp yeni yola almak. Davranış ve kural kazancı yok, 6 adım daha. Reddedilir.
  - Öteki taşımalardaki geçici dışa aktarımlar (`# BK adım 5'te silinir`) bu istisnaya girmez.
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
- kökte yalnızca `__init__`, `config`, `http`;
- süreç `config.py`'si `apps.shared.config`'i içe aktarabilir (`test_config_imports_only_settings`; sürüm 5, B1);
- `apps/shared/` SQL taşımaz (`text(` / `SELECT ` yok; tablo sahipliği yalnızca süreç dizinlerinde denetlendiği için;
  sürüm 5, B2).

Taşıma haritası (25 satırın her biri):

| Bugün (`apps.portal_api…`) | Hedef | Kullanan ops dosyaları (satır) |
|---|---|---|
| `config.PortalSettings`, `get_portal_settings` | `apps/shared/config.py` (`PortalSettings` adı aynı). `get_portal_settings` portal'da kalır; ops `cli.py:121,199` `get_portal_settings()` yerine `get_ops_settings()` kullanır (`OpsSettings`, `PortalSettings`'in alt sınıfı; ops kapsayıcısı aynı ortamı okur, portal alanlarının değeri aynı) | ops: `main`, `dependencies`, `cli`, `api/ops` (5) |
| `config.OpsSettings`, `get_ops_settings` | Son yer `apps/ops_api/config.py` (adım 5). Geçiş (sürüm 3–4): adım 3'te tanım `PortalSettings`'in yanına, `apps/shared/config.py`'ye geçer; `apps/ops_api/config.py` ve (4e'ye kadar test-engineer tüketicileri için) `apps/portal_api/config.py` onu açıkça yeniden dışa aktarır; tüketiciler adım 3 / 4e'de `apps.ops_api.config`'ten alır. Portal paketinde `get_ops_settings` adım 5'ten itibaren geçmez; `_OPS_FILES` boşalır (5b) | ↑ |
| `api.platform.security.{cookie_name, client_ip, require_csrf, _SAFE_METHODS}` | `apps/shared/http.py` (sürüm 6 kapanışı: `_SAFE_METHODS` da; `_CSRF_EXEMPT` ve `_CSRF_EXEMPT_PREFIXES` portalda kalır, `csrf_guard`'a parametre). CSRF muaf yolları parametre olur: `csrf_guard(exempt, prefixes)`. Portal kendi listesini verir, ops boş liste. Ölçüldü: ops'ta muaf listesindeki yollardan hiçbiri yok, davranış aynı | `api/ops` (1), `main` (1) |
| `api.health.router` | `apps/shared/api/health.py` | `main` (1) |
| `api.schemas.{MetricsOut, NamedUsageOut, SsoConfigOut, UsageDayOut, AssistantHealthReportOut, LogoutOut}`; kapanış (sürüm 6): `AssistantHealthOut`, `ConnectionHealthOut`, `GuardBlocksOut`, `HealthDayOut`, `RecentErrorOut`, `ReliabilityOut`, `OutModel`, `_Changed` | `apps/shared/api/schemas.py`. Portal `api/schemas.py` geri kalanı (`Page`, `page` …) tutar, `OutModel`'i kalıcı yeniden dışa aktarır (İlke › tek istisna). OpenAPI bileşen adları değişmez | `api/ops`, `api/schemas` (2) |
| `api.views.usage.{health_report_out, metrics_out}` ve yardımcısı `_health_day` (sürüm 6) | `apps/shared/api/usage.py` | `api/ops` (1) |
| `api.platform.sso.config_out` | `apps/shared/api/sso.py` | `api/ops` (1) |
| `api.studio.schemas.TemplateOut` ve kapanışı `DefinitionIO`, `VoiceChannelIO`, `DelegateIO`, `EvaluationOut` (sürüm 6), `api.studio.assistants.template_out`, `api.studio.template_export.render` | `apps/shared/api/templates.py`. Portal `api/studio/schemas.py`'nin kalan şemaları bunları oradan içe aktarır; OpenAPI bileşen adları değişmez | `api/schemas`, `api/templates`, `cli` (3) |
| `views.assistant_health`, `views.assistant_health_service`; `views.ports.{ViewUnit, ViewScope}` (sürüm 6) | `apps/shared/views/` (`ports.py`: `ViewUnit`, `ViewScope`; `EmbedSessionStore`, `ServiceProbe` portal `views/ports.py`'de kalır) | `dependencies`, `views/health` (4) |
| `views.eval_setup_service` | `apps/ops_api/views/eval_setup_service.py` (yalnızca ops CLI kullanıyor) | `cli` (1) |
| `adapters.studio_collection_usage` | `apps/shared/adapters/` | `cli` (1) |
| `wiring.transaction` (bütün modül, sürüm 6 kapanışı: `PgTenantScope`, `PgTenantUnitOfWork`, `AuditFor`, `EvalStoreFor`, `_NoJobs`, `_NoVoices`) ve `dependencies.AppState`; `wiring.events` (bütün modül: `EVENT_SUBSCRIPTIONS`, `EVENTS_QUEUE`); `wiring.jobs.{build_model_reconciler, build_guardrail_reconciler}`; `dependencies.{assistant_roles, get_model_catalog, tenant_scope, usage_model_label}` | `apps/shared/wiring/{transaction,events,jobs,catalog}.py`. `AppState` `transaction.py`'ye. Shared `get_model_catalog` `hisar_core.config.get_settings()`'ten okur (`models_file`, `model_backend` `CoreSettings`'te). İki uzlaştırıcıda `s` zorunlu olur; portal `wiring/jobs.py` `get_portal_settings()`'i, ops `get_ops_settings()`'i geçirir | `cli`, `dependencies` (6) |

#### Taşınan tanımların kapanışı (sürüm 6, K18)

`apps/shared` süreç paketini içe aktaramaz. Bu yüzden taşınan her tanımın kullandığı portal adı da ya taşınır ya
parametreye döner. Ölçüm: taşınan her tanımın gövdesinde `ast.walk` ile `ast.Name` ve fonksiyon içi `ImportFrom`
düğümleri tarandı. Her ad için iki şeye bakıldı: portal içe aktarması mı, aynı dosyada tanımlı ama taşınmayan ad mı.
Bulunanlar kapanışa eklendi ve ölçüm yinelendi. Betik oturum geçici dizininde (`scratchpad/bk6/closure2.py`), HEAD
`5b585fbb`.

| Taşınan tanım | Kullandığı portal adı (ölçüldü) | Karar |
|---|---|---|
| `require_csrf` | `_SAFE_METHODS`, `_CSRF_EXEMPT`, `_CSRF_EXEMPT_PREFIXES` (aynı dosya) | `_SAFE_METHODS` shared `http.py`'ye; muaf listeleri portalda kalır, `csrf_guard(exempt, prefixes)` parametresi (D1 tablosu, sürüm 1 tasarımı) |
| `AssistantHealthReportOut` | `AssistantHealthOut`, `ConnectionHealthOut`, `GuardBlocksOut`, `HealthDayOut`, `RecentErrorOut`, `ReliabilityOut` (aynı dosya) | Altısı da shared `api/schemas.py`'ye. Tek dış tüketici `api/views/usage.py` (`HealthDayOut`), platform, adım 3 |
| `health_report_out` | `_health_day` (aynı dosya) → `HealthDayOut` | `_health_day` da taşınır |
| `TemplateOut` | `DefinitionIO`, `VoiceChannelIO`, `DelegateIO`, `EvaluationOut` (aynı dosya) | Dördü shared `api/templates.py`'ye; tek dış tüketici `api/studio/assistants.py` (`DefinitionIO`), adım 3 |
| `PgTenantScope` | `PgTenantUnitOfWork`, `AuditFor`, `EvalStoreFor`, `_NoJobs`, `_NoVoices` (aynı dosya); `EVENT_SUBSCRIPTIONS` (`wiring/events.py`) | `wiring/transaction.py` bütünüyle, `wiring/events.py` bütünüyle shared'e. `PgTenantUnitOfWork`'ün tek dış tüketicisi `adapters/evaluation.py`, adım 3 |
| `tenant_scope` | `AppState` (`dependencies.py`) | `AppState` shared `wiring/transaction.py`'ye. Tüketicileri: platform 3 dosya (adım 3), voice / integrations / agent birer dosya (4a / 4b / 4c; bu dosyalar zaten o adımlarda). Portal `dependencies.py` `AppState`'i kendi kullanımı için içe aktarır; işaretli dışa aktarım gerekmez, çünkü bütün dış tüketiciler geçer |
| `assistant_health_service` (bütün modül) | `ViewScope` (`views/ports.py`) | `ViewUnit`, `ViewScope` shared `views/ports.py`'ye; `EmbedSessionStore`, `ServiceProbe` portalda kalır. Portal tüketicileri adım 3 (`embed_service.py` için public-api-engineer danışılır) |
| `OutModel` (şemaların tabanı) | `_Changed` (aynı dosya) | İkisi shared'e; portal `OutModel`'i kalıcı yeniden dışa aktarır (İlke › tek istisna) |
| `get_model_catalog` | `get_portal_settings` | Shared sürüm `hisar_core.config.get_settings()`'ten okur |
| `build_model_reconciler`, `build_guardrail_reconciler` | `get_portal_settings` (varsayılan) | `s` zorunlu; çağıranlar geçirir (portal `wiring/jobs.py:50,53`; ops `cli.py:297` ve `dependencies.py:195` zaten geçiriyor) |

**Yineleme sonucu:**
- Kapanış eklenince kalan portal adları yalnızca üç tane:
  - `require_csrf` → muaf listeleri;
  - `get_model_catalog` → `get_portal_settings`;
  - iki uzlaştırıcı → `get_portal_settings`.
- Üçü de tabloda tasarımla çözülüyor: parametre, `get_settings()`, zorunlu `s`.
- Bütünüyle taşınan modüllerde (`views/assistant_health*`, `views/eval_setup_service`, `adapters/studio_collection_usage`,
  `api/health`, `wiring/transaction`, `wiring/events`) taşınmayan portal adı yok.
- `apps/ops_api/views/eval_setup_service.py` için de 0 (ops portalı içe aktarmaz).

**Adım 3 kabulüne eklenir:** aynı kapanış ölçümü HEAD'de yeniden koşulur. Taşınan her tanım için içe aktardığı
taşınmayan portal adı 0 olmalı; parametreye dönen üç ad bu sayımda yer almaz.

#### Tüketici haritası (sürüm 2, bulgu 1; ölçüldü `git grep`, sembol düzeyinde, `backend`, `evals`, `infra`)

Taşınan sembolü ops dışında içe aktaran her dosya, sahibine göre. `apps/ops_api/**` dosyalarının hepsi platform-engineer'ın,
adım 3'te geçer.

| Sahip | Dosya → taşınan sembol | Adım |
|---|---|---|
| platform-engineer | `apps/portal_api/{main.py, dependencies.py}` (`PortalSettings`, `require_csrf`, `health`, `PgTenantScope`); `adapters/{evaluation,portal_search_keys,studio_collection_usage}.py`, `api/views/overview.py`, `wiring/{conversations,evaluation,jobs,platform,studio,views}.py` (`PgTenantScope`, `tenant_scope`, `get_model_catalog`, `assistant_roles`, `usage_model_label`); `api/{conversations/playground,inference/models,platform/auth}.py` (`get_model_catalog`, `client_ip`, `LogoutOut`); `api/platform/{signup,schemas,sso}.py`, `api/views/{schemas,usage}.py`, `api/studio/assistants.py` (şemalar, `client_ip`); `views/{assistant_health_service,assistant_insights,assistant_insights_service,run_trace_service,usage_patterns,usage_service,value_service}.py` (sağlık görünümü); testler `tests/portal_api/api/{test_auth_api,test_eval_setup,test_evaluations_api,test_ops_api,test_playground_models_api,test_usage_api}.py`, `tests/contracts/{inference/live.py,platform/test_api_keys.py}`, `tests/core/test_vault.py` | 3 |
| voice-engineer | `apps/portal_api/api/voice/{agent,batches,calls,detect,library}.py`, `apps/portal_api/wiring/voice.py` (`PgTenantScope`; `wiring/voice.py` ayrıca `AppState`, sürüm 6) | 4a |
| integrations-engineer | `apps/portal_api/wiring/connections.py` (`PgTenantScope`, `tenant_scope`, `AppState`) | 4b |
| agent-engineer | `apps/portal_api/wiring/{harness,tasks}.py` (`PgTenantScope`, `tenant_scope`, `get_model_catalog`; `tasks.py` ayrıca `AppState`) | 4c |
| rag-engineer | `apps/portal_api/wiring/knowledge.py` (`PgTenantScope`, `StudioCollectionUsage`); `tests/contracts/knowledge/{test_collections,test_library}.py`; `backend/scripts/load_documents.py` (betiğin modülü knowledge; `StudioCollectionUsage`, `tenant_scope`) | 4d |
| test-engineer | `tests/db/{test_assistant_repository,test_collection_levels_db,test_connection_provision,test_cross_tenant_fk,test_document_repositories,test_idempotency,test_ingest_jobs,test_integrity,test_portal_repositories,test_provisioning_repositories,test_search_index,test_tenant_members,test_workflows}.py` (13, `PgTenantScope`); `tests/contracts/conftest.py` (`PgTenantScope`; sahibi K16); `tests/live/{conftest,keycloak_helpers,test_billing_live,test_mcp_server_idempotent_live,test_signup_flow_live}.py` (`get_ops_settings`); `tests/{test_architecture,test_openbao_config}.py` (`PortalSettings`); `tests/{test_openapi_contract,test_proxy_allowlist}.py` (`get_ops_settings`) | 4e |
| devops | `infra/drill/drill_run.py` (`get_model_catalog`) | 4f |
| test-engineer (sürüm 6) | `tests/contracts/{world,deletion_support}.py` (`EVENT_SUBSCRIPTIONS`, `EVENTS_QUEUE`; sahibi K16), `tests/db/test_workflows.py` (`EVENT_SUBSCRIPTIONS`, fonksiyon içinde 3 yer: `:227`, `:263`, `:321`), `tests/test_eval_patterns.py:101` (`EVENT_SUBSCRIPTIONS`, fonksiyon içinde) | 4e |
| platform-engineer (sürüm 6) | `apps/portal_api/{dependencies,main}.py` (`EVENT_SUBSCRIPTIONS`, `EVENTS_QUEUE`), `wiring/{evaluation,jobs,platform}.py` (`AppState`), `adapters/evaluation.py` (`PgTenantUnitOfWork`), `views/{assistant_insights_service,embed_service,integrity_service,run_trace_service,usage_patterns,usage_service,value_service}.py` (`ViewScope`, `ViewUnit`; `embed_service.py` için public-api-engineer danışılır), `api/views/usage.py` (`HealthDayOut`), `api/studio/assistants.py` (`DefinitionIO`) | 3 |

Ölçümün yöntemi: `from apps.portal_api.<modül> import …` satırları sembol düzeyinde süzüldü (yalnızca taşınan adlar).
`from apps.portal_api import dependencies as deps` biçimindeki test başvuruları taşınan sembole dokunmuyor
(`deps.get_identity_provider` vb. adım 7'nin konusu, aşağıda). `tests/test_workflow_wiring.py:22` dize olarak
`apps.portal_api.wiring.jobs` modülünü gösteriyor; modül yerinde kalır, yalnızca iki uzlaştırıcı kurucusu taşınır.
Adım 3 ilk iş olarak bu ölçümü HEAD'de yeniden koşar (`ast.walk`: fonksiyon içi içe aktarmalar ve dize olarak verilen modül yolları dahil). Fark varsa durur ve yöneticiye bildirir; plan dışı tüketici
sessizce eklenmez.

#### Ekle → tüketiciler geçer → kaldır (B8, sahip başına)

1. **Adım 3 (ekle, platform-engineer):** tanımlar `apps/shared/`'e taşınır. Başka sahipli tüketicisi olan
   sembollerin eski yerinde **açık yeniden dışa aktarım** bulunur (`X as X`, satır üstünde
   `# BK adım 5'te silinir` yorumu): `wiring/transaction.py` (`PgTenantScope`), `dependencies.py` (`tenant_scope`,
   `get_model_catalog`), `config.py` (`PortalSettings`, `OpsSettings`, `get_ops_settings`; kaynak `apps.shared.config`),
   `adapters/studio_collection_usage.py` (`StudioCollectionUsage`), `wiring/events.py` (`EVENT_SUBSCRIPTIONS`,
   `EVENTS_QUEUE`; sürüm 6). Platform-engineer'ın kendi tüketicileri ve
   `apps/ops_api/**` aynı adımda yeni yola geçer.

   **`OpsSettings` / `get_ops_settings` (sürüm 2 şartı):** yeniden dışa aktarım hiçbir adımda portaldan ops'a
   olmaz. Adım 3'te:
   - tanım `apps/portal_api/config.py`'den `apps/shared/config.py`'ye geçer (`OpsSettings(PortalSettings)` aynı
     modülde, bugünkü gibi);
   - `apps/ops_api/config.py` açıkça yeniden dışa aktarır (`from apps.shared.config import OpsSettings as
     OpsSettings, get_ops_settings as get_ops_settings`, `# BK adım 5'te silinir`);
   - `apps/portal_api/config.py` de aynı iki adı `apps.shared.config`'ten açıkça yeniden dışa aktarır (`X as X`,
     `# BK adım 5'te silinir`; sürüm 4 şartı). Gerekçe: test-engineer'ın üç tüketicisi adım 4e'ye kadar portal
     config'ten alıyor (`tests/test_openapi_contract.py:18` ve `tests/test_proxy_allowlist.py:94` fonksiyon içinde,
     `tests/live/keycloak_helpers.py:16` modül düzeyinde; `tests/live/conftest.py:58,84,145` fonksiyon içinde).
     Portaldan `apps.shared`'e içe aktarma süreçler arası sayılmaz, yeni taban anahtarı doğmaz. `_OPS_FILES` girdisi
     bu dosyayı zaten kapsıyor. Portalın yüklediği modüllerde `OpsSettings` bulunması bugünkü durumla aynı;
   - ops dosyaları ve platform testleri `apps.ops_api.config`'ten alır;
   - portal paketinde iki ad yalnızca bu işaretli yeniden dışa aktarım satırlarında kalır; adım 5'te 0 olur.

   Bu adımın taban ölçütü: `cross_service.json`'a anahtar eklenmez, yalnızca satır silinir. Ops dosyalarının
   `→ apps.portal_api.config` satırları (`api/ops.py`, `cli.py`, `dependencies.py`, `main.py`) var olan satırlardır
   ve bu adımda kalkar; `apps/ops_api/config.py` portalı değil `apps.shared`'i içe aktarır, süreçler arası sayılmaz
   (`arch_rules.py:176` yalnızca `apps/*/main.py` süreçlerini sayar). Sonuç: adım 3 sonunda `cross_service` 0.

   **`current_session` (öneri, apps_layers):** adım 3'te `apps/portal_api/wiring/platform.py`'ye taşınır;
   `security.py` onu oradan içe aktarır. Tabandaki tek `apps_layers` satırı (`security.py → modules.platform.ports`)
   tam eşitlik gereği bu commit'te silinir. Adı kullanan iki dosya doğrudan `wiring/platform.py`'den alır:
   - `api/voice/agent.py` (voice-engineer) adım 4a'da;
   - `api/platform/signup.py` (platform-engineer) adım 5'te.
2. **Adım 4a–4f (tüketiciler geçer):** her sahip yalnızca kendi dosyalarını yeni yola alır. Adımlar birbirinden
   bağımsızdır, paralel yürür. 4e'de test-engineer `get_ops_settings` / `OpsSettings` tüketicilerini
   (`tests/live/` 5 dosya, `tests/test_openapi_contract.py`, `tests/test_proxy_allowlist.py`) `apps.ops_api.config`'e
   geçirir.
3. **Adım 5 (kaldır, platform-engineer):** yeniden dışa aktarımlar silinir. `OpsSettings` / `get_ops_settings`
   tanımı `apps/shared/config.py`'den `apps/ops_api/config.py`'ye taşınır (yeniden dışa aktarım satırı tanıma döner).
   `backend/hisar_core/config.py:9–10` belge dizesi (öneri) güncellenir:
   - `PortalSettings` → `apps/shared/config.py`;
   - `OpsSettings` → `apps/ops_api/config.py`.

   `api/platform/signup.py` `current_session`'ı `wiring/platform.py`'den alır. Kabul:
   `git grep -nE "from apps\.portal_api\.(wiring\.transaction import .*PgTenantScope|adapters\.studio_collection_usage|config import .*(PortalSettings|OpsSettings|get_ops_settings)|dependencies import .*(tenant_scope|get_model_catalog|assistant_roles|usage_model_label))" -- backend infra evals`
   0 satır ve `git grep -n "apps.portal_api" -- backend/apps/ops_api` 0 satır. Çok satırlı içe aktarmada ad ayrı satırda
   olabileceği için aynı ölçüm adım 3'teki Python süzgeciyle de koşulur, 0. `git grep -n "BK adım 5'te silinir"` 0.
   `git grep -nE "OpsSettings|get_ops_settings" -- backend/apps/shared backend/apps/portal_api` 0 satır.
   `cross_service` 0, `apps_layers` 0.
   Sürüm 6 ekleri:
   - `apps/portal_api/wiring/{transaction,events}.py` silinir; `git grep -nE "apps\.portal_api\.wiring\.(transaction|events)|apps\.portal_api\.wiring import (transaction|events)" -- backend infra evals` 0 satır.
   - Silinen iki dosya `.claude/skills/team-workflow/SKILL.md`'nin "Ortak" satırından çıkar (A1 eki, `docs/planlar/BK-anayasa-A1-ek1.md` § 2 b); `test_agent_docs` yeşil.
4. **Adım 5b (test-engineer):** `tests/test_architecture.py:133` `_OPS_FILES` boşaltılır (bulgu 5). Adım 5'ten sonra
   portal paketinde `get_ops_settings` geçmez; girdi ölüdür. Kabul: `_OPS_FILES` boş küme;
   `test_only_operator_processes_load_ops_settings` yeşil.

Testler: değişikliği yapan sahip yazar (team-workflow). `tests/db`, `tests/live` ve kök `test_*.py` içe aktarma satırları
test-engineer'ın adımı 4e'dir.

**`apps_layers` (1 → 0, adım 3; sürüm 3):** `current_session` (`SessionStore` imzalı tek fonksiyon)
`apps/portal_api/wiring/platform.py`'ye taşınır. Bağlama "hepsi" iznindedir. `security.py` onu oradan içe aktarır;
`api/` → `wiring/` içe aktarması zaten var (`security.py:8`). Yönlendiriciler `current_principal`'ı yine
`security.py`'den alır. `current_session`'ı doğrudan kullanan iki dosya: `api/voice/agent.py` (4a) ve
`api/platform/signup.py` (5).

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

### D3 — Saat dilimi: analitik raporların günü kurumdan (taban 3 → 0, K2 "Kurum saat dilimi")

**Bugün (ölçüldü, bulgu 2).** Aynı raporun sorguları farklı gün tanımı kullanıyor:
- `RunStats.daily`, `channels_daily` (harness sözleşmesi) ve `FeedbackRepository.ratings_daily` (conversations portu)
  günü `AT TIME ZONE 'UTC'` ile grupluyor (taban).
- Aynı raporun öteki sorguları aralığı `_p` ile UTC gece yarısından kuruyor (`pg_run_stats.py:29–33`):
  `per_assistant`, `errors_by_category`, `guard_blocks`, `reliability`, `connections`, `recent_errors`, `list_runs`,
  `end_users`, `users`, `value`, `activity`.
- Görünümler sohbet / memnuniyet aralığını `datetime.combine(…, UTC)` ile kuruyor:
  - `assistant_health_service.py:49–51` `counts_by_slug`;
  - `assistant_insights_service.py:43` `satisfaction`, `satisfaction_by_slug`, `ratings_daily`;
  - `value_service.py:65` `write_counts`, `counts_by_slug`.
- `activity` gruplamayı kurum diliminde, aralığı UTC'de yapıyor.
- `today` her uçta süreç saatinden: `date.today()`.
  - `apps/portal_api/api/views/usage.py:72,90,99,107,114,130,170,182,214`;
  - `api/studio/assistants.py:298`;
  - `apps/ops_api/api/ops.py` (kurumlar arası sağlık).

**Hedef (K2).** Analitik görünüm servislerinin bütün sorguları için gün kurumun diliminde. Gün sınırı, aralık sınırı ve
`today` aynı kaynaktan gelir. Böylece aynı rapordaki toplamlar günlük dökümle tutar.

| Kapsam | Değişiklik |
|---|---|
| `RunStats` (harness sözleşmesi), tarih aralıklı 12 yöntem: `per_assistant`, `daily`, `channels_daily`, `errors_by_category`, `guard_blocks`, `reliability`, `connections`, `recent_errors`, `list_runs`, `end_users`, `users`, `value` | Anahtar sözcüklü `timezone` parametresi (B8: önce `str \| None = None`, sonra zorunlu). `activity`'nin `timezone`'u zaten var, aralığı da ona göre kurulur. Adaptörde tek yer `_p(start, end, slug, timezone)`: `datetime.combine(start, time.min, ZoneInfo(timezone))` ve ertesi günün başı; gruplama `AT TIME ZONE :tz`. `tokens_since` zaten dilimli bir an alıyor, değişmez |
| `FeedbackRepository.ratings_daily` (conversations portu) | `timezone` zorunlu (port, adaptör ve tek çağıranı platform-engineer'ın; tek adımda). Gruplama `AT TIME ZONE :tz` |
| `counts_by_slug`, `satisfaction`, `satisfaction_by_slug`, `ActionWriteCounts.write_counts` | İmza değişmez (an alıyorlar); görünüm sınırları kurum gününden kurar |
| `today` | Görünüm servisi kurumun gününü kendisi hesaplar: `uow.tenants.timezone()` + bağlamadan verilen saat (`now: Callable[[], datetime]`, wiring'de `datetime.now(UTC)`). Yönlendiriciler `date.today()` geçirmez (`api/views/usage.py`, `api/studio/assistants.py:298`, ops `api/ops.py`); servis imzalarından `today` kalkar (bileşim içi görünüm servisleri, modül sözleşmesi değil) |
| Ortak yardımcı | `apps/shared/views/days.py`: `tenant_today(timezone, now)`, `day_bounds(start, end, timezone) -> tuple[datetime, datetime]`. Kullanıcıları sağlık, içgörü, değer, kullanım ve ops görünümleri (üçlü kuralı sağlanıyor) |
| Kapsam dışı | Kullanım raporunun maliyet günleri (`usage_service.report` → LiteLLM `/tag/daily/activity`, UTC; satıcı API'si dilim almıyor) docs/11'e not. `apps/portal_api/api/voice/calls.py` `date.today()` analitik raporu değil, ses çağrı listesi (voice-engineer): § "İleride" |

**Görünür değişiklik.** Analitik ısı haritası, kanal grafiği, memnuniyet ve sağlık raporu günleri kurum gece yarısında
bölünür. "Bugün" kurumun bugünüdür.

**B8 sırası.**
1. **Adım 13 (agent-engineer):** 12 yönteme `timezone: str | None = None`. `None` iken bugünkü UTC davranışı sürer;
   taban satırları yerinde kalır. Kendi test çağıranlarını dilimli çağrıya geçirir.
2. **Adım 14 (platform-engineer):** bütün görünüm çağrıları dilim ve kurum gününü geçirir; `ratings_daily` daralır.
3. **Adım 15 (agent-engineer):** `timezone` zorunlu olur, `None` dalı ve iki taban satırı silinir.

Yama değildir, çünkü genişlet → taşı → daralt sırasıdır ve 3. adımda kalkar.

**Test (davranış; beklenen gün testte `zoneinfo` ile hesaplanır, tarih listesi yazılmaz).**
- **Gece yarısı tutarlılığı (sözleşme testi, sahte + Postgres):** kurum dilimi `Europe/Istanbul`. Kayıtlar kurum
  saatiyle D günü 23:30 ve D+1 günü 00:30. Pencere [D, D] için:
  - `sum(daily.runs) == sum(per_assistant.runs) == 1`;
  - `daily` günü `datetime(…, tzinfo=UTC).astimezone(ZoneInfo(tz)).date()` ile hesaplanan güne eşit;
  - `channels_daily` ve `value` aynı pencerede aynı sayıyı verir.
- **Görünüm testi (sağlık raporu):** aynı kurgu. Rapordaki asistan özetlerinin toplamı günlük dökümün toplamına eşit;
  memnuniyet sayıları (`counts_by_slug`) `ratings_daily` toplamına eşit.
- **`today`:** saat kurum gününün ilk saatine (UTC'de önceki gün) sabitlenir. Raporun `end` değeri kurumun günü olur.

### D4 — Ön yüz

- **Ses dökümü tipi:** önce voice-engineer, portal ucu `GET /voice/batches/{id}/items/{item}/transcript`'e
  (`apps/portal_api/api/voice/batches.py:104`) `BatchTranscriptOut` yanıt şeması ekler:
  - `text: str`;
  - `duration: float | None`;
  - `segments: list[TranscriptSegmentOut] | None`.

  Saklı nesnede iki anahtar bulunmayabilir; vLLM `verbose_json` çıktısının ikisini hep taşıdığı kanıtlanmadı (denetmen
  önerisi). Bu yüzden `duration` ve `segments` `None` varsayılanlıdır. Eksik anahtar 500 değil `null` döner.

  Üretilen tipte iki alan zorunlu anahtar ve `number | null` olarak çıkar (openapi-typescript `defaultNonNullable`).
  Bu yeni bir yanıt şeması, var olan şemaya alan eklemek değil. Tüketici (adım 18) `null`'ı ele alır. Bugünkü `dict`
  dönüşü ek alan taşıyorsa portalda düşer. Ön yüz yalnızca bu üç alanı okuyor (`types.ts:29–33`). Şema yeni dosyada:
  `apps/portal_api/api/voice/schemas.py` bugün yok.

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
  - Kural testi (denetmen önerisi): `new ESLint({ cwd: frontend })` ile `calculateConfigForFile` iki şeyi ölçer:
    - bir ürün dosyasında (`src/lib/sso.ts`) iki kural `error` (önem 2);
    - bir test dosyasında (`src/lib/sso.test.ts`) ve `e2e/` altında kapalı (K5).

    Bu yapılandırmayı ölçer, kütüphanenin kendisini test etmez. Tip bilgili `Linter` programı kurulmaz.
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
incelemesi gelir. Ön koşulu olduğu kod adımları:
- adım 2 (`arch_rules`);
- adım 3 (`apps/shared` matris satırı, `pyproject.toml` sahibi);
- adım 8 ve 16 (bağlı dosya);
- adım 19 ve 20 (kod standardı);
- adım 21 (§13).
1. **ADR-069 eki + ANAYASA §4 ve §15.9:**
   - `apps/shared/` bileşim düzenine girer (D1 kuralı);
   - §15.9 "Kalan taban" satırı adım 5'ten sonra kapanır;
   - `BS.md` bu planla kapanır.
   - `ENTRY_POINTS` / `WIRING` ve §4'teki ölü `ops_main`, `ops_dependencies` adları kalkar. İzin listesi daralır, ama
     yine de kural kapsamı değişikliği sayılır.
   - `tests/test_architecture.py` `_OPS_FILES` ölü girdisi kalkar (adım 5b).
2. **ADR-094 eki + ANAYASA §4.2 › Kod standardı tablosu ve §15:**
   - ön yüz satırına "`!` yok, güvensiz tip dönüşümü yok (typescript-eslint, tip bilgili; test dosyaları hariç, K5)"
     eklenir;
   - §15 taban yerlerine `frontend/eslint-suppressions.json` eklenir (ESLint toplu bastırma, tam eşitlik: artık
     oluşmayan bastırma çıkış 2);
   - S17'de içe aktarma bildirimleri sayılmaz.
3. **ADR-098 eki + `.claude/skills/team-workflow` (bulgu 4, 6; K16):**
   - matrise eklenir: `backend/apps/shared` → platform-engineer; `backend/pyproject.toml` → platform-engineer;
     `backend/tests/contracts/{conftest,world,deletion_support}.py` → test-engineer (K16, TL kararı "test-engineer (Önerilen)").
     `backend/apps/shared` satırının metni A1'de onaylanır, dosyaya adım 3'ün commit'inde girer (K17, B3:
     `test_agent_docs` yolun var olmasını ve `backend/apps/*`'in sahipli olmasını birlikte istiyor).
   - "Kaynağa bağlı dosyalar" kapalı listesine iki kalem eklenir:
     - (a) `backend/pyproject.toml` `[tool.pyright] strict` listesinde **strict listesine alınan, taşınan ya da
       bölünen dosyanın yol satırı** (adım 3: `apps/shared`; adım 8: `modules/harness/contract`; adım 16:
       `apps/sandbox_service/dependencies.py`);
     - (b) taban dosyalarında **kural düzeltmesiyle kalkan (yanlış pozitif) taban satırının silinmesi**. Kuralı
       düzelten sahibin commit'ine girer; tabanın tam eşitlik denetimi aynı commit'i zorunlu kılar (adım 20:
       `frontend/src/baselines/s17-duplicate-blocks.json`, sahibi frontend-engineer).
4. **ANAYASA §13 Ekran + docs/18 (K10):**
   - Erişimi TL'de olan hesabın arkasındaki ekran yerel sınırlı test operatörüyle doğrulanır (adım 21).
   - Hesap yalnızca `HISAR_ENV=local` yığında açılır; sunucuda açılmaz.

## Adımlar (adım başı commit)

Ortak kapılar:
- **Arka uç adımları:** `backend-gates` › Kapı komutları (ruff ×2, tam `uv run --frozen pytest -q`; pyright testi
  dahil) ve `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- **Ön yüz adımları:** `frontend-gates` › Kapı komutları (`gen:types` + `git diff --exit-code`, `tsc -b --noEmit`,
  `lint`, `prettier --check src e2e`, `vitest run`).
- **Şema dokunan arka uç adımı:** ek olarak `npm run gen:api` ve `npx tsc -b --noEmit && npx vitest run
  src/i18n-keys.test.ts src/enum-maps.test.ts` (ADR-098 ek 2).

Her commit'te `TL onayı:` ve `Denetim:` satırları bulunur. Bağlı dosya satırı (bulgu 6) dosyanın **gerçek sahibiyle**
yazılır:
- `backend/tests/baselines/*` → `(sahip: test-engineer, danışıldı)`;
- `frontend/src/baselines/*` ve `frontend/eslint-suppressions.json` → `(sahip: frontend-engineer, danışıldı)`;
- `frontend/src/lib/{openapi.json,api-types.gen.ts}` → `(sahip: frontend-engineer, danışıldı)`;
- `backend/pyproject.toml` strict satırı → `(sahip: platform-engineer, danışıldı)` (A1 sonrası; platform-engineer'ın
  kendi adımında bağlı satır yazılmaz).

`pyproject.toml`'a üç adım dokunur (3, 8, 16). Satır commit'ten hemen önce güncel HEAD üzerinde düzenlenir; bu üç adımın
commit'leri aynı anda atılmaz.

| # | Sahip | İş | Dosyalar | Kabul ve test (§9) | Belge |
|---|---|---|---|---|---|
| A1 | planner taslağı → TL commit'i | D5 (1–4) | `docs/ANAYASA.md`, `docs/adr/` (ADR-069, -094, -098 ekleri), `.claude/skills/team-workflow/SKILL.md`, `docs/planlar/BK-anayasa.md` | TL onaylı commit; denetmen anayasa incelemesi UYGUN | — |
| 1 | voice-engineer | D4: portal döküm ucuna `BatchTranscriptOut` | `apps/portal_api/api/voice/batches.py`, `apps/portal_api/api/voice/schemas.py` (**yeni dosya**), `tests/portal_api/api/` döküm ucu testi, `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı, sahip frontend-engineer) | API testi: mutlu yol alanları; **saklı nesnede `duration` / `segments` anahtarı yokken 200 ve iki alan `null`** (denetmen önerisi); yetkisiz; çapraz kiracı 404. `test_openapi_contract.py`; ön yüz `tsc -b` + S18 yeşil | docs/03 portal ses bölümü (üretilen) |
| 2 | test-engineer | D1 kuralı: `apps/shared` alt katmanı ve süreç dışı paket; `ENTRY_POINTS` / `WIRING` ölü adlar; süreç `config.py`'sine `apps.shared.config` izni (B1); `apps/shared` SQL taşımaz testi (B2) (A1'den sonra) | `backend/tests/arch_rules.py`, `backend/tests/test_architecture.py` | Kırmızı örnekler `tmp_path`'te ya da kural işlevine verilen örnek dosyayla: `apps/shared` → süreç içe aktarması yakalanır; `apps/shared/api` → `modules.x.adapters` yakalanır; süreç → `apps.shared` serbest. **Config (B1):** `test_config_imports_only_settings` izinli listesine yalnızca `apps.shared.config`; kırmızı örnek: süreç `config.py`'si `apps.<başka süreç>.config`'i ya da `apps.shared.wiring`'i içe aktarınca yakalanır; `apps.shared.config` serbest. **SQL (B2):** `apps/shared/**/*.py` içinde `text(` ya da `SELECT ` yok (bugün dizin yok, test boş kümede yeşil ve kırmızı örnekle ölçülür); kırmızı örnek: `apps/shared/wiring/x.py` içinde `text("SELECT 1")` yakalanır | — |
| 3 | platform-engineer | D1 ekle: taşıma; ops ve platform tüketicileri geçer; başka sahipli tüketicisi olan sembollerin eski yerinde açık yeniden dışa aktarım | `backend/apps/shared/**` (yeni; `config.py` geçici olarak `OpsSettings` tanımını da taşır), `backend/apps/{ops_api,portal_api}/config.py` (açık yeniden dışa aktarım; portal'da `PortalSettings`, `OpsSettings`, `get_ops_settings`), `backend/apps/{ops_api,portal_api}/**` (platform-engineer dosyaları, tüketici haritası; `wiring/platform.py` ve `api/platform/security.py` `current_session`), haritadaki platform-engineer testleri (`OpsSettings` tüketicileri `apps.ops_api.config`'ten), `backend/pyproject.toml` (`apps/shared` strict satırı; A1 sonrası kendi dosyası, bulgu 4), `backend/tests/baselines/{cross_service,apps_layers}.json` (bağlı, sahip test-engineer), `docs/mimari-harita.md` (bulgu 9), `.claude/skills/team-workflow/SKILL.md` (yalnızca `backend/apps/shared` matris satırı ve paragraf başlığı; metin A1'de onaylı, `docs/planlar/BK-anayasa-A1.md` § 4.1; K17, B3; ayrıca "Ortak" satırından `health`, A1 eki § 2 a), `.claude/agents/platform-engineer.md`, `.claude/skills/multi-tenancy/SKILL.md`, `.claude/skills/backend-gates/SKILL.md` (çapa yolları `apps/shared`'e; A1 eki § 1, K18), `docs/02-veri-modeli.md:1202` (`wiring/transaction.py` yolu), D1 › kapanış dosyaları | İlk iş tüketici haritasını HEAD'de yeniden ölçmek: AST taraması `ast.walk` ile, fonksiyon içi `ImportFrom` düğümleri dahil, `backend` / `evals` / `infra` altındaki bütün `*.py` (sürüm 4 önerisi). Taban: `cross_service.json`'a anahtar eklenmez, yalnızca satır silinir; adım sonunda `cross_service` boş, `apps_layers` boş. `apps/portal_api/config.py`'de `OpsSettings` / `get_ops_settings` yalnızca `# BK adım 5'te silinir` işaretli yeniden dışa aktarım satırında ("portal paketinde 0" ölçütü adım 5'te). `test_customer_portal_does_not_import_operator_modules` yeşil. `gen:api` sonrası OpenAPI farkı yok. `apps/shared` dosyaları ≤ 300. `test_every_file_is_standard_baseline_or_strict` yeşil. `test_agent_docs` (`test_ownership_matrix`, `test_paths_exist`) yeşil: dizin ve matris satırı aynı commit'te. Commit iletisinde ek satırlar: `Anayasa metni: docs/planlar/BK-anayasa-A1.md § 4.1 (A1 anayasa incelemesi docs/denetim/<kayıt>.md)` ve `Anayasa metni: docs/planlar/BK-anayasa-A1-ek1.md § 1, § 2 a (inceleme docs/denetim/<kayıt>.md)`; `.claude/` değişikliği yalnızca bu satırlarla sınırlı (`git diff` ile). D1 › kapanış ölçümü 0 | docs/08 › ops-api bölümü (ortak paket cümlesi), `docs/mimari-harita.md` |
| 4a | voice-engineer | D1 tüketici: `PgTenantScope` yeni yoldan (`wiring/voice.py` ayrıca `AppState`); `api/voice/agent.py` `current_session`'ı `wiring/platform.py`'den alır (1'den sonra; aynı sahip, `batches.py` ortak) | `apps/portal_api/api/voice/{agent,batches,calls,detect,library}.py`, `apps/portal_api/wiring/voice.py` | `tests/modules/voice`, `tests/portal_api/api` ses testleri | — |
| 4b | integrations-engineer | D1 tüketici (`PgTenantScope`, `tenant_scope`, `AppState`) | `apps/portal_api/wiring/connections.py` | `tests/modules/connections`, `tests/contracts/connections` | — |
| 4c | agent-engineer | D1 tüketici (`PgTenantScope`, `tenant_scope`, `get_model_catalog`; `tasks.py` `AppState`) | `apps/portal_api/wiring/{harness,tasks}.py` | `tests/portal_api/api` görev / harness testleri | — |
| 4d | rag-engineer | D1 tüketici | `apps/portal_api/wiring/knowledge.py`, `tests/contracts/knowledge/{test_collections,test_library}.py`, `backend/scripts/load_documents.py` | `tests/contracts/knowledge`, `tests/modules/knowledge` | — |
| 4e | test-engineer | D1 tüketici | `tests/db/` 13 dosya, `tests/contracts/conftest.py` (K16), `tests/live/` 5 dosya, `tests/{test_architecture,test_openbao_config,test_openapi_contract,test_proxy_allowlist}.py` (haritadaki satırlar; `get_ops_settings` / `OpsSettings` → `apps.ops_api.config`); sürüm 6: `tests/contracts/{world,deletion_support}.py`, `tests/db/test_workflows.py` (fonksiyon içinde 3 yer), `tests/test_eval_patterns.py:101` (`EVENT_SUBSCRIPTIONS` / `EVENTS_QUEUE` → `apps.shared.wiring.events`) | Tam takım (canlı testler toplanır, koşulmaz: `uv run pytest --collect-only -q tests/live` çıkış 0) | — |
| 4f | devops | D1 tüketici | `infra/drill/drill_run.py` | `uv run --frozen ruff check --config pyproject.toml ../infra`; `python -c "import …"` ile içe aktarma kontrolü (betik yığın ister, koşulmaz) | — |
| 5 | platform-engineer | D1 kaldır: yeniden dışa aktarımlar silinir (sürüm 6: `wiring/{transaction,events}.py` silinir; team-workflow "Ortak" satırı, A1 eki § 2 b); `OpsSettings` / `get_ops_settings` tanımı ops config'e; `signup.py` `current_session`'ı `wiring/platform.py`'den alır | `apps/portal_api/{wiring/transaction.py,dependencies.py,config.py,adapters/studio_collection_usage.py}` (dışa aktarım satırları; boşalan dosya silinir), `apps/shared/config.py`, `apps/ops_api/config.py`, `apps/portal_api/api/platform/signup.py`, `backend/hisar_core/config.py` (belge dizesi) | D1 › "kaldır" `git grep` ölçütleri 0; `cross_service` 0, `apps_layers` 0; tam takım | — |
| 5b | test-engineer | `_OPS_FILES` ölü girdisi (bulgu 5) | `backend/tests/test_architecture.py` | `_OPS_FILES` boş; `test_only_operator_processes_load_ops_settings` yeşil | — |
| 6 | platform-engineer | D2 `ops_api/cli.py` | `apps/ops_api/{cli.py,wiring/**,commands/**}`, `.claude/skills/team-workflow/SKILL.md` (ops satırına `wiring`: yeni `apps/ops_api/wiring/` dizini sahipsiz kalmasın; K19, A1 eki § 4.2) | Komut testleri (`tests/portal_api/api/test_ops_api.py`, CLI testleri), `test_logging` `print` kuralı; `cli.py` ≤ 300 | — |
| 7 | platform-engineer | D2 `portal_api/dependencies.py` | `apps/portal_api/{dependencies.py,wiring/platform.py,main.py}`, `tests/portal_api/api/{conftest,test_auth_api}.py` (`deps.get_identity_provider` vb. başvurular yeni modüle) | Tam takım; dosya ≤ 300 | — |
| 8 | agent-engineer | D2 `harness/contract` paketi | `modules/harness/contract/**` (yeni), `modules/harness/contract.py` (silinir), `backend/pyproject.toml` strict satırı (bağlı, sahip platform-engineer; A1 D5-3 a) | Genel ad kümesi önce = sonra (tek seferlik ölçüm, rapora); `tests/contracts/harness`, `tests/test_modules.py` (sözleşme paketi kuralı), pyright testi | — |
| 9 | agent-engineer | D2 `engine.py` | `modules/harness/services/{engine,run_prepare,run_graph,run_resume}.py`, `tests/modules/harness/conftest.py` (`monkeypatch.setattr(engine, "HisarMiddleware", …)` hedefi `run_graph`'a; sürüm 4 taraması), `tests/test_eval_patterns.py` (iki satır: `runner._engine._models` → `runner._engine._graph._models`; sahibi test-engineer, danışıldı, ONAY), `.claude/agents/agent-engineer.md:151` (çapa atfı `engine.py` → `run_graph.py`; K19, A1 eki § 4.1) | `tests/modules/harness` (koşu, onay, sürdürme, alt asistan, akış: davranış testleri değişmeden geçer); dört dosya ≤ 300; C901 / PLR0915 yeni `noqa` yok | `docs/07` motor bölümü dosya adları (varsa) |
| 10 | agent-engineer | D2 `agent_service/dependencies.py` | `apps/agent_service/{dependencies.py,main.py,runs_worker.py,webhook_worker.py,wiring/infra.py}`, `tests/modules/{harness,sandbox}` içindeki `build_sandbox` başvuruları | `tests/agent_service`, `tests/modules/{harness,sandbox}`, `tests/test_evals_import.py` (evals'in içe aktardıkları yerinde) | — |
| 11 | integrations-engineer | D2 `api_tools.py` → `openapi_spec.py` | `modules/connections/{domain,adapters,services,ports}`, `tests/modules/connections/test_api_tools.py` | `tests/modules/connections`, `tests/contracts/connections`; iki dosya ≤ 300 | — |
| 12 | integrations-engineer | D2 `connections/contract` | `modules/connections/contract/{__init__,services,jobs}.py` | Genel ad kümesi önce = sonra; `tests/contracts/connections` | — |
| 13 | agent-engineer | D3 genişlet: 12 `RunStats` yöntemine `timezone: str \| None = None`; `_p` dilimli; `activity` aralığı dilimli | `modules/harness/contract/tables.py`, `modules/harness/adapters/pg_run_stats.py`, `tests/contracts/harness/{test_run_stats.py,fakes/run_stats.py}` (sahte deseni test-engineer'a danışılır), `tests/db/test_assistant_runs.py`, `tests/live/test_assistant_health_live.py` (çağrılar dilimli) | D3 › gece yarısı tutarlılığı (sahte + Postgres); `timezone` verilmeyince bugünkü sonuç (geçiş testi, adım 15'te silinir) | — |
| 14 | platform-engineer | D3 tüketici: görünümler dilim, kurum günü sınırı ve `today`'i kurumdan; `ratings_daily` dilimli; yönlendiriciler `date.today()` geçirmez | `apps/shared/views/{assistant_health_service.py,days.py}` (yol düzeltmesi, bulgu 3), `apps/portal_api/views/{assistant_insights_service,usage_patterns,run_trace_service,usage_service,value_service}.py`, `apps/portal_api/api/views/usage.py`, `apps/portal_api/api/studio/assistants.py`, `apps/portal_api/wiring/views.py` (saat), `apps/ops_api/{views/health.py,api/ops.py,dependencies.py}`, `modules/conversations/{ports.py,adapters/pg_feedback.py}`, `tests/contracts/conversations/{test_tables.py,fakes/feedback.py}`, `tests/db/test_general_assistant.py` (`:123` `daily` ve `:132` `ratings_daily` dilimli), `tests/portal_api/api/{test_usage_api,test_general_chat_api,test_ops_api}.py`, `backend/tests/baselines/timezone_literals.json` (bağlı, sahip test-engineer; `pg_feedback` satırı) | D3 › görünüm testi ve `today` testi; `ratings_daily` sözleşme testi aynı yöntem. **Görsel spot kontrol (denetmen önerisi):** analitik ısı haritası ve kanal grafiği 1440×900 ekran görüntüsü, görsel doğrulama kaydına | docs/11 (gün sınırı kurumdan, maliyet günleri UTC) |
| 15 | agent-engineer | D3 daralt: `timezone` zorunlu, `None` dalı ve geçiş testi silinir | `modules/harness/contract/tables.py`, `adapters/pg_run_stats.py`, `tests/contracts/harness/{test_run_stats.py,fakes/run_stats.py}`, `backend/tests/baselines/timezone_literals.json` (bağlı, sahip test-engineer) | `timezone_literals` boş; `test_code_standard` saat dilimi kuralı yeşil; `git grep -n "timezone: str | None = None" -- backend/modules/harness` 0 | — |
| 16 | agent-engineer | `pyright_standard` 5 → 4 (K6): kubernetes istemcisi kurulumu `k8s_cluster.py`'de `in_cluster()` bağlam yöneticisine | `modules/sandbox/adapters/k8s_cluster.py`, `apps/sandbox_service/dependencies.py`, `backend/pyproject.toml` strict satırı (bağlı, sahip platform-engineer; D5-3 a "strict listesine alınan"), `backend/tests/baselines/pyright_standard.json` (bağlı, sahip test-engineer) | Adımın ilk işi ölçüm: dosya strict'e alınınca pyright 0 hata. Değilse adım durur, yöneticiye. `tests/modules/sandbox` | — |
| 17 | frontend-engineer | D4 ekran: `api-connect-form` taşması; analitik çağrı listesi 390 ölçümü; MCP bağlantı satırı yeniden bakış | `features/mcp/components/api-connect-form.tsx`, gerekirse `features/analytics/components/calls-list.tsx` | **Görsel doğrulama:** 1440×900 ve 390×844, açık / koyu, klavye; yatay kaydırma yok (`document.documentElement.scrollWidth <= innerWidth`, tarayıcıda ölçülür); kayıt `docs/denetim/<tarih>-bk-gorsel-dogrulama.md` (yönetici) | — |
| 18 | frontend-engineer | D4 ses dökümü tipi (1'den sonra; `null` ele alınır); `CollectionAccess` silinir; guardrail yer tutucuları (K9); docs/10:901 atfı; `errors.ts` bölme; iki eski ad (`mcp_url_not_public`, `mcp_url_unresolvable`) **silinmez** (K12), "eski adlar" yorumu yalnızca bu iki satırın üstüne taşınır | `features/voice/{api,types}.ts` ve döküm bileşeni, `features/collections/types.ts`, `features/guardrails/{schemas.ts,components/guardrails-panel/custom-rules.tsx}`, `lib/errors*.ts`, `lib/errors.test.ts`, `locales/en/*`, `docs/10-portal-tasarim.md`, `frontend/src/baselines/handwritten-api-types.json` (kendi dosyası) | `vitest run src/features/{voice,guardrails,collections} src/lib`; döküm bileşeni `duration: null` ve `segments: null` ile çizilir (davranış testi); kural testleri; `errors.ts` ≤ 300; guardrail testi sınırı `RULE_KIND` satırından okur (`schemas.test.ts:76` deseni), sayı yazmaz | docs/10:901 |
| 19 | frontend-engineer | D4 K10 lint (A1'den sonra): kurallar, 15 `!`, `sso.ts`, `eslint-suppressions.json`, yapılandırma testi | `frontend/eslint.config.js`, `frontend/eslint-suppressions.json` (yeni), 10 dosya (Bugün § 3), `lib/sso.ts`, `src/code-standard.test.ts` | `npm run lint` 0; `calculateConfigForFile` ölçümü (D4); **görsel spot kontrol:** avatar, kalite-geri bildirim grafiği, rol atama sayfası 1440×900 (davranış aynı) | docs/10 › Kod standardı |
| 20 | test-engineer | D4 S17 kuralı (A1'den sonra) | `frontend/src/test/rules/structure.ts`, `frontend/src/baselines/s17-duplicate-blocks.json` (bağlı, sahip frontend-engineer; D5-3 b "kural düzeltmesiyle kalkan taban satırı") | Kırmızı örnek (D4); taban boş | — |
| 21 | devops | Yerel test operatörü (K10, A1'den sonra; **`security` danışılır**, denetmen önerisi) | `infra/Makefile` (`kc-operator-test`), `infra/totp_code.py` (stdlib RFC 6238; CI'da ruff `../infra` kapsamında), `backend/tests/test_totp_code.py` (yeni; değişikliği yapan sahip yazar, desen test-engineer; emsal `tests/test_gpu_targets.py` `infra/` betiğini sınar), docs/18 | Kabul ölçütleri aşağıda (adım 21 kabulü) | docs/18 |
| 22 | devops | Çalışma kopyası temizliği (K15 "Rapordan sonra sil"): önce rapor (her çalışma kopyasının ve `claude/silly-goldstine-f7e11f` dalının `main`'e girmemiş commit'leri, `git log main..<ref>`; kirli dosyaları) yöneticiye, sonra silme (commit yok). İzlenmeyen `evals/reports/2026-10-16-harness.md`, `hazir-sesler/` dokunulmaz | `git worktree remove`, `git branch -d claude/silly-goldstine-f7e11f` | `git worktree list` yalnızca ana kopya | — |

**Adım 21 kabulü:**
- **TOTP testi (bulgu 7):** RFC 6238 ek B test vektörleri (SHA-1, 8 hane; aracın 6 haneli kipi aynı HMAC'ten) ve
  pencere sınırı.
  - Komut: `cd backend && uv run --frozen pytest -q tests/test_totp_code.py`.
  - **CI'da koşar:** `backend/tests` altında, `.github/workflows/ci.yml`'nin tam `pytest -q` adımına girer; yeni CI
    adımı yok, `.github/` değişmez.
- **Yalnızca yerel:** komut iki koşuldan **biri sağlanmazsa** reddeder (emsal `tests/live/conftest.py:60`):
  - (1) `HISAR_ENV == "local"`;
  - (2) Keycloak yönetim adresinin ana makinesi `localhost` / `127.0.0.1`.

  Compose iç adı `keycloak` tek başına yerel sayılmaz; sunucuda da aynı ad var. `MODEL_BACKEND` ayırt edici olarak
  kullanılmaz. `security`'nin danışma notu adım
  raporuna yazılır; ret durumunda adım durur.
- **TOTP kurulum yolu:** Keycloak'un kendi içe aktarması (`POST /admin/realms/hisar-ops/partialImport`).
  - Kullanıcı kalıcı parola ve `otp` kimlik bilgisiyle gelir: `credentialData` `{"subType":"totp","digits":6,"period":30,"algorithm":"HmacSHA1"}`,
    tohum yerelde üretilir.
  - Tohum `infra/.env`'e yazılır; dosya taranmaz ve basılmaz.
  - CONFIGURE_TOTP ekranından gizli anahtar okunmaz.
  - Adımın ilk işi, yerel Keycloak sürümünde `partialImport`'un `otp` kimlik bilgisini kabul ettiğini depo dışı
    denemeyle göstermek. Kabul etmiyorsa adım durur, TL'ye seçenek gider.
- **Tarayıcı:** operatör konsolu bu hesapla açılır; ekran görüntüsü görsel doğrulama kaydına.

## Sıra ve paralellik (tek aşama)

```text
A1 ─► 2 ─► 3 ─┬─► 4a* ─┐
              ├─► 4b ──┤
              ├─► 4c ──┼─► 5 ─► 5b
              ├─► 4d ──┤      └─► 6 ─► 7 ─► 14
              ├─► 4e ──┤
              └─► 4f ──┘
1 ─► 4a* (aynı sahip: voice-engineer önce 1'i, sonra 4a'yı commit'ler; ikisi de `api/voice/batches.py`'ye dokunur)
1 ─► 18
A1 ─► 8 ─► 9 ─► 10 ─► 13 ─► 14 ─► 15 ─► 16      (13 agent; 14 platform, 7'den ve 13'ten sonra; 15 agent)
A1 ─► 19, 20, 21
11 ─► 12            (connections hattı; A1'e bağlı değil; 4b ile aynı sahip, farklı dosya; sırayla commit'lenir)
17                  (bağımsız)
```

**Çakışma çözümü (bulgu 1).** `apps/portal_api/api/voice/batches.py` adım 1 ile 4a'ya düşer. İkisi de voice-engineer'ın
olduğu için tek ajanda sıralanır: önce 1 (şema; 3'ten bağımsız), 3'ten sonra 4a. Aynı dosya iki ajana verilmez.

Öteki çakışma noktaları:

| Dosya | Adımlar | Çözüm |
|---|---|---|
| `tests/db/test_general_assistant.py` | yalnızca 14 (platform-engineer) | 13 bu dosyaya dokunmaz. 14, isteğe bağlı parametre varken iki çağrıyı da dilimli yapar; 15 dokunmaz |
| `tests/db/test_assistant_runs.py` | yalnızca 13 (agent-engineer) | — |
| `apps/shared/views/assistant_health_service.py` | 3 (taşıma), 14 (dilim) | Aynı sahip (platform-engineer); 14, 3'ten sonra |
| `apps/portal_api/wiring/platform.py` | 3, 7 | Aynı sahip, sıralı |
| `apps/shared/config.py`, `apps/ops_api/config.py` | 3, 5 | Aynı sahip (platform-engineer), sıralı; 4e arada yalnızca tüketici satırlarını değiştirir |
| `tests/test_architecture.py` | 2, 4e, 5b | Aynı sahip (test-engineer), sıralı |
| `backend/pyproject.toml` | 3, 8, 16 | Bağlı satır; commit anında güncel HEAD'den, sırayla |
| `tests/test_eval_patterns.py` | 9 (agent-engineer; iki satır, test-engineer danışması ONAY), 4e (test-engineer) | Önce adım 9'un commit'i; 4e bu commit'ten sonra gelir. Aynı anda iki ajana açık olmaz |
| `.claude/skills/team-workflow/SKILL.md` "Ortak" satırı | 3 (`health`), 5 (`events`, `transaction`) | Aynı sahip (platform-engineer), A1 eki metniyle |

- **Paralel yürüyebilir** (farklı sahip, ortak dosya yok):
  - 4a–4f birbirine göre;
  - agent hattı 8–10 platform hattıyla;
  - 11–12;
  - 17, 19, 20, 21.
- **Üretilen dosyalar:** yalnızca adım 1 OpenAPI üretir. Adım 3, 7 ve 14 üretip farkın sıfır olduğunu gösterir,
  commit'e koymaz. Adım 14 görünüm şemalarını değiştirmez; `today` parametresi uçta yoktu.
- **Teslim kapısı:** A1 ve 1–21 bitince tek kapı. Adım 22 (rapor → silme) kapıdan bağımsız.

## Anayasa / ADR etkisi

- A1: ADR-069 eki, ADR-094 eki, ADR-098 eki; ANAYASA §4, §4.2 tablosu, §13, §15 (giriş paragrafı taban yerleri,
  §15.9 kapanış); `.claude/skills/team-workflow`; docs/18.
- `docs/mimari-harita.md`: adım 3'ün dosya listesinde, aynı commit'te (platform-engineer). Etkileşimli harita
  artifact'i yöneticinin; adım 3'ten sonra güncellenir.
- K16 (tests/contracts kök dosyalarının sahibi) A1'deki ADR-098 ekine girer.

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
- **Görsel doğrulama:** adım 17 ve 19 (ekran görüntülü kayıt), adım 14 (ısı haritası ve kanal grafiği spot), adım 21
  (operatör konsolu). E2E yok (TL istemedikçe).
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
| K16 | `backend/tests/contracts/{conftest,world,deletion_support}.py` sahibi | "test-engineer (Önerilen)" | test-engineer; A1'deki ADR-098 ekine girer | platform-engineer |
| K17 | A1 taslağı bulguları B1–B3 (plan sürüm 5) | "Hepsi onay, tek tur (Önerilen)" | B1, B2: adım 2'ye config izin genişletmesi ve "apps/shared SQL taşımaz" testi, kırmızı örnekleriyle; B3: `backend/apps/shared` matris satırı adım 3'ün kod commit'inde `.claude/skills/team-workflow/SKILL.md`'ye girer, metni A1'de onaylı, commit iletisinde ek satır; tek tasarım kapısı turu | A1 incelemesini önce yapıp planı sonra değiştirmek; joker yolla (`backend/apps/shared*`) satırı A1'de eklemek (yama, §1.1 madde 5) |
| K18 | Adım 3'te bulunan kapanış eksikleri (portal içi bağımlılıklar) ve `.claude` çapaları | "Önerilerle sürüm 6 (Önerilen)" | D1 › kapanış: `.claude` çapaları adım 3 / 5 commit'lerinde `apps/shared`'e (A1 eki); `wiring/events.py` shared'e, işaretli yeniden dışa aktarım ve 4e tüketicileri; `ViewUnit` / `ViewScope` shared'e (`embed_service.py` için public-api-engineer danışılır); `OutModel` / `_Changed` shared'e, portal `OutModel`'i kalıcı yeniden dışa aktarır; `TemplateOut` kapanışı shared'e; `get_model_catalog` `get_settings()`'ten, uzlaştırıcılarda `s` zorunlu, `AppState` shared `transaction.py`'ye | `OutModel`'in 23 tüketicisini yeni yola almak; shared'in portal paketini içe aktarabilmesi (kural gevşetme) |
| K19 | Kodu taşıyan / bölen commit'te `.claude` örnek yolları | "Evet, genel kural (Önerilen)" | BK'de kodu taşıyan ya da bölen her commit, `.claude` dosyalarındaki ilgili yol ve çapa başvurusunu aynı commit'te günceller; yalnızca yol (ve gerekirse `::Sembol`) değişir, metin değişmez. Kural ve bulgu listesi A1 ekinde (`docs/planlar/BK-anayasa-A1-ek1.md` § 0, § 4); ilk örnek adım 9 (`agent-engineer.md:151`) | yol düzeltmesini ayrı anayasa commit'ine bırakmak (ara commit'te `test_agent_docs` kırmızı) |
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

- **K16 — `backend/tests/contracts/{conftest,world,deletion_support}.py` kimin? (sürüm 1 tasarım kaydı, anayasa
  boşluğu).** Sahiplik matrisi `backend/tests/contracts/<m>` alt dizinlerini (modül sahibi) ve kök
  `backend/tests/conftest.py`'yi (test-engineer) sayıyor. Bu üç kök dosya ise ortak sözleşme altyapısı ve sahipsiz.
  BK'de adım 4e `tests/contracts/conftest.py`'ye dokunuyor. Öneri: **sahibi test-engineer olur, A1'deki ADR-098 ekine
  girer** (D5-3). Gerekçe: üçü de modül değil ortak fikstür ve desen (`scope` fikstürü sahte ve Postgres kapsamı); bu
  zaten test-engineer'ın işi (team-workflow "dizin sahibi ortak fikstür, sahte taban ve deseni tutar"). Alternatif:
  platform-engineer (çekirdek fikstürü olarak); reddedilir, desen sahibiyle fikstür sahibi ayrışır.
  **TL kararı (2026-11-25, aynen): "test-engineer (Önerilen)".**

## İleride (ayrı iş; BK kapsamı genişlemez)

- **Ses çağrı listesinde `today` (sürüm 2):** `apps/portal_api/api/voice/calls.py` `date.today()` süreç saatinden.
  Analitik raporu değil, D3 kapsamı dışında. voice-engineer'ın sonraki planında kurum gününe alınır (`apps/shared/views/days.py`
  yardımcısıyla).

- **Eski hata kodu eşanlamlılarının silinmesi (K12, TL 2026-11-25: "Hayır, güncellenmedi"):** `frontend/src/lib/errors.ts`
  `mcp_url_not_public`, `mcp_url_unresolvable` ve `errors.test.ts` `OTHER_CODES`'taki iki satır, sunucu DZ4'lü
  sürümle güncellendikten sonra frontend-engineer'ın küçük planıyla silinir (DZ4 adım 3: "bir sürüm eşanlamlı").
- **İzsiz eski `noqa` girdileri (K14):** E402 76, F403 4, E731 3, E501 2, ASYNC240 1, voice-agent BLE001 1; sahipleri
  ai-quality (`evals/`), devops (`infra/`), voice-engineer (`infra/voice-agent`, `modules/voice`); önce §15'e taban mı
  izin mi kararı.
- **390–394 satır arası beş dosya (K3):** `voice/contract/core.py`, `harness/services/tool_middleware.py`,
  `connections/services/mcp_service.py`, `hisar_core/durable.py`, `harness/services/harness.py`; dokunan plan böler.
- **DZ6 (K11)** ve **`ROLES` (K7):** ayrı planlar.

## Sürüm 5 → 6 (adım 3 durması; TL kararı K18, 2026-11-25: "Önerilerle sürüm 6 (Önerilen)")

| Konu | Plandaki karşılığı |
|---|---|
| Plan taşınan tanımların portal içi bağımlılıklarını saymamıştı | D1 › "Taşınan tanımların kapanışı" (ölçüm yöntemi, tablo, yineleme sonucu 0); adım 3 kabulüne kapanış ölçümü |
| 1. `.claude` çapaları (`platform-engineer.md:136`, `multi-tenancy:46`, `backend-gates:94`, `team-workflow:60`) | A1 eki `docs/planlar/BK-anayasa-A1-ek1.md`; adım 3 (§ 1, § 2 a) ve adım 5 (§ 2 b) dosya listeleri ve ileti satırları |
| 2. `wiring/events.py` | D1 tablosu; Ekle madde 1 (işaretli yeniden dışa aktarım); tüketici haritası (platform 3, test-engineer 4e); Kaldır (dosya silinir) |
| 3. `views/ports.py` | D1 tablosu (`ViewUnit`, `ViewScope` shared; ötekiler portal); harita (platform 3, `embed_service.py` public-api-engineer danışma) |
| 4. `OutModel` / `_Changed` | İlke › tek istisna (kalıcı yeniden dışa aktarım, gerekçe ve "yama değildir"); D1 tablosu |
| 5. `TemplateOut` kapanışı | D1 tablosu; OpenAPI bileşen adları değişmez (adım 3 OpenAPI fark ölçütü) |
| 6. `get_model_catalog`, uzlaştırıcılarda `s`, `AppState` | D1 tablosu; kapanış tablosu; harita (`AppState` 4a / 4b / 4c ve platform 3) |
| Planner taraması: ek kapanış | `AssistantHealthReportOut`'un altı alt şeması, `_health_day`, `_SAFE_METHODS`, `wiring/transaction.py`'nin kalan dört adı (`PgTenantUnitOfWork` tüketicisi `adapters/evaluation.py`); `docs/02-veri-modeli.md:1202` ve ANAYASA §15.7 yol atfı (A1 eki § 3) |
| Çakışma: `tests/test_eval_patterns.py` | Sıra tablosu: adım 9 (test-engineer ONAY, iki satır) → 4e |
| K19 "Evet, genel kural (Önerilen)": `.claude` örnek yolları taşıyan commit'te | A1 eki § 0 (kural), § 4 (tam tarama ve bulgular); adım 6, 9 satırları |

## Sürüm 4 → 5 (A1 taslağı bulguları; TL kararı K17, 2026-11-25: "Hepsi onay, tek tur (Önerilen)")

| Bulgu | Plandaki karşılığı |
|---|---|
| B1: `test_config_imports_only_settings` süreç `config.py`'sine `apps.shared.config` izni vermiyor; adım 3 kırmızı olurdu | D1 kural listesi; adım 2 (iş ve kabul: izinli listeye yalnızca `apps.shared.config`, kırmızı örnek); A1 taslağı § 2.1 (c) |
| B2: tablo sahipliği yalnızca süreç dizinlerinde denetleniyor; `apps/shared` dışında kalırdı | D1 kural listesi ("SQL taşımaz"); adım 2 (test ve kırmızı örnek); A1 taslağı § 2.1 (c), ADR-069 ek 1 madde 2 |
| B3: `backend/apps/shared` matris satırı dizinden önce yazılamaz (`test_paths_exist`), sonra da yazılamaz (`test_ownership_matrix`) | Adım 3 dosya listesi (`.claude/skills/team-workflow/SKILL.md`, yalnızca o satır) ve kabul (commit iletisinde `Anayasa metni:` satırı); D5-3; A1 taslağı § 4.1, § 7 |

## Sürüm 3 → 4 (`docs/denetim/2026-11-25-bk-v3-tasarim.md`, ŞARTLI UYGUN @ c3a2671e)

| Şart / öneri / tarama | Plandaki karşılığı |
|---|---|
| Şart 1: adım 3 `OpsSettings` / `get_ops_settings`'i portal config'ten 4e'deki tüketicilerden önce kaldırıyordu | D1 madde 1: `apps/portal_api/config.py` iki adı da `apps.shared.config`'ten açık, işaretli yeniden dışa aktarır; D1 taşıma tablosu; adım 3 dosya ve kabul sütunu ("portal paketinde 0" adım 3'ten çıktı, adım 5'te). Adım 5'in `git grep` deseni bu satırları kapsıyor; 5b sırası değişmedi |
| Denetmenin 2. tur örnek sırasını geri çekmesi | Kayıt; sürüm 3'teki `apps/shared/config.py` geçişi korunur |
| Öneri: tüketici ölçümü `ast.walk` | Adım 3 kabulü ve D1 › tüketici haritası yöntemi |
| Planner taraması: "kaldırma tüketiciden önce" (bütün plan) | Yöntem: taşınan / silinen / imzası daralan her sembol için `ast.walk` ile `ImportFrom` (fonksiyon içi dahil), dize modül yolu, `deps.X` / `dependencies.X` öznitelik başvurusu ve `monkeypatch.setattr` hedefi tarandı (oturum geçici dizini, HEAD 63f53bec). Sonuç: D1 (adım 3–5): harita eksiksiz, yalnızca şart 1. Adım 7: `deps.get_identity_provider` vb. yalnızca `tests/portal_api/api/{conftest,test_auth_api}.py` ve `apps/portal_api/main.py` → adım 7 listesinde. Adım 10: `dependencies.build_sandbox` / `make_signer` yalnızca `tests/modules/{harness,sandbox}` → listede. Adım 11: `parse_spec` / `ParseResult` / `SPEC_MAX_BYTES` yalnızca `modules/connections` içinde → aynı sahip, aynı adım. Adım 8, 12: genel adlar yeniden dışa aktarılır; sözleşme modülüne `monkeypatch` yok. Adım 14: view servislerinden `today` kalkıyor; servisi doğrudan kuran tek test `tests/portal_api/api/test_ops_api.py` → listede. Adım 15: `timezone` zorunlu; bütün çağıranlar 13 / 14'te geçiyor. Adım 16: `agent_sandbox` tek tüketici `apps/sandbox_service/main.py` → aynı sahip. Adım 18: `BatchTranscript` yalnızca `features/voice` → aynı adım. **Bulgu (düzeltildi):** adım 9, `tests/modules/harness/conftest.py:10` `monkeypatch.setattr(engine, "HisarMiddleware", …)`; bölmeden sonra `HisarMiddleware` `run_graph.py`'de kullanılacağı için hedef değişmezse yama sessizce etkisiz kalır ve zaman notu testleri bozulur. Dosya adım 9'a eklendi (agent-engineer, modül sahibi) |

## Sürüm 2 → 3 (`docs/denetim/2026-11-25-bk-v2-tasarim.md`, ŞARTLI UYGUN @ 28d77b33)

| Şart / öneri | Plandaki karşılığı |
|---|---|
| Şart 1: `OpsSettings` / `get_ops_settings` yeniden dışa aktarımı portal → ops yönünde yeni süreçler arası içe aktarma yaratıyordu | D1 › "Ekle → tüketiciler geçer → kaldır" madde 1–3; D1 taşıma tablosu; adım 3, 4e, 5. Hiçbir adımda portal → ops içe aktarması yok. Kabul: adım 3'te `cross_service.json`'a anahtar eklenmez (yalnızca var olan satırlar silinir), adım 5 sonunda `cross_service` 0 ve `OpsSettings` / `get_ops_settings` `apps/shared` ile `apps/portal_api`'de 0 satır |
| — kayıttaki örnek sıradan sapma (gerekçe) | Kayıt, tanımın adım 3'te portal config'te kalmasını ve `apps/ops_api/config.py`'nin onu yeniden dışa aktarmasını örnekliyor. Bu, `cross_service_imports` (`arch_rules.py:176–185`, anahtar dosya + içe aktarılan modül) ölçüsünde **yeni bir anahtar** doğurur: `("apps/ops_api/config.py", "<module> → apps.portal_api.config")` bugün tabanda yok. Kaldırılan dört ops satırı (ops.py, cli.py, dependencies.py, main.py → `apps.portal_api.config`) yerine yeni bir satır yazmak §15'e göre yeni ihlaldir; taban taşıma kuralı yalnızca pyright / type_ignore / ruff için tanımlı (§15.32). Sürüm 3 aynı amacı yeni anahtarsız sağlar: tanım adım 3'te süreç olmayan `apps/shared/config.py`'ye geçer (`PortalSettings`'in yanında, bugün de aynı modüldeydiler); ops config oradan yeniden dışa aktarır; tüketiciler 3 / 4e'de `apps.ops_api.config`'e geçer; adım 5'te tanım ops config'e taşınır. Müşteri portalının yüklediği modülde `OpsSettings` sınıfının bulunması bugünkü durumla aynıdır, geçiş süresince kötüleşme yok; adım 5'ten sonra portal hiç yüklemez. Denetmen kaydın sırasını aynen isterse sürüm 4'te değiştirilir |
| Öneri: adım 21 ret koşulu | Adım 21 kabulü: "iki koşuldan biri sağlanmazsa reddeder"; compose iç adı yerel sayılmaz |
| Öneri: `hisar_core/config.py` belge dizesi | Adım 5 (dosya listesi ve D1 madde 3) |
| Öneri: `current_session` iki dosyada doğrudan | Taşıma adım 3'e alındı (4a'nın içe aktarabilmesi için); `api/voice/agent.py` 4a'da, `api/platform/signup.py` 5'te `wiring/platform.py`'den alır; `apps_layers` adım 3'te boşalır |

## Sürüm 1 → 2 (`docs/denetim/2026-11-25-bk-tasarim.md`, ŞARTLI UYGUN @ 13a129db)

| Bulgu / öneri | Plandaki karşılığı |
|---|---|
| 1. Tüketici haritası yanlış ("tek istisna `wiring/knowledge.py`"); sahip başına ekle → geç → kaldır; `git grep` 0; adım 1 çakışması; `tests/contracts/conftest.py` sahibi | D1 › "Tüketici haritası" (sembol düzeyinde ölçüm, 7 sahip) ve "Ekle → tüketiciler geçer → kaldır"; adım 3 (ekle, açık yeniden dışa aktarım), 4a–4f (sahip başına), 5 (kaldır, `git grep` ve Python süzgeci 0); Sıra › çakışma çözümü (1 → 4a aynı ajanda); K16 |
| 2. Saat dilimi kapsamı yarım; `today` süreçten | D3 yeniden yazıldı: 12 `RunStats` yöntemi + `activity` aralığı, `ratings_daily`, görünüm sınırları (`counts_by_slug`, `satisfaction*`, `write_counts`), `today` kurumdan (`apps/shared/views/days.py`, bağlamadan saat); gece yarısı tutarlılık testi (günlük toplam = özet toplam, `zoneinfo`); adım 13–15 |
| 3. Adım 14 / 15 test dosyaları ve yol | Adım 13: `tests/db/test_assistant_runs.py`, `tests/live/test_assistant_health_live.py`, `tests/contracts/harness/*`; adım 14: `tests/db/test_general_assistant.py` (`:123`, `:132`), yol `apps/shared/views/assistant_health_service.py`; adım 15 yalnızca harness dosyaları. Aynı dosya iki ajana düşmez (Sıra tablosu) |
| 4. `pyproject.toml` strict satırı; D5-3 metni | Adım 3 dosya listesinde `backend/pyproject.toml` (`apps/shared`); D5-3 (a) "strict listesine alınan, taşınan ya da bölünen dosyanın yol satırı" |
| 5. `_OPS_FILES` sahipsiz | Adım 5b (test-engineer); D5-1 |
| 6. Bağlı dosya sahipleri; kural düzeltmesiyle kalkan taban satırı | "Adımlar" giriş paragrafı: dosya başına gerçek sahip; adım 1, 3, 5, 8, 14, 15, 16, 20 satırları düzeltildi; D5-3 (b) yeni kalem (A1) |
| 7. TOTP testinin yeri | Adım 21 kabulü: `infra/totp_code.py` + `backend/tests/test_totp_code.py`, komut yazılı, CI'nın tam `pytest` adımında koşar, `.github/` değişmez |
| 8. "12 dosya" → 10 | Bugün § 3 ve adım 19 |
| 9. `docs/mimari-harita.md`, `api/voice/schemas.py` | Adım 3 dosya ve belge sütunu; adım 1'de "yeni dosya" |
| Öneri: adım 1 eksik anahtarlı saklı nesne | D4: `duration` / `segments` `None` varsayılanlı; adım 1 testi (anahtar yokken 200 ve `null`); adım 18 `null` çizimi |
| Öneri: adım 19 `calculateConfigForFile` | D4 › kural testi; adım 19 kabul |
| Öneri: adım 21 `security` danışması, TOTP kurulum yolu | Adım 21: `security` danışılır; `HISAR_ENV=local` + yerel Keycloak adresi; `partialImport` ile `otp` kimlik bilgisi, ön deneme |
| Öneri: adım 14 spot ekran görüntüsü | Adım 14 kabul; Doğrulama › görsel doğrulama |
| Anayasa boşluğu: `tests/contracts` kök dosyaları | K16 (öneri test-engineer, ADR-098 eki, D5-3) |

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
| Tasarım kaydı sürüm 1 (dokuz bulgu, dört öneri, anayasa boşluğu) | § "Sürüm 1 → 2"; K16 |
| Tasarım kaydı sürüm 2 (tek şart, üç öneri) | § "Sürüm 2 → 3"; D1; adım 3, 4a, 4e, 5, 21 |
| Tasarım kaydı sürüm 3 (tek şart, bir öneri) ve planner taraması | § "Sürüm 3 → 4"; D1; adım 3, 9 |
| TL kararı K17 "Hepsi onay, tek tur (Önerilen)" (A1 taslağı B1–B3) | § "Sürüm 4 → 5"; D1; D5-3; adım 2, 3 |
| TL kararı K18 "Önerilerle sürüm 6 (Önerilen)" (adım 3 kapanış eksikleri) | § "Sürüm 5 → 6"; D1 › kapanış; İlke › tek istisna; adım 3, 4a–4c, 4e, 5; A1 eki |
| TL kararı K19 "Evet, genel kural (Önerilen)" | A1 eki § 0, § 4; adım 6, 9; Sıra tablosu |
