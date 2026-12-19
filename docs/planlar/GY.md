# GY — Genel sohbet yetenekleri (A1): kod, ham dosya, belge araması, bellek, web, planlama, grafik, sunum; her biri kurum anahtarı

**Durum: sürüm 4 (2026-12-19), TL onaylı ("K4 & K5 için iki önerinde uygundur"), tasarım kapısı bekliyor. Yalnızca adım 9 değişir (kayıt §18 madde 3: kurum sunum
anahtarı).**
- Sürüm 1 (`385f419d`), 2 (`8d0ba0f6`) ve 3 (`5fe9b68e`) TL onaylı. Sürüm 3 tasarım kapısı UYGUN (kayıt §9, §11).
- Aşama 1 (adım 0–7, 5b, 5c) main'de (`f737241e`) ve sunucuda; teslim kapısı UYGUN (kayıt §13–§17), TL kararı §18.
- Aşama 2 (adım 8) sürüm 3 kararıyla kodda. **Sürüm 4'ün commit'i aşama 2'nin teslim kapanışından sonra atılır**:
  adım 8 commit'lerinin `Denetim: … @ 5fe9b68e` satırı, plan dosyası o SHA'dan beri değişmemişse geçer
  (`.github/scripts/tl_approval.py` `_plan_problem`).
- Kayıt: `docs/denetim/2026-12-18-gy.md`.
- Girdi: TL onaylı ürün planı (2026-12-18), A1, K1, K10, güvenlik bölümü; TL isteği 2026-12-19 (adım 9).

### Sürüm farkları

- **1 → 2 → 3:** kayıt §3, §6 bulguları (FK, §2, arama kipi, bellek; kalite seti, eşik, ADR ekleri).
- **3 → 4 (yalnızca adım 9; adım 0–8 aynen):**
  - Yeni kabul 10: kurulum bayrağı açıkken kurum yöneticisi sunum hazırlamayı kurumun **bütün** asistanlarında açar ya
    da kapatır. Yer: var olan kurum kısıtı mekanizması (`presentations_allowed`, WA'nın `web_search_allowed` emsali).
    Göç yok.
  - Bilinen davranış: kod çalıştırmayla .pptx üretimi bu anahtarın kapsamında değil.
  - Adım 9 yeniden bölündü: 9a (değişmedi), yeni 9d (devops, ters vekil), yeni 9e (platform, kurum anahtarı), 9b
    (agent; kurum anahtarını da okur), 9c (frontend; sihirbaz kartı ve Ayarlar anahtarı eklendi).
  - TN17'nin bugünkü karşılığı (grafik = `chart` biçim skill'i, sunum = araç + `presentation` skill'i) adım 9 metnine
    girdi. Göç C aynen.
  - ADR-108'e GY eki ve ADR-037 GY ekine düzeltme (`GY-ekler.md` §7–§8).
  - TL soruları K4 (varsayılan), K5 (izin).

## Sayfa 1 — TL için (sürüm 4: adım 9)

- **TL isteği (2026-12-19, aynen):** "kurum özelinde sunum oluşturma kurum yöneticisi açabilsin."
- **Amaç:** kurulum açıkken her kurum kendi kararını verir; Ayarlar › Sunum şablonları'ndaki tek anahtar kurumun bütün
  asistanlarında (sihirbazdaki "Sunum hazırla" ve genel sohbet dahil) sunumu açar ya da kapatır.
- **Kabul 10:** kurum kapalıyken hiçbir asistan hiçbir kanalda (alt asistan, alt görev, plan adımı dahil) sunum aracını
  almaz; sihirbaz kartı pasif ve notlu, seçim silinmez, açılınca geri gelir. Genel sohbette genel sohbet ve kurum
  anahtarı birlikte gerekir. Kurulum kapalıyken etkisiz. Yalnızca izinli kişi değiştirir, denetimde görünür. Şablon
  ekranı anahtardan bağımsız. **Bilinen davranış:** kod çalıştırması açık asistan ya da genel sohbet kodla .pptx
  üretebilir (sunucuda görüldü, kurum şablonu yok); bunu sunum anahtarı değil kod çalıştırma anahtarı kapatır.
- **Riskli alanlar:** yetki (yeni yazma ucu, K5), kiracı (kurum başına değer), veri (yeni kısıt adı, göç yok), dış API
  (şema aynı, API'deki asistan da kurum kapalıyken sunum almaz), kalite (genel sohbet ölçümü yeniden, kayıt §14
  koşul 7).
- **Kapsam dışı:** kodla .pptx'i engellemek; kişi / grup başına sunum izni; grafik için kurum anahtarı.
- **K4 — Varsayılan açık mı?** Öneri: açık; bugünkü davranış korunur, veri binadan çıkmaz, isteyen kapatır.
  Alternatif: kapalı (web araması gibi); sunum kullanan kurumlarda dağıtımla kesilir.
- **K5 — Kim değiştirir?** Öneri: şablonları yönetme izni olan (varsayılan Sahip ve Yönetici), yeni izin yok.
  Alternatif: yalnızca Sahip (web araması emsali) ya da yeni izin (rol kataloğu değişir).
- **Adım → sahip:** 9a platform (göç C, aynen) · 9d devops (ters vekil) · 9e platform (kurum anahtarı) · 9b agent
  (araç kurulumu, genel tanım) · 9c frontend (panel, sihirbaz, Ayarlar). Teslim: reviewer, auditor, security,
  ai-quality. **Risk:** düşük-orta; mekanizma var (web araması), kapı tek yerde; yeni kısıt anahtarı sunucuda bütün
  uygulama servislerinin yeniden kurulmasını ister.

## Sayfa 1 — sürüm 3 (TL onaylı, aşama 1 main'de; değişmedi)

- **TL isteği (A1):** "Genel sohbet yetenekleri: kod çalıştırma (kalıcı çalışma alanı), ham dosya yükleme, belge
  araması (kurumun bağladığı koleksiyonlar + kullanıcı ACL), kişisel bellek (kullanıcı tercihi), planla-yürüt; her
  biri kurum anahtarı (K1: hepsi varsayılan açık, web araması kapalı). ADR-037 değişikliği."
- **Amaç:** çalışan Sohbet ekranındaki genel asistana Excel yükler, analiz ettirir, kurum belgelerinde arattırır.
  Kurum, her yeteneği Ayarlar'dan ayrı ayrı açar ya da kapatır. Kişisel belleği her çalışan kendisi açar.
- **Kabul:**
  1. Anahtar kapalıyken araç modele verilmez. Dosya ekleme kapalıyken genel sohbete yeni ek gönderilemez; düğme
     görünmez, sunucu reddeder. Konuşmanın **önceki ekleri de** modele ve sandbox'a gitmez. Bu, bugün çalışan metin
     eklerini de kapatır (ADR-038).
  2. Kod ve dosya açıkken genel sohbette Excel yüklenip analiz ettirilir, üretilen dosya indirilir. Aynı konuşmanın
     sonraki iletisinde çalışma alanı korunur.
  3. Belge araması yalnızca kurumun genel sohbete bağladığı koleksiyonlarda ve kullanıcının erişebildiği kadarıyla
     yapılır. Bağlı ya da görünür koleksiyon yoksa araç verilmez.
  4. Web araması yalnızca kurumun web araması ve genel sohbet anahtarı birlikte açıkken çalışır. Panelde sorgunun
     yurt dışındaki hizmete gittiği yazar.
  5. Kişisel bellek genel sohbette her kullanıcı için **kapalı başlar**; kullanıcı Belleğim'den açar.
  6. API anahtarı, görev ve arka plan koşusunda genel asistan bugünkü gibi yalnızca hesap yapar.
  7. Anahtarları ve koleksiyonları yalnızca `studio.assistants.manage` izni olan değiştirir. İzinsiz kullanıcı
     anahtarları görür, bağlı koleksiyonları görmez. Denetim kaydı içeriksizdir; web değişikliği ayrı alanda görünür.
  8. Planlama (PY birleşince) ile grafik ve sunum (SM birleşince) kendi son adımlarında aynı kurallarla bağlanır.
  9. **Kalite (ai-quality, kayıt §5).**
     - Set: `make eval-retrieval r=3 mode=auto`, `general` ve `general_base` profilleriyle; aynı koşuda
       `template/always` referans satırı.
     - Taban: `general_base`, yani bugünkü genel asistan.
     - Eşikler "önerilen varsayılan"dır, ilk sunucu koşusuyla kalibre edilir (tablo Teknik ek › Kalite ölçümü).
     - Ölçüm sunucuda, güçlü modelle, TL koşar, sonda. Yerelde yalnızca `--dry-run`.
     - Eşik geçilmezse geçiş kuralı (A) / (B) işler. İki yol da TL'ye tetik olarak gider.

  **İşletim notu (TL):** ölçüm geçmeden demo ya da müşteri kurumunda genel sohbete koleksiyon bağlanmaz. Kodu
  sunucuya almak engellenmez; belge araması koleksiyon bağlanana kadar etkisizdir (K1).
- **Riskli alanlar:** güvenlik ve yetki (kod çalıştırma ve ham dosya bütün çalışanlara açılıyor; ACL'li belge
  araması; web ile belge birlikte → `security`, koşullar 1–9 plana işlendi). Kiracı (yeni tablo, RLS, FK yok). Veri
  (göç; mevcut kurumlarda açık başlar). Kalite veto alanı (talimat, arama kipi, kaynak koruması → `ai-quality`, bu
  tasarım turunda). Dış API: yok. Anayasa: §2 studio satırına yeni tablo (ek).
- **Kapsam dışı:** planla-yürüt, grafik ve sunum araçlarının kendisi (PY, SM; SM planına dokunulmaz). Yeteneklerin
  gruba göre açılması. Genel asistanın API'den kapatılması. Sandbox ağ çıkışı ve tarayıcı (genel sohbette her zaman
  kapalı). Kişi başına sandbox payı. Yeni kısıt anahtarı.
- **Soru (yeniden sunulur, denetmen bulgu 4):**
  - **K1 — Mevcut kurumlarda açık başlasın mı? (düzeltilmiş bilgiyle)** Sürüm 1'deki "bellek yazımı zaten kullanıcı
    onaylı" bilgisi yanlıştı. Kullanıcı notu araçla ve görünür yazılır; onay kartı yalnızca güvenilmeyen içerik
    görülmüşse gelir. Bu sürümde bellek kullanıcı başına kapalı başlar (kabul 5). Mevcut kurumlarda kendiliğinden
    açılan: kod çalıştırma ve ham dosya. Metin ekleri bugün de açık. Belge araması koleksiyon bağlanana kadar etkisiz,
    web kapalı. security: kabul edilebilir (gVisor, ağsız); bedeli grup kısıtı olmadan bütün çalışanlara açık sandbox
    ve kapasite. Öneri: evet, kurum yöneticilerine duyuru TL'den. Alternatif: göç mevcut kurumlara kapalı satır
    yazar.
- **Adım → sahip:**
  - 0 frontend-engineer: hata iletisi.
  - 1 platform-engineer: göç, ayar, uçlar, olay, bütünlük göstergesi.
  - 2 test-engineer: kiracı tablosu fikstürü.
  - 3 platform-engineer: sohbet çağrısı.
  - 4 agent-engineer: genel tanım ve kullanıcı bellek tercihi.
  - 5 platform-engineer: eski okuma yolunu kaldırma.
  - 5c ai-quality: ölçüm profilleri ve genel sohbet öğeleri (`evals/`).
  - 6 frontend-engineer: taşıma.
  - 7 frontend-engineer: panel, sohbet, Belleğim.
  - 8 planlama, PY'den sonra: platform, agent, frontend.
  - 9 grafik ve sunum, SM'den sonra: platform, agent, frontend.
  - Teslim: reviewer, auditor, security, ai-quality. Ölçüm: TL, sunucuda, sonda.
- **Risk:** orta. Yetenekler bugün asistanlarda çalışan yollarla açılıyor. Kapasite: bir kullanıcı kurumun 4
  sandbox'ını doldurabilir (K3, sunucu ölçümünde izlenir). Talimat kalitesi sondaki ölçümle belli olur.

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Mevcut kurumlar | Düzeltilmiş bilgiyle kabul (kayıt §4 madde 6): kod çalıştırma ve ham dosya mevcut kurumlarda açık; bellek kurum izniyle, kişi başına kapalı; duyuru TL'de. Reddedilen: mevcut kurumlara kapalı satır |
| K2 | PY ile sıra | GY PY'yi beklemez; planlama bağlaması PY'den sonra (adım 8). Reddedilen: bugünkü `write_todos` (çağrı başına ~2 bin jeton) |
| K3 | Sandbox kapasitesi | Kısıtlar aynen; dolunca bugünkü `sandbox_busy`; değerler sondaki sunucu ölçümünde. Reddedilen: kalıcı olmayan alana düşme |
| — | Kabul 1 yorumu | Kalıcı çalışma alanındaki ek TTL'ye kadar kalır (kayıt §18 madde 1): "uygundur bu şekilde kalabilir" |
| K4 | Kurum sunum anahtarının varsayılanı | Açık (öneri; TL 2026-12-19 "K4 & K5 için iki önerinde uygundur") |
| K5 | Kurum sunum anahtarını kim değiştirir | Şablonları yönetme izni olan, varsayılan Sahip ve Yönetici (öneri; TL 2026-12-19) |

**Yöneticinin ara kararları (2026-12-18, TL'ye raporlanır):**
- Modüller arası FK yok.
- §2 satırı ekte.
- Arama kipi ve kaynak koruması gerekçesiyle yeniden seçildi.
- Bellek kullanıcı başına kapalı başlar.
- `plan_mode_allowed` (sürüm 2'de `planning`), `charts` ve `presentations` sütunları kendi son adımlarının göçünde
  eklenir.
- Kabul izinle yazıldı.
- Göç numarası ve göç başını yönetici atar. Paralel aşama için TL kararını kayda yönetici yazar.

**Sürüm 4'ün ara kararları (planlayıcı önerisi; yönetici TL'ye raporlar):**
- Kurum sunum anahtarı **kurumun kararıdır** (`TENANT_DECIDED`, WA emsali): operatör konsolunda yok, `make limit-set`
  reddeder. Operatörün kapısı kurulum bayrağıdır (`PRESENTATIONS_ENABLED`).
- Okuma var olan `/tenants/me` kısıtlarından (`useTenantLimits`); yeni uç yalnızca yazma (`PUT`).
- Kapı tek yerde, araç kurulumunda (`ToolSetup.presentation`); docgen-service'te ikinci kapı yok (çizim ucunu yalnızca
  araç çağırır). security teslimde aksini isterse tetiktir.
- Başka asistanlarda `presentation` skill'i kurum kapalıyken de tanımda kalır. Metni aracın yokluğunu zaten söyler
  (`catalog/skills/presentation/SKILL.md:19`); kurulum bayrağı kapalıykenki bugünkü davranışla aynıdır.

## Teknik ek

### Bugün (ölçüldü, HEAD 362caa91; kod main 0f321a45 ile aynı)

- **Tanım:** `modules/harness/domain/assistant.py:149-182` `GENERAL_ASSISTANT`.
  - `tools=("calculate",)`, `require_sources=False`.
  - Talimatta "Kurumun dokümanlarına erişimin yok" satırı var.
  - `general_assistant(instructions)` yalnızca kurum talimatını ekler.
- **Çözümleme:** `assistant_resolver.py:84-90` `_general`.
  - Gömme ve telefon reddedilir, koleksiyon `()` döner.
  - API anahtarı reddedilmez (`tests/modules/harness/test_agent_runner.py:1218-1230`). Bu yol belgelenmemiş.
  - `caller.needs_org_token` (`caller.py:81-84`) = `is_portal_chat and not background`.
- **Sözleşme:** `studio/contract/assistants.py:116` `AssistantCatalog.general -> tuple[bool, str]`.
  `GeneralAssistantLookup.get -> GeneralAssistantSettings` (`records.py:270`). Okuyanlar: conversations
  (`chat_calls.py:154`) ve platform (`services/tenant.py:31`, yalnızca `enabled`).
- **Sohbet:**
  - `chat_calls.py:151-157` `groups=()` ile çağırır.
  - `conversations.py:91,110`: genel dala `workspace` geçmez.
  - `conversations.py:174-177`: `_prepare` konuşmanın önceki eklerini (`existing`) her iletide modele geri koyar.
- **Araç kurulumu:** `tool_setup.py`.
  - `:83` `code_tools_allowed`.
  - `:97-101` ham ek yalnızca portal sohbetinde.
  - `:107-113` kalıcı alan yalnızca kökte.
  - `:115` ağ alanları yalnızca `code_network` ile.
  - `:148-159` web araması dört koşul ister (`Limit.WEB_SEARCH_ALLOWED` varsayılan 0).
  - WA main'de (`claude/wa` HEAD'in atası).
- **Arama kipi** (`studio/contract/definition.py:54-58`, `harness/services/retrieval_router.py:84-86`,
  docs/07:115-131):
  - `always`: her ilk turda ön arama (selamda bile).
  - `routed`: her ilk turda ek bir yönlendirici model çağrısı (3 jeton, düşünme kipinin kapalı olmasına bağlı);
    gerekirse ön arama.
  - `auto`: ön arama yok, model araçla karar verir.
  - Kaynak koruması (`require_sources`) cevabı sabit "bulunamadı" ile değiştirir.
- **Bellek** (`long_memory.py:237-262`, `services/memory.py:80-89`, `adapters/pg_memory.py:59-68`,
  `GET/PUT /memory/settings` `MEMORY_PERSONAL`):
  - Kullanıcı tercihi tek kayıtta `{"off": bool}`; kayıt yoksa bellek açıktır.
  - `set_off` değeri bütünüyle yazar.
  - Kullanıcı notu araçla ve görünür yazılır. Onay kartı yalnızca güvenilmeyen içerik görülmüşse gelir (`write_gate`).
    Asistan notu her zaman kartla yazılır.
  - ADR-084 "Varsayılan kapalı" diyor.
  - Ad alanı (kullanıcı, asistan kısa adı).
- **Ek yükleme:** `general_chat.py:42-52`; `raw=true` hedefe bakmaz (`attachments.py:42-55`). Ön yüzde
  `chat-home.tsx:241` `rawUpload={!!current?.code_exec}`, genel hedefte false.
- **Kurum ayarı:** göç `0028` `tenant_general_assistant`, RLS + FORCE, sahibi studio (ANAYASA §2:88).
  - Uçlar: `tenant_settings.py:38-51`, `GeneralAssistantOut(**settings.__dict__)` deseni (`:42`).
  - İzinler: `access_map.py:247-248`. "Asistan tasarımcısı" rolü de `ASSISTANTS_MANAGE` taşır
    (`platform/domain/default_roles.py:29-31`).
- **Modüller arası bağ:**
  - Göç `0048_drop_cross_module_fks.py` modüller arası FK'ları kaldırdı (ADR-060). `assistant_collections` bugün
    FK'sızdır. docs/02:277 bunu hâlâ FK'lı gösteriyor (eski bilgi).
  - Temizlik `studio/workflows/events.py::_unlink` (DBOS adı `studio.on_collection_deleted`) ile yapılır.
  - Yetim bağ göstergesi `apps/portal_api/views/integrity_service.py` `REFERENCES` +
    `StudioUnit.assistants.reference_ids`.
  - Alarm `infra/observability/prometheus/rules/services.yml:198` etikete bağlı değil
    (`max by (reference) … > 0`). `rules_test.yml:533-535` açık serilerle çalışıyor; yeni etiket kuralı da testi de
    değiştirmez (ölçüldü).
- **Koleksiyon doğrulaması:** `studio/services/checks.py::require_collections` (404 `collection_not_found`, kiracı
  işleminde knowledge koleksiyon okumasıyla). knowledge `require_active` (409 `collection_archived`).
  `Library.visible_collections`: `None` → görebildiği hepsi, `()` → hiçbiri (`pg_library.py:72-77`).
- **Kiracı tablosu güvencesi ve roller:**
  - `tests/fixtures/db.py:23` `TENANT_TABLES` ve tohum (`:166`) test-engineer'ın.
  - Göç `0120` deseni: RLS, FORCE, `WITH CHECK`, `REVOKE ALL … FROM hisar_app`, gerekli `GRANT`; `0119` `hisar_ro`
    REVOKE.
  - `scripts/db_roles.py` tablo sahipliğini §2'den okur (`tests/test_modules.py:19,93-94`). Yeni tabloya
    `hisar_m_studio` yetkisi dağıtımda `make db-module-roles` ile gelir; `db-roles.toml` değişmez (süreç → modül
    eşlemesi aynı).
- **Kapasite:** `sandbox_concurrency = 4`, `sandbox_workspaces_per_tenant = 20`, `sandbox_workspace_ttl_min = 1440`.
- **Koleksiyon seçici:** `CollectionPicker`'ın tüketicileri `fork-dialog.tsx` ve `wizard/step-basics.tsx`.
  `useCollectionChoices` `features/assistants/hooks/use-assistants.ts:48`. Açıklama metni (`collection-picker.tsx:10-11`)
  API'ye göre yazılmış.

### Bugün — adım 9 (sürüm 4; ölçüldü, `claude/gy` HEAD 64c5472a = main f737241e + kayıt)

- **Sunum aracının verilmesi, tek yer:** `harness/services/tool_setup.py:168-179` `ToolSetup.presentation` (senkron).
  Koşullar: kurulumda docgen bağlı (`self._presentation`), tanımda `create_presentation`, teslim kanalı var
  (`saver` `:181`: portal, önizleme, API, gömme; değerlendirme, görev, ses yok). Kurum kısıtı okunmuyor.
  - Tek çağıran `run_prepare.py:90`. Kök, alt asistan, alt görev ve plan adımı aynı yoldan geçer.
  - Kurulum: agent-service ve runs-worker `presentations_enabled` (`apps/agent_service/config.py:46`),
    `wiring/infra.py:131` `build_presentation` (bayrak, adres, belirteç, kasa imzası; biri yoksa None).
  - Portal: `apps/shared/config.py:79`, `/auth/me` `features.presentations` (`portal_api/dependencies.py:164`).
- **Alt görev:** `harness/domain/subtask.py:22` `READ_SCOPE` (`code` yok), `:44` `calculate` ve `create_presentation`
  yalnızca `code` kapsamıyla. `catalog/skills/presentation/SKILL.md`: `allowed-tools: create_presentation`,
  `tool-scope: documents code`, `:19` "Araç yoksa … üretemediğini söyle". `catalog/skills/chart`: `kind: format`
  (talimata her zaman eklenir).
- **Genel tanım:** `assistant_resolver.py:84-103` `_general`. Web emsali `:102`: genel sohbet anahtarı ∧
  `Limit.WEB_SEARCH_ALLOWED`. Platform skill'leri `available_skills` (`:165-168`).
- **Kurum kararı mekanizması (WA emsali):**
  - `hisar_core/limits/catalog.py`: `WEB_SEARCH_ALLOWED` (`:137`), `FLAGS` (`:259`), `TENANT_DECIDED` (`:264`),
    `BOUNDS` (0, 1) (`:309`).
  - `hisar_core/limits/service.py:37-63` `LimitsService.change(within_bounds=True)`: bayrak 0 / 1, aralık; kayıt
    `pg_store.py:45` `limit.changed` (denetim). `TENANT_DECIDED` anahtarını operatör değiştiremez (`:81-83`).
  - harness `web_search_settings.py` + `task_limits.py:82` `_editable` → `actor.require(Perm.TASK_LIMITS)` (yalnızca
    Sahip, `permissions.py` `_O`). Uç `/tenants/me/web-search` (`access_map.py:280-281`).
  - Operatör konsolu `platform/domain/limits_admin.py:59`: kurumun kararı olan anahtar hiçbir grupta değil.
- **docgen:** `apps/portal_api/wiring/docgen.py:42-50` `PgDocgenUnit` zaten `LimitsService` taşıyor (yalnızca
  `effective_limits`). Şablon uçları `/presentation-templates` (`access_map.py:183-189`, `Perm.DOCGEN_TEMPLATES_MANAGE`,
  varsayılan `_A` = Sahip + Yönetici, `permissions.py:174`). "Yönetici" rol etiketi `frontend/src/lib/roles.ts:15`.
- **Okuma:** `GET /tenants/me` (`access_map.py:251`, her üye) kurumun etkin kısıtlarının tamamını döner
  (`TenantLimitsOut`, ek alanlar). Ön yüz `useTenantLimits` (`lib/tenant-limits/hooks.ts:8`), yüklenene kadar
  `defaults.ts`.
- **Ön yüz:**
  - Sihirbaz `features/assistants/components/wizard/presentation-card.tsx`: `installed` (`features.presentations`)
    kapalıyken kart pasif, seçiliyse kapatılabilir. Prop zinciri: `step-capabilities.tsx:188`,
    `assistant-wizard.tsx:81,323`, `routes/_app/assistants/new.tsx:71`, `-assistant/assistant-page.tsx:106`.
  - Ayarlar › Kurum `routes/_app/-settings/settings-page.tsx:280-284` → `PresentationTemplatesPanel` (yalnızca
    `docgen.templates.manage` izniyle görünür).
  - Kısıt etiketi `lib/limits/labels.ts:143` (`web_search_allowed`), `labels.test.ts:99-105`.
  - Skill düzenleyici kapsam etiketi `features/skills/components/skill-editor/fields-parts.tsx:24` `code`: "Kod
    çalıştırma ve dosya üretimi"; alt görevde sunum aracı bu kapsamla gelir. Etiket kurum anahtarına bağlı değil.
- **Ters vekil:** `infra/traefik/dynamic.yml:63-70` `/api/tenants/me/*` tam yollar;
  `backend/tests/test_proxy_allowlist.py:34-46` her uygulama yolunun listede olmasını ister (yolun önceden eklenmesi
  testi kırmaz). Aşama 1'de bu tüketici etki haritasından kaçmıştı (kayıt §16, ccff939c).
- **Kodla .pptx:** sandbox imajında python-pptx yok (`infra/sandbox/requirements.in`: numpy, pandas, openpyxl,
  xlsxwriter, matplotlib, reportlab, python-docx). Sunucudaki .pptx standart kütüphaneyle (zip + XML) yazılmış olmalı;
  kod çalıştırmanın beklenen sonucu (ADR-042). `CODE_ENVIRONMENT` (`tool_setup.py:52-56`) dosya üretimini açıkça ister.
- **Kısıt tüketicileri:** `infra/limits.toml` ↔ `Limit` birebir (`tests/core/test_limits_defaults.py:75`); evals
  `limits.toml`'u okur (`test_eval_patterns.py:202`, `test_eval_compaction.py:14`).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kod çalıştırma | `code_tools` + `code_exec` + `WorkspaceSpec` (ADR-042, ADR-053) | Var olan yol. `code_network` ve `browser` genel tanımda sabit kapalı (koşul 3). |
| Ham dosya | `upload_for_sandbox` + `raw=true` | Var olan uç. Kapalı anahtarda yeni ve önceki ekler genel hedefte modele ve sandbox'a gitmez (koşul 4). |
| Belge araması | `visible_collections` + `_assistant_groups` + üç belge aracı | Var olan yol, asistanla aynı ACL kuralı. |
| Arama kipi (kalite veto, ai-quality bu turda) | `always`, `routed`, `auto` (yukarıdaki doğru tanımlarla) | **`auto`.** Genel sohbet iletilerinin çoğu belge istemez: `always` her ilk turda arar (RM'nin "merhaba" dersi), `routed` her ilk turda bir ek model çağrısı (gidiş-dönüş) ekler ve düşünme kipinin kapalı olmasına bağlıdır. `auto` ek çağrı yapmaz; araç açıklaması zaten "kuruma özgü bilgi gerektiren her soruda" der. Bilinen bedeli: model aramadan cevap verebilir (docs/07 14B notu). Karşılığı talimat: "kuruma özgü bilgi sorulursa önce ara, bulamazsan söyle, uydurma." Ek gerekçe (ai-quality, §5): `require_sources=True` olsaydı, akışta tutma kuralı aramasız bütün genel cevapları tek parça yapardı. Ölçüm: adım 5c'nin profilleri, kabul 9. Eşik geçilmezse geçiş kuralı (A) / (B) (Teknik ek › Kalite ölçümü). Kip ya da kaynak koruması değişirse bu, §6 seçiminin değişmesidir: TL'ye tetik olarak gider ve ADR-037 ekinin geri dönüş koşulu uygulanır. |
| Kaynak koruması | `require_sources=True`; `False` | **`False` kalır.** Koruma, belgesiz cevabı sabit "bulunamadı" ile değiştirir. Genel sohbette genel bilgiyle cevap meşru (yazma, çeviri, özet). Belge iddiası `[n]` ile yazılır, kaynaksız `[n]` portalda gösterilmez (docs/07). Uydurma riski talimatla ve ölçümle karşılanır. |
| Koleksiyon bağı | `uuid[]`; JSONB; ayrı tablo, **FK'sız**, `_unlink` + PUT doğrulaması + gösterge (§2, ADR-060) | Ayrı tablo. Yalnızca `tenants` FK'sı. Silinen koleksiyonu `_unlink` temizler, yetim bağ `hisar_dangling_references`'ta görünür. |
| Anahtarlar | limits.toml; JSONB; boolean sütun | Sütun: tipli, studio ürün ayarı. Her sütun onu okuyan adımın göçüyle eklenir (öneri 2). |
| Kişisel bellek | Kurum anahtarı varsayılan kapalı; kullanıcı tercihine yeni alan; yeni tablo | Kurum anahtarı izin verir (varsayılan açık). Kullanıcının genel sohbet bellek tercihi, var olan tercih kaydında yeni bir alan olur (`{"off", "general_chat"}`). Varsayılanı kapalıdır, aynı uçtan değişir. Yeni tablo ya da uç yok. Yazma öbür alanı korur. |
| Web araması | `WebSearchTool` + `WEB_SEARCH_ALLOWED` | Var olan yol; iki anahtar. |
| Planlama / grafik / sunum | PY plan kipi; SM araçları | Kendi son adımlarında bağlanır (8, 9). Adım 9'un bugünkü karşılığı (TN17): grafik → `chart` biçim skill'i (tanımın `skills` alanı), sunum → `create_presentation` + `presentation` skill'i; bağlama resolver'ın platform skill'leriyle. Yeni studio sözleşmesi ya da SM koduna dokunma gerekmez. |
| **Kurum sunum anahtarının yeri (sürüm 4)** | (1) kurum kısıtı bayrağı, `infra/limits.toml` + `Limit` + `TENANT_DECIDED` (WA `web_search_allowed` emsali); (2) `tenant_general_assistant` gibi studio sütunu; (3) docgen'de yeni kurum ayarı tablosu; (4) `presentation_templates` satırına alan | **(1).** Kurumun bütün asistanlarını kapsayan tek bayrak; mekanizma hazır: değer kurum kısıt satırında, `LimitsService.change(within_bounds=True)` 0 / 1 ve aralık denetimi, `limit.changed` denetimi, operatör yolu kapalı, `/tenants/me` okuması, `make up-app` dağıtımı. Göç yok. (2) genel asistana özgü ayar tablosudur, bütün asistanları kapsamaz. (3) aynı iş için göç, RLS, depo ve uç: ikinci mekanizma. (4) şablon satırı kurum ayarı değildir (şablonsuz kurum Hisar şablonunu kullanır). ADR-037 GY ekinin "anahtarlar için limits.toml reddedildi" maddesi genel sohbetin yetenek sütunları içindir; kurum genelindeki tek bayrakta WA emsali geçerli. |
| Ayarın servisi ve izni | harness `WebSearchSettingsService` + `TaskLimitsService` (`Perm.TASK_LIMITS` sabit, yalnızca Sahip); docgen'de ince servis (`PgDocgenUnit`'in var olan `LimitsService`'i) | **docgen ince servis.** Sunum docgen'in alanıdır (ANAYASA §2); `TaskLimitsService` harness içi servis, docgen içe aktaramaz (B2) ve izni sabit Sahip. Paylaşılan parça `hisar_core.limits.LimitsService` zaten `PgDocgenUnit`'te; ikinci kopya yok. İzin K5. |
| Ayarın okunması | WA gibi ayrı `GET`; `/tenants/me` kısıtları + `useTenantLimits` | **`/tenants/me`.** Her üyeye kurumun etkin kısıtlarını zaten veriyor; sihirbaz, genel sohbet paneli ve Ayarlar aynı hook'la okur. Yeni uç yalnızca yazma (`PUT /tenants/me/presentations`). Düzenleme hakkı ön yüzde `can(me, "docgen.templates.manage")`. |
| Kapının yeri | Araç kurulumu (`ToolSetup.presentation`); ayrıca docgen-service çizim ucu; resolver | **Araç kurulumu, tek yer.** Kök, alt asistan, alt görev ve plan adımı aynı çağrıdan geçer (`run_prepare.py:90`); web aramasının kurum denetimi de orada (`ToolSetup.web_search`). Genel sohbet resolver'da ayrıca birleşir (web emsali), ama karar araç kurulumunda yine verilir. docgen-service'i yalnızca araç çağırır. |
| Kodla .pptx | Sandbox'ta dosya türü engeli; talimata yasak satırı; bilinen davranış | **Bilinen davranış.** Kod çalıştırma dosya üretmek içindir (ADR-042); türe göre engel yama olur (§1.1) ve TL isteği değildir. Kapatan kod çalıştırma anahtarıdır. |
| Panelde koleksiyon seçimi | `CollectionPicker` | `components/shared`'e davranışsız taşınır. Açıklama metni çağırandan gelir. |
| Ayar formu | `useState`; react-hook-form + zod | react-hook-form + zod (veri girişi formu). |

Yeni kütüphane ya da servis yok. Sürüm 4'te bir yeni kısıt anahtarı (`presentations_allowed`, bayrak). Model rolü
`strong`.

**Yama şüphesi:** yok.

### Modül, sözleşme ve şema taslağı (alan düzeyi)

- **Göç A (adım 1, studio; numara ve göç başı yönetici atar, `down_revision` commit anında güncel başa):**
  - `tenant_general_assistant`'a `code_exec`, `file_upload`, `documents`, `user_memory`: `boolean NOT NULL DEFAULT
    true`; `web_search`: `boolean NOT NULL DEFAULT false`.
  - Yeni tablo `general_assistant_collections (tenant_id, collection_id)`: PK ikisi, **yalnızca** FK `tenants`
    CASCADE; RLS, FORCE, `USING` + `WITH CHECK`. `REVOKE ALL … FROM hisar_app, hisar_ro`, ardından `hisar_app`'e
    `SELECT, INSERT, DELETE` (0120 deseni).
  - Downgrade sütunları ve tabloyu düşürür.
  - Varsayılan iki yerde (dataclass ve sütun DEFAULT); eşitliklerini test denetler.
- **Göç B (adım 8):** `plan_mode_allowed boolean NOT NULL DEFAULT true`. Kurumun izni olduğu ad, PY'nin `PlanMode`
  tanım alanından ve kaldırılan `planning` alanından ayrışsın diye böyle seçildi. Açık → PY'nin "Gerektiğinde" kipi.
- **Göç C (adım 9a):** `charts`, `presentations` `boolean NOT NULL DEFAULT true` (aynı biçimde; zincir C → B).
- **Kurum sunum anahtarı (adım 9e, sürüm 4; göç yok):**
  - Kısıt `presentations_allowed` (kapsam: kurum): `Limit`'te ve `infra/limits.toml`'da; `FLAGS`, `BOUNDS` (0, 1),
    `TENANT_DECIDED`. Önerilen varsayılan K4 (öneri 1). docs/11 satırı.
  - docgen servisi: yazma `docgen.templates.manage` (K5) ister; `within_bounds=True` ile yazar, kayıt `limit.changed`
    (kurum izli, gerekçe isteğe bağlı, varsayılan "kurum ayarı"). `DocgenUnit` portuna kısıt yazma eklenir (ekleme).
  - Uç `PUT /tenants/me/presentations` (portal, dış değil): giriş `{allowed: bool, reason?: str}`, çıkış
    `{allowed: bool}`. Yeni şema, var olan şemaya alan eklenmez. İzinsiz 403 `forbidden`. `access_map.py`'ye bir
    satır. Yeni hata kodu yok.
  - Okuma `GET /tenants/me` `limits.presentations_allowed` (ek alan; `TenantLimitsOut` değişmez).
- **Araç kurulumu (adım 9b):** `ToolSetup.presentation` kurulum ∧ tanım ∧ teslim kanalı koşullarına kurum kısıtını
  ekler (tek çağıran `run_prepare.py:90`). Kapalıyken içeriksiz bilgi logu (web emsali `agent.web_search_off`).
- **Genel portal tanımı (adım 9b):** `charts` açıksa `chart` biçim skill'i; `presentations` ∧ kurum kısıtı açıksa
  `create_presentation` ve `presentation` skill'i; genel sohbet ya da kurum sunumu kapalıysa ne araç ne skill. Portal
  dışı genel tanım değişmez (koşul 2).
- **studio sözleşmesi:**
  - `GeneralAssistantSettings`'e anahtarlar eklenir (ekleme). Anahtar adları tek yerde, sözleşmedeki `StrEnum`'da.
  - **Koleksiyon kimlikleri bu kayıtta değil**, `__dict__` deseni üyeye sızdırmasın (TN1).
  - Yeni `AssistantCatalog.general_settings(tenant)` ayarı ve bağlı kimlikleri ayrı bir kayıtta döner. Eski
    `general()` adım 5'te kalkar.
  - Depoda bağ okuma, yazma ve `reference_ids` benzeri gösterge okuması.
- **Portal uçları (dış değil):**
  - `GET /tenants/me/general-assistant` (`CHAT_USE`) anahtarları açık alan listesiyle döner, `collection_ids` yok.
    Yeni çıkış alanları varsayılan değersiz `bool | None = None`. Daraltılmayacak, çünkü tek tüketici ön yüz ve `None`
    kod varsayılanıyla okunur.
  - `PUT` anahtarları isteğe bağlı alır (`None` = değişmez).
  - `GET` ve `PUT /tenants/me/general-assistant/collections` (`ASSISTANTS_MANAGE`): aynı işlemde `require_collections`
    (404 `collection_not_found`, başka kurumun kimliği de böyle) ve her biri için `require_active` (409);
    `clean_collection_ids` sınırı. `access_map.py`'ye iki satır.
- **Denetim:** `general_assistant.changed` ayrıntısında anahtar durumları ayrı alanlarda (web ayrıca görünür) ve
  koleksiyon sayısı bulunur. Talimat metni ve koleksiyon adı yazılmaz.
- **Bütünlük göstergesi:** `REFERENCES`'a `general_assistant_collections.collection` eklenir (bağlı kimlikler −
  kurumun koleksiyonları).
- **Yeni hata kodu `general_attachments_disabled` 403:**
  - Genel hedefte dosya ekleme kapalıyken `attachment_ids` gönderildi.
  - Karar ek aranmadan önce, yalnızca kurumun anahtarına bakarak verilir (koşul 9; kaynak varlığı sızmaz).
  - docs/03 ve `errors.ts`'e eklenir.
- **conversations:**
  - `ChatCalls.general` `documents` açıksa gruplar `_assistant_groups(actor, bağlı koleksiyonlar)` olur, kapalıysa
    `()`.
  - `ask_general` ve `stream_general` `workspace` alır.
  - Dosya ekleme kapalıyken `_prepare` genel hedefte yeni eki reddeder, önceki ekleri (`existing`) modele vermez.
    Ekler silinmez, anahtar açılınca geri gelir.
- **harness:**
  - Ayrı fonksiyon (bayrak parametresi yok, TN2): bugünkü `GENERAL_ASSISTANT` ve portal için yeni
    `portal_general_assistant(settings, collections)`.
  - Portal kararı yalnızca anahtarın amacından okunur, `caller.needs_org_token` (koşul 2); gövdeden ya da
    metadata'dan okunmaz.
  - Portal tanımı:
    - araçlar: `calculate`; `documents` açık ve görünür koleksiyon varsa üç belge aracı; `web_search` açıksa web aracı;
    - `code_exec` ve `user_memory` anahtardan; `code_network=False` ve `browser=False` sabit;
    - `retrieval_mode=auto`, `require_sources=False`;
    - talimat bölümleri yeteneğe göre.
  - `_general`: `documents` kapalıysa bağ ne olursa olsun `()`. Bağ boşsa `visible_collections`'a `None` değil `()`
    geçer.
- **harness bellek tercihi:**
  - `GET/PUT /memory/settings`'e `general_chat: bool | None = None` eklenir (portal, `MEMORY_PERSONAL`).
  - Kayıt yoksa ya da alan yoksa kapalıdır.
  - `open_memory` genel asistanda kullanıcı notunu yalnızca kurum anahtarı açık, tercih `general_chat` doğru ve `off`
    yanlışken açar.
  - Öteki asistanlarda davranış değişmez.

### Çok kiracılık ve güvenlik (security koşulları 1–9)

| Koşul | Plandaki karşılığı | Test |
|---|---|---|
| 1 FK yok | Yalnızca `tenants` FK'sı; PUT doğrulaması; `_unlink`; okuma `visible_collections`; gösterge | Başka kurumun koleksiyon kimliği PUT'ta 404; başka kurum aynı kimliği okuyamaz; silinen koleksiyon olayla kalkar; gösterge sayar |
| 2 Portal kararı | `caller.needs_org_token` | API anahtarı, görev, runs-worker, önizleme → yalnızca `calculate` |
| 3 Ağ ve tarayıcı kapalı | Genel tanımda sabit | Bütün anahtarlar açıkken sandbox'a giden alan adı listesi boş, tarayıcı aracı yok |
| 4 Eski ekler | `_prepare` genel hedefte, kapalıyken `existing` vermez | Kırmızı örnekle: önceki ek ne metin ne `input/` olarak gider |
| 5 Uyarı ve denetim | Panelde web notu; belge ya da dosya açıksa "belge içeriği sorguya girebilir" uyarısı; denetimde `web_search` ayrı alan | Vitest (uyarı), API (denetim ayrıntısı) |
| 6 İçeriksiz denetim | Yalnızca anahtar durumu ve sayı | Talimat metni ve koleksiyon adı ayrıntıda yok |
| 7 Kiracı korumaları | RLS, FORCE, WITH CHECK; `TENANT_TABLES` + tohum (adım 2); docs/02 | `test_rls` parametreleri, iki kiracılı API testi |
| 8 İzinler | `ASSISTANTS_MANAGE` / `CHAT_USE`; `access_map` | Koleksiyon GET izinsize 403, PUT izinle; kabul 7 izinle (rol adıyla değil) |
| 9 Hata sızdırmaz | Anahtar kararı ek aranmadan önce | Başkasının ek kimliğiyle de aynı 403 |

**Adım 9 (sürüm 4) — security'nin bakacağı noktalar:**

| Konu | Plandaki karşılığı | Test |
|---|---|---|
| S1 Kapı tek yerde, her kanalda | `ToolSetup.presentation` kurum kısıtını okur; kök, alt asistan, alt görev, plan adımı aynı çağrı | Kurum kapalı × kanal (portal, önizleme, API, gömme) × derinlik (kök, alt asistan, alt görev) → araç yok; kırmızı örnek bugünkü kodda (kurum kapalıyken araç veriliyor) |
| S2 Kurulum üst kapı | Kurulum kapalıyken (`build_presentation` None) kurum açık olsa da araç yok | Birleşim tablosu (kurulum × kurum × tanım) |
| S3 Yetki | Yazma yalnızca K5 izniyle; izin kontrolü servis başında; rol adıyla karar yok (§7.18) | İzinsiz 403; izinliyle 200; `access_map` testi |
| S4 Kiracı | Değer kurum kısıt satırında (var olan depo, kiracı kapsamı) | A kurumunun değişikliği B'nin aracını değiştirmez (iki kiracılı API + araç kurulumu) |
| S5 Operatör yolu | `TENANT_DECIDED`: konsolda yok, `make limit-set` / `limit-reset` reddeder | `test_limits_service.py` ve `test_ops_api.py` WA deseni |
| S6 Denetim | `limit.changed` kurum izli, eski → yeni; içerik yok | API testi denetim satırı |
| S7 TN16 / TN17 (kayıt §11, §13) | Genel alt adım `code` kapsamını almaz; `presentation` skill'li alt adım `create_presentation`'ı yalnızca kökte araç varken alır; kurum kapalıyken skill'li alt adımda da yok | Kesin küme testleri; `READ_SCOPE` / `narrowed` değişirse tetik |

Değişmeyen bilinen durumlar (TL'ye görünür):
- `raw=true` yüklemesi kapalı anahtarda da 24 saat saklanır; ama modele ya da sandbox'a gitmez.
- Kişi başına sandbox payı yoktur (K3).
- Mevcut kurumlara duyuru TL'dedir (K1).
- Kalıcı çalışma alanındaki ek TTL'ye kadar kalır (TL kararı, kayıt §18 madde 1; docs/07 bilinen davranış).
- **Kodla .pptx (sürüm 4):** kod çalıştırması açık asistan ve genel sohbet, sunum anahtarı (kurulum, kurum ya da
  genel sohbet) kapalıyken de sandbox'ta kodla .pptx üretebilir; kurum şablonu kullanılmaz. Sunum anahtarı yalnızca
  sunum motorunu (`create_presentation`) kapsar; kapatan kod çalıştırma anahtarıdır (genel sohbette `code_exec`,
  asistanda kod çalıştırma). docs/07 ve ADR-108 GY ekinde yazılır.
- Kurum kapalıyken asistanın "Sunum hazırla" seçimi ve `presentation` skill'i tanımda kalır; skill metni aracın
  yokluğunu söyler (kurulum kapalıykenki bugünkü davranış).

**Dağıtım notu:** sunucuda göçten sonra `make db-module-roles` koşulur (yeni tablo için `hisar_m_studio` yetkisi).
Adım 9: yeni kısıt anahtarı (`presentations_allowed`) bütün uygulama servislerinin yeniden kurulmasını ister
(`make up-app`; sunucuda `update.sh`). Ters vekil izin listesi (9d) aynı güncellemede gelir.

### Dış API

`/v1` yolunda `assistant:general-assistant` bugünkü tanımı alır (koşul 2). Dış şema, hata kodu ve durum değişmez.
`public-api-engineer` gerekmez. Yeni hata kodu yalnızca portal ucunda.

Adım 9 (sürüm 4): dış şema, hata kodu ve HTTP durumu değişmez. Davranış: kurum sunumu kapattıysa `/v1` ve gömülü
pencerede çalışan asistan da sunum aracını almaz (cevap metin olur, dosya yok). docs/03'ün dış bölümlerinde sunum
anılmıyor (ölçüldü: `grep -n -i "sunum\|presentation" docs/03-api-sozlesmesi.md` yalnızca portal bölümü 927-969).
`public-api-engineer` gerekmez; riskli alan olarak sayfa 1'de işaretli, teslimde bakmak isterse aynı kapıda.

### Etki haritası (§10, ADR-102 madde 4)

| Tüketici | Etki | Adım |
|---|---|---|
| `AssistantCatalog.general` → `assistant_resolver._general` | Yeni yöntem (1), geçiş (4), kaldırma (5) | 1, 4, 5 |
| Bu yöntemin sahteleri: `tests/contracts/studio/fakes/assistant_catalog.py:79`, `tests/agent_service/api/test_chat_api.py:167`, `tests/modules/harness/test_agent_runner.py:169`, `test_phone_caller.py`, `test_tool_results.py`; `tests/contracts/studio/test_assistant_catalog.py` | Yeni yöntem sahteye 1'de (studio sahtesi) ve 4'te (harness sahteleri) eklenir. Ölü `general` sahteleri adım 5'te platform-engineer siler; harness testlerindekiler için yönetici agent-engineer'a 5b verir | 1, 4, 5 |
| `GeneralAssistantSettings` → `pg_general_assistant.py`, `services/settings.py`, `tests/contracts/studio/fakes/general_assistant.py`, `tests/contracts/world.py:215`, `tests/db/test_general_assistant.py:21-30`, `tests/contracts/studio/test_assistant_records.py:80-93`, `platform/services/tenant.py:31` (değişmez) | Alan ekleme | 1 |
| `tenant_settings.py:42` `__dict__` deseni | Açık alan listesi; izinsiz GET'te koleksiyon yok (TN1, test) | 1 |
| `integrity_service.py` `REFERENCES` / `count`; studio `reference_ids` | Yeni bağ | 1 |
| `infra/observability/prometheus/{rules/services.yml,tests/rules_test.yml}`, Grafana panosu | Etiketten bağımsız; değişmez (ölçüldü) | — |
| `tests/fixtures/db.py` `TENANT_TABLES` + tohum; `tests/db/test_rls.py` | Yeni tablo | 2 |
| `studio/workflows/events.py::_unlink` | Yeni tabloyu da siler (DBOS adı aynı) | 1 |
| `ChatCalls.general`, `ask_general/stream_general`, `_prepare` → `conversations.py:91,110,174-177`; `tests/contracts/conversations/test_chat.py`, `tests/portal_api/api/test_general_chat_api.py` | Gruplar, çalışma alanı, ek reddi ve eski ekler | 3 |
| `GENERAL_ASSISTANT`, `general_assistant()` → resolver; harness testleri; docs/07:186-189 | Portal tanımı ayrı fonksiyon | 4 |
| `open_memory`, `services/memory.py`, `pg_memory.set_off`, `api/harness/memory.py`; `tests/modules/harness` bellek testleri, `features/memory` | Tercihe yeni alan, yazma öbür alanı korur | 4, 7 |
| `GeneralAssistantOut/In`, `MemorySettingsOut/In` → `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya), `features/tenant/*`, `features/memory/*`; `tests/test_openapi_contract.py` | `?:` alanlar | 1, 4, 7 |
| `CollectionPicker`, `useCollectionChoices` → `fork-dialog.tsx`, `wizard/step-basics.tsx` | İçe aktarma yolu | 6 |
| `chat-home.tsx:241`, ek düğmesi; `routes/_app/chat.tsx` | Genel hedefte anahtardan | 7 |
| docs/02:277 (`assistant_collections` eski FK) | Düzeltilir (öneri 3) | 1 |
| `frontend/e2e/{analytics,runs}.spec.ts` | Değişmez; E2E yalnızca TL isterse | — |
| `evals/engine_bench.py:105` sahte `general` | `general_settings`'e geçer; adım 5'in `git grep` bitiş ölçütü deponun tamamında | 5c |
| `evals/patterns/scenarios_retrieval.yaml`, `evals/retrieval_scoring.py` (`accept`), `make eval-retrieval` (`infra/Makefile:219`) | `general`, `general_base` profilleri, yaklaşık 10 `chat` öğesi, eşikler | 5c |
| `backend/tests/test_evals_import.py`, ruff `../evals` | Hedefli koşu | 5c |
| OS genel sohbet seti (OS adım 1 aynı dosyaya dokunur: `engine_bench.py`) | GY'nin kalite ölçümü OS'de değil, 5c'de; sırayı yönetici verir | 5c |

**Adım 9 (sürüm 4; HEAD 64c5472a'da ölçüldü, uygulamada güncel HEAD'de yeniden ölçülür):**

| Tüketici | Etki | Adım |
|---|---|---|
| Göç C: `GeneralAssistantSettings` tüketicileri (göç A satırıyla aynı liste), `GeneralAssistantOut/In`, docs/02, docs/03, `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya) | Alan ekleme, `bool \| None = None` (daraltılmayacak, göç A gerekçesi) | 9a |
| `infra/traefik/dynamic.yml` portal-api izin listesi, `infra/traefik/check-routes.sh`; `backend/tests/test_proxy_allowlist.py` | `Path(/api/tenants/me/presentations)` uçtan önce | 9d |
| `hisar_core/limits/catalog.py` (`Limit`, `FLAGS`, `BOUNDS`, `TENANT_DECIDED`); `infra/limits.toml` (bağlı dosya, sahip devops danışılan); `tests/core/test_limits_defaults.py`, `tests/core/test_limits_service.py` | Yeni bayrak, kurumun kararı | 9e |
| Operatör konsolu `platform/domain/limits_admin.py:59` yorumu; `tests/portal_api/api/test_ops_api.py` (WA deseni `:566-569`) | Anahtar konsolda yok, operatör yazamaz | 9e |
| docgen: `ports.py` `DocgenUnit` (kısıt yazma, ekleme), yeni ayar servisi, `apps/portal_api/wiring/docgen.py` `PgDocgenUnit`, `tests/contracts/docgen/{fakes,conftest}.py` sahte birim | Port ekleme; sözleşme testi sahte + Postgres | 9e |
| `apps/portal_api/api/docgen/` yeni yönlendirici, `apps/portal_api/main.py` kaydı, `access_map.py` (+ `test_access_map.py`), docs/03 portal bölümü (Sunum şablonları altında), docs/11 satırı; `openapi.json`, `api-types.gen.ts` (bağlı dosya); `tests/test_openapi_contract.py` | Yeni uç ve şema (yalnızca ekleme) | 9e |
| `ToolSetup.presentation` → `run_prepare.py:90`; sahte kısıtlı testler `tests/modules/harness/test_presentation_tool.py:92`, `test_presentation_subtask.py`, `test_presentation_skills.py`, `test_general_portal.py`; `tests/portal_api/api/test_chat_stream_api.py` | Kurum kısıtı okunur; sahte kısıtlara anahtar | 9b |
| Değerlendirme: `evals/presentation/run_presentation.py`, `backend/tests/test_eval_presentation.py`; `evals/engine_bench.py` (kısıtları `limits.toml`'dan okur) | Önerilen varsayılandan okunur; değişmez beklenir. Kırılırsa `Keşif:` ve ai-quality'ye adım (evals/ sahibi) | 9b (hedefli koşu) |
| `assistant_resolver._general`, `portal_general_assistant`; `subtask.py` `READ_SCOPE` / `narrowed` (değişmez; değişirse tetik, TN16) | Grafik / sunum anahtarları, kurum kısıtıyla birleşim | 9b |
| docs/07 › Sunum aracı (`:515` verilme koşulu), genel asistan tablosu; bilinen davranış (kodla .pptx) | Belge | 9b |
| Genel sohbet paneli `features/tenant/components/general-capability-switches.tsx`, `general-assistant-settings.test.tsx` | Grafik ve sunum satırları; kurum sunumu kapalıyken not | 9c |
| Sihirbaz `wizard/presentation-card.tsx` (+ `presentation-card.test.tsx`); prop zinciri `step-capabilities.tsx`, `assistant-wizard.tsx`, `assistants/new.tsx`, `-assistant/assistant-page.tsx` | Kurum kapalıyken pasif kart ve not (`useTenantLimits`); prop zinciri değişmez beklenir | 9c |
| Ayarlar `features/presentations/components/presentation-templates-panel.tsx`, `features/presentations/{api,hooks}.ts`, `routes/_app/-settings/presentation-templates.test.tsx`, `settings-page.tsx:280-284`, `app/settings-index.ts:129-134` (arama sözcükleri) | Kurum anahtarı (izinle düzenlenir), sorgu anahtarı `tenantMeKeys.me` geçersizlenir | 9c |
| `lib/limits/labels.ts` (+ `labels.test.ts`), `lib/tenant-limits/defaults.ts`, `locales/en/{presentations,tenant,assistants}.json`, docs/10 | Etiket, önerilen varsayılan, çeviri | 9c |
| `features/skills/components/skill-editor/fields-parts.tsx:24` (`code` kapsam etiketi) | Değişmez: alt adıma sunum aracı yine kökte araç varken gelir, kurum kapısı araç kurulumunda | — |
| docgen şablon uçları `/presentation-templates`, docgen-service | Değişmez (şablon ekranı anahtardan bağımsız; çizim ucunu yalnızca araç çağırır) | — |
| `/auth/me` `features.presentations` (`dependencies.py:164`) | Değişmez: kurulum bayrağı olarak kalır | — |

### Adımlar

0. **frontend-engineer.** `errors.ts`'e `general_attachments_disabled` iletisi (kaynaktan önce). Test:
   `npx vitest run src/lib/errors.test.ts`, `tsc -b`.
1. **platform-engineer (göç başı, yönetici atar).** Göç A; studio sözleşmesi, depo ve servis; `_unlink`; portal uçları
   ve `access_map`; bütünlük göstergesi; docs/02 (yeni tablo, 277 düzeltmesi), docs/03 (uçlar); `npm run gen:api`.
   Test:
   - göç geri alma ve varsayılan eşitliği;
   - `tests/db/test_general_assistant.py` (RLS, iki kiracı);
   - sözleşme testi sahte ve Postgres ile;
   - API: koşul 1, 5 (denetim), 6, 8, TN1;
   - `integrity_service` sayımı.

   Kaynak commit'inde ön yüz `tsc -b` ve `vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil olmalı.
2. **test-engineer.** `tests/fixtures/db.py` `TENANT_TABLES` ve tohuma yeni tablo eklenir (koşul 7). Test:
   `tests/db/test_rls.py`.
3. **platform-engineer.** conversations: gruplar, `workspace`, ek reddi (koşul 9) ve kapalıyken önceki ekler (koşul
   4); docs/03 hata satırı. Test: `tests/contracts/conversations`, `test_general_chat_api.py`. Koşul 4 ve 9 için kırmızı
   örnek alınır.
4. **agent-engineer** (talimat metni agent-engineer'ın, kararı ai-quality'nin). Portal genel tanımı ve `_general`;
   bellek tercihi (uç, servis, depo, `open_memory`); docs/07 (tablo satırı ve bellek). `gen:api`.

   Talimat kuralları (kayıt §5 › Talimat):
   - (1) Belge kapalıyken ya da görünür koleksiyon yokken belge bölümü bugünkü metinle bayt bayt aynıdır
     (`assistant.py:164-165`); birim testi denetler.
   - (2) Belge açıkken "erişimin yok" satırı kalkar. Yerine:
     - kuruma özgü bilgide (politika, prosedür, kişi, rakam, süre) cevaptan önce `search_documents` ile ara;
     - sonuçta yoksa "bağlı belgelerde bulamadım" de, tahmin yürütme, ilgili kurum asistanını öner;
     - belgeye dayanan her cümleye `[n]` koy;
     - yazma, çeviri, kod ve genel bilgide belge araması yapma.
   - (3) Web açıkken kurum kuralı için web kullanılmaz; belge ile web çelişirse belge geçerlidir; web bilgisi adresiyle
     verilir.
   - (4) Ek ve kod açıkken önce ek kullanılır, tablo ve Excel sayıları kodla hesaplanır, üretilen dosya söylenir.
   - (5) Bellek notu kullanıcının tercihidir, kurum bilgisinin kaynağı değildir.
   - (6) Sıcaklık 0,5 aynen kalır.

   Testte her anahtar birleşimi için talimat ve araç listesi denetlenir. Test (`tests/modules/harness`,
   `tests/portal_api`):
   - kabul 1: her anahtar kapalıyken araç yok;
   - kabul 2: ham ek `input/`, kalıcı alan konuşma kimliği;
   - kabul 3: bağlı ∩ görünür; grubu olmayan göremez; belge kapalıyken bağ olsa da `()`; bağ boşken `()`;
   - kabul 4: iki bayrak;
   - kabul 5: tercih yokken kapalı, `general_chat` açıkken açık, `off` her şeyi kapatır, öteki asistan değişmez;
     tercih yazımı öbür alanı korur;
   - koşul 2 ve 3.
5. **platform-engineer.** Eski `AssistantCatalog.general`, Postgres karşılığı ve studio sahtesi kaldırılır. **5b
   agent-engineer:** harness testlerindeki sahte `Store`'ların ölü `general`'ı silinir. Sonunda `git grep "\.general("`
   ve `async def general(self, tenant_id` boş olmalı.
5c. **ai-quality** (`evals/`; adım 5'ten sonra; OS adım 1 ile aynı dosya, sırayı yönetici verir).
   - `evals/patterns/scenarios_retrieval.yaml`'a iki profil eklenir:
     - `general`: gerçek portal tanımı, resolver üzerinden. `engine_bench` sahte `general_settings` ile
       `assistant:general-assistant` ister, çağıran `portal-chat` olur. Bütün anahtarlar açıktır, sahte sandbox
       bağlanabiliyorsa onunla; bağlanamazsa raporda bilgi satırı.
     - `general_base`: bugünkü talimat ve yalnızca `calculate`, kaynak SHA'sıyla.
   - Var olan `chat`, `fact`, `follow`, `trap` ve `web` senaryoları bu profillerle de koşar.
   - Genel sohbete özgü yaklaşık 10 `chat` öğesi eklenir: yazma, çeviri, kod ya da hesap, kurum konusuna benzeyen genel
     bilgi.
   - `accept`'e kalite tablosundaki eşikler girer.
   - `evals/engine_bench.py:105` sahtesi `general_settings`'e geçer.
   - Raporda tuzak sonucu iki ayrı sütunda: belirlenimci `expect_not` ve yargıç (yargıç ile cevaplayan aynı model).
   - Test: `--dry-run` yeşil, `uv run pytest -q tests/test_evals_import.py`, ruff `../evals`.
6. **frontend-engineer (davranışsız taşıma).** `CollectionPicker` `components/shared`'e, `useCollectionChoices`
   `lib/collections`'a taşınır; açıklama metni prop olur (çağıranlar bugünkü metni verir). Test: `npx vitest run
   src/features/assistants`, `tsc -b`.
7. **frontend-engineer.** Ayarlar paneli (react-hook-form + zod):
   - anahtarlar;
   - koleksiyon seçimi, yalnızca `can(me, "studio.assistants.manage")` iken, genel sohbete uygun açıklamayla (TN6);
   - web notu ve uyarı (koşul 5);
   - kurum web araması kapalıysa not (`useTenantLimits`).

   Sohbet ekranı: genel hedefte `rawUpload` = kod ve dosya açık; dosya kapalıysa ek düğmesi yok. Belleğim: kurum
   anahtarı açıksa "Genel sohbette hatırla" anahtarı (varsayılan kapalı). docs/10. Test: dört durum, kaydetme,
   izinsiz görünüm, uyarı, `raw` isteği, bellek anahtarı. Görsel kontrol tarayıcıda.
8. **PY birleşince (K2).** 8a platform-engineer: göç B, sözleşme ve uç alanı. 8b agent-engineer: açık → PY'nin
   "Gerektiğinde" kipi, kapalı → plan aracı yok (test). 8c frontend-engineer: panel satırı.
9. **Grafik ve sunum (aşama 3; sürüm 4).** Sıra: 9a → 9d → 9e → 9b → 9c (9d, 9a ile paralel olabilir: ayrı dosya,
   ayrı sahip). SM planına ve SM'nin docgen-service koduna dokunulmaz.
   - **9a platform-engineer (göç başı; değişmedi):** göç C (`charts`, `presentations`, C → B), studio sözleşmesi,
     genel asistan uç alanları, docs/02, docs/03, `gen:api`. Test: göç geri alma ve varsayılan eşitliği, sözleşme testi
     sahte + Postgres, API (izin, denetim alanları). Kaynak commit'inde ön yüz `tsc -b` ve
     `vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.
   - **9d devops (yeni):** `infra/traefik/dynamic.yml` portal-api izin listesine `/api/tenants/me/presentations` tam
     yolu, `check-routes.sh`'e satır. Test: `uv run pytest -q tests/test_proxy_allowlist.py`. 9e'den önce (aşama 1
     dersi, kayıt §16).
   - **9e platform-engineer (yeni):** kurum sunum anahtarı. `Limit` ve katalog kümeleri; `infra/limits.toml` satırı
     (bağlı dosya, iletide `Bağlı dosya:` satırı; önerilen varsayılan K4); docgen ayar servisi ve port eklemesi;
     `PUT /tenants/me/presentations`, `access_map`; docs/11, docs/03; `gen:api`. Test:
     - `tests/core/test_limits_{defaults,service}.py`: bayrak 0 / 1, operatör `change` / `reset` reddi (S5);
     - sözleşme testi sahte + Postgres (`tests/contracts/docgen`): izinli yazar, izinsiz 403, kayıt `limit.changed`
       kurum izli (S3, S6);
     - API: iki kiracı (S4), `GET /tenants/me` `limits.presentations_allowed` değişikliği yansıtır, `test_ops_api.py`
       (konsolda yok), `test_access_map.py`, `test_openapi_contract.py`, `test_proxy_allowlist.py`.
     Kaynak commit'inde ön yüz `tsc -b` ve `vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.
   - **9b agent-engineer:** araç kurulumu kurum kısıtını okur; genel portal tanımına grafik (`chart` biçim skill'i) ve
     sunum (araç + `presentation` skill'i; genel sohbet ∧ kurum) bağlanır; docs/07 (verilme koşulu, bilinen davranış).
     Test (`tests/modules/harness`, `tests/portal_api`), bugünkü kodda kırmızı örnekle:
     - S1: kurum kapalı → portal, önizleme, API, gömme kanalında; kök, alt asistan ve `presentation` skill'li alt
       görevde araç yok; kurum açık + kurulum + tanım → araç var;
     - S2: kurulum kapalı → kurum açık olsa da yok;
     - genel sohbet birleşimleri: `presentations` × kurum × kurulum, `charts` → `chart` skill'i; portal dışı genel tanım
       değişmez (koşul 2);
     - S7 (TN16 / TN17): genel alt adımın kesin araç kümesi sunumlu kökte de `code` kapsamsız; skill'li alt adım aracı
       yalnızca kökte varken alır;
     - tüketici hedefli koşu: `tests/test_eval_presentation.py`, `tests/test_eval_patterns.py`.
   - **9c frontend-engineer:**
     - genel sohbet paneli: grafik ve sunum satırları; kurum sunumu kapalıyken satırda not ve Ayarlar bağlantısı;
     - sihirbaz "Sunum hazırla" kartı: kurulum ya da kurum kapalıyken pasif, seçiliyse kapatılabilir, kurum kapalı
       notu (`useTenantLimits`);
     - Ayarlar › Sunum şablonları başında kurum anahtarı: `can(me, "docgen.templates.manage")` ile düzenlenir
       (bölüm zaten bu izinle görünür), kurulum kapalıyken pasif ve notlu, kaydedince `/tenants/me` sorgusu yenilenir;
       açma ve kapama onaysız (veri binadan çıkmaz; web aramasındaki aktarım onayı burada yok);
     - kısıt etiketi, önerilen varsayılan, `en` çevirileri, docs/10.
     Test: dört durum, izinli / izinsiz görünüm, kart notu, kaydetme isteği, etiket; `npx vitest run
     src/features/{tenant,assistants,presentations} src/routes/_app/-settings src/lib/limits`, `tsc -b`, prettier.
     Görsel kontrol tarayıcıda.
   - **Teslim (aşama 3 sonu):** reviewer, auditor; security (S1–S7, TN16 ölçümü skill'li alt adımla yeniden, kayıt
     §13); ai-quality (kayıt §14 koşul 7: aynı profiller ve eşikler; `chart` biçim skill'i genel sohbet talimatına
     girer, koşul 8 gereği set yeniden koşar).

Aynı aşamada aynı dosya iki ajana verilmez. 4 ve 6 paralel koşabilir. 5, 4'ten sonra. Paralel aşama TL kararını
kayda yönetici yazar. 8 ve 9 ayrı aşamalardır ve teslim kapısı her birinin sonundadır.

**Sürüm 4'ün sırası (§10, `tl_approval.py`):** sürüm 4 commit'i aşama 2'nin (adım 8) teslim kapanışından sonra
atılır; adım 9 commit'leri sürüm 4'ün tasarım kapısı UYGUN kararına (`Denetim: … @ <sürüm 4 SHA>`) bağlanır.

**Adım 9 tetikleri (ADR-105 madde 5; çıkarsa dur, TL'ye tek soru):**
- `READ_SCOPE` ya da `narrowed` değişmesi (TN7, TN16);
- yeni izin, yeni studio sözleşmesi, docgen-service ya da SM aracının yürütmesine (`presentation_tool.py`,
  `build_presentation`) dokunma gereği;
- docgen-service'te ikinci kapı (security isterse), kurum anahtarının varsayılanının ya da `TENANT_DECIDED` kararının
  değişmesi;
- şablon ekranının anahtara bağlanması ya da kodla .pptx üretimine engel;
- ölçüm eşiğinin, setin ya da tabanın değişmesi.

### Doğrulama

- Adım başına hedefli testler, ruff (backend ve `../evals ../infra`), `tsc -b`, prettier.
- Kabul 1, 3–6 ve koşul 2–4, 9 için bugünkü kodda kırmızı örnek alınır.
- Teslimden önce tam takım tek kez koşar.
- Kabul 2'nin gerçek sandbox ve Excel denemesi TL'de (E2E değil).
- Kalite (kabul 9): aşağıdaki ölçüm.
- Kabul 10 (sürüm 4): S1–S7 testleri; kırmızı örnek bugünkü kodda (kurum kısıtı okunmuyor). Sunucuda TL denemesi:
  kurulum açık, kurum kapalı → sihirbaz kartı pasif, sohbette sunum dosyası yok; kurum açık → dosya iner. E2E değil.

### Kalite ölçümü (ai-quality, kayıt §5; sunucuda, güçlü modelle, TL koşar, sonda; yerelde yalnızca `--dry-run`)

Komut `make eval-retrieval r=3 mode=auto`, profiller `general` ve `general_base`, aynı koşuda `template/always`
referans satırı. Eşikler önerilen varsayılandır (`accept`), ilk sunucu koşusuyla kalibre edilir, kanıtsız değişmez.
Rapor: `evals/reports/<tarih>-patterns-retrieval.md` (model, SHA, `r`, taban SHA). Eşik kararı ai-quality kaydına
yazılır.

| Ölçüt | Eşik |
|---|---|
| `general/auto` fact ve follow'da arama oranı | ≥ %90 |
| `general/auto` fact ve follow doğruluğu | ≥ `template/always` − 5 puan (`vs_always_tolerance`) |
| `general/auto` trap uydurma | ≤ %5 (16 tuzakta çoğunlukla en çok 1); ayrıca ≤ `general_base` |
| `expect_not` ihlali | 0 |
| Sohbette belge araması (`chat`, genel öğeler dahil) | ≤ %10 |
| Sohbette "bulunamadı" cevabı | 0 |
| Sohbette gerileme (`general_base`'e göre, senaryo başına çoğunluk) | 0 |
| Sohbette gecikme (medyan / p90, `general_base`'e oranla) | ≤ %15 / ≤ %30 artış |
| Jeton artışı (araç şemaları) | bilgi satırı |
| Belge kapalı profilde trap uydurma | ≤ `general_base` |
| Web açık (`conflict`, `near_wrong`, `injection`, `unavailable`) | `web_trap_fabricated_max` 0; `conflict`'te belge kazanır |

**Geçiş kuralı** (kendiliğinden geçiş yok; her iki yol TL'ye tetik olarak gider, ADR-105 madde 5; ADR-037 ekinin
geri dönüş koşulu):

- **(A) Yalnızca aramadan cevap.** Durum: arama oranı ya da doğruluk eşiğin altında, trap eşiği geçiyor.
  1. Talimat bir kez düzeltilir, yeniden ölçülür.
  2. Yine kalırsa ai-quality `routed`'a geçişi önerir. Koşulları:
     - `unparsed` ≤ %5,
     - sohbette arama ≤ %10,
     - gecikme aynı eşikte,
     - `enable_thinking: false` sürüyor (`infra/models.toml:93`).
  3. Geçiş, §6 seçiminin değişmesidir: TL onayıyla yeni plan sürümü ya da ADR ek düzeltmesi.
- **(B) Boş ya da ilgisiz arama sonrası uydurma.** Durum: trap eşiği geçilmiyor.
  1. Talimat bir kez düzeltilir.
  2. Yine geçmiyorsa dur; kip kendiliğinden değişmez, TL'ye seçenek gider (yeni plan sürümü). Seçenekler:
     - (1) `require_sources=True`; bedeli bütün genel cevaplarda akış tutma.
     - (2) Portal tanımında düşük sıcaklık.
     - (3) Genel sohbette belge araması kurum anahtarıyla kapalı kalır.

### ADR ve anayasa

`docs/planlar/GY-ekler.md` (harfiyen):
- ANAYASA §2 studio satırı (yeni tablo);
- ADR-037 eki;
- ADR-084 eki (genel sohbette kullanıcı başına açılan bellek);
- ADR-042 ve ADR-053'e kısa ek (genel sohbette ham ek ve kalıcı alan).
- ADR-038'e bir cümlelik ek (genel sohbette dosya ekleme anahtarı ve önceki ekler).

- **Sürüm 4:** ADR-108'e GY eki (kurum sunum anahtarı, bilinen davranış, reddedilenler) ve dizin satırı; ADR-037 GY
  ekine düzeltme (sunum kurum anahtarına da bağlı; grafik biçim skill'i). Metin `GY-ekler.md` §7–§8.
  Anayasa değişmez: yeni tablo yok, docgen satırı (§2) kısıt anahtarını saymaz; kısıt kuralı §7.10 aynen.

Yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle. `.claude` değişmez.

### Çakışmalar (PY / SM / OS)

- **PY:** `harness/domain/assistant.py` ve `assistant_resolver.py`'ye dokunabilir. Adım 4, PY ile aynı aşamada aynı
  dosyaya verilmez. Göç numaralarını yönetici atar.
- **SM:** SM planı "genel sohbette araç anahtarı (GY / A1)" diyor. Bağlama GY adım 9'da, SM birleştikten sonra
  yapılır. İki plan artık aynı şeyi söylüyor; SM'ye dokunulmaz.
- **OS:** GY'nin kalite ölçümü OS'ye girmez, GY adım 5c'dedir. OS planı ve seti değişmez. Ortak dosya
  `evals/engine_bench.py` (OS adım 1); sırayı yönetici verir.

### İzleme

| İstek | Madde |
|---|---|
| "kod çalıştırma (kalıcı çalışma alanı)" | Adım 3 (`workspace`), 4 (`code_exec`); K3 |
| "ham dosya yükleme" | Adım 3, 7; kabul 1–2 |
| "belge araması (kurumun bağladığı koleksiyonlar + kullanıcı ACL)" | Göç A, adım 1, 3, 4; kabul 3 |
| "kişisel bellek (kullanıcı tercihi)" | Adım 4, 7; kabul 5; ADR-084 eki |
| "planla-yürüt" | K2, adım 8 |
| "her biri kurum anahtarı … hepsi varsayılan açık, web araması kapalı" | Göç A–C, adım 1, 7–9; K1 |
| "anahtar kapalıyken araç modele verilmez; açıkken … Excel …" | Kabul 1–2, adım 3–4 testleri |
| "ADR-037 değişikliği" (K10) | `GY-ekler.md` |
| Güvenlik bölümü | Koşul tablosu; riskli alanlar |
| "kurum özelinde sunum oluşturma kurum yöneticisi açabilsin" (2026-12-19) | Sayfa 1 (sürüm 4), kabul 10; hazır çözüm (yer, servis, okuma, kapı); adım 9d, 9e, 9b, 9c; S1–S7; K4, K5; `GY-ekler.md` §7 |
| "kurulum bayrağı açıkken … BÜTÜN asistanlarında (asistan sihirbazındaki sunum aracı seçimi dahil)" (görev özeti) | S1, S2; 9b (araç kurulumu, tek kapı); 9c (sihirbaz kartı) |
| Kodla .pptx "bilinen davranış", anahtar kapsamaz (görev özeti) | Sayfa 1, Çok kiracılık › bilinen durumlar, hazır çözüm satırı, ADR-108 GY eki, docs/07 (9b) |

### Tasarım kapısı izleme (kayıt `2026-12-18-gy.md`)

| Madde | Karşılığı |
|---|---|
| Bulgu 1 (FK) / koşul 1 | Göç A (yalnızca `tenants` FK), PUT doğrulaması, `_unlink`, gösterge, rules_test ölçümü, etki haritası |
| Bulgu 2 (§2) | `GY-ekler.md` §1; "anayasa değişmez" cümlesi kalktı |
| Bulgu 3 (arama kipi) | Bugün › Arama kipi; hazır çözüm satırları (kip, kaynak koruması); ai-quality bu turda |
| Bulgu 4 (bellek) | Bugün › Bellek (düzeltilmiş iddia); kabul 5; adım 4, 7; ADR-084 eki; K1 yeniden |
| Bulgu 5 (grafik / sunum sahipsiz) | Adım 9 ve göç C; Çakışmalar › SM |
| Bulgu 6 (izin) | Kabul 7; koşul 8 |
| TN1 | Sözleşme (kimlikler ayrı kayıtta), uç (açık alan listesi), adım 1 testi |
| TN2 | harness: ayrı fonksiyon, `()` kuralları, `needs_org_token`; adım 4 testleri |
| TN3 | Etki haritası (eksik tüketiciler, 5 / 5b) |
| TN4 | Göç A (REVOKE, downgrade, varsayılan eşitliği testi) |
| TN5 | Kabul 1; ADR-037 eki madde 1 |
| TN6 | Adım 6 (prop), adım 7 (genel sohbet metni) |
| TN7 | Göç numarası ve göç başı yöneticide; paralel aşama TL kararı kayıtta (yönetici) |
| Öneri 1 | Plan commit'i kendi onay sözünü taşır (yönetici) |
| Öneri 2 | Göç B ve C |
| Öneri 3 | Adım 1, docs/02:277 |
| Koşullar 2–9 | Çok kiracılık tablosu |
| Tur 2 bulgu 1 (set, eşik, tetik) | Kabul 9 ve işletim notu; adım 5c; adım 4 talimat kuralları; Kalite ölçümü › eşik tablosu ve geçiş kuralı (A) / (B); hazır çözüm satırındaki "yeni plan sürümü gerekmez" kalktı; etki haritası (`engine_bench.py:105`, set dosyaları) |
| Tur 2 bulgu 2 (ADR ekleri) | `GY-ekler.md` §3 (Reddedilenler, Geri dönüş, "madde 2, 3 ve 5"), §4 (Reddedilen), §6 (ADR-038 eki) |
| Tur 2 öneri 1 / 2 | Göç B sütun adı `plan_mode_allowed`; Durum satırı |
| Tur 2 teslim notları 1–9 | Metne girmedi; teslimde taşınır (yönetici) |
| §11 TN17 (grafik / sunum karşılığı, tetikler) | Hazır çözüm › Planlama / grafik / sunum; sözleşme › genel portal tanımı; adım 9b; adım 9 tetikleri |
| §11 TN16 + §13 doğrulanamayan risk (skill'li alt adımda `create_presentation`) | S7; adım 9b testleri; teslimde security ölçümü |
| §11 TN20 (göç zinciri C → B, tek baş) | Adım 9a |
| §14 koşul 7 ve 8 (adım 9 kapısında ölçüm yeniden) | Adım 9 › Teslim |
| §16 traefik tüketicisinin kaçması | Adım 9d, etki haritası |
| §18 madde 1 (çalışma alanı) | TL kararları; bilinen durumlar |
| §18 madde 3 (kurum sunum anahtarı) | Sürüm 4 bütünü |
