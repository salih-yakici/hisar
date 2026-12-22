# KPA — Kişisel proje alanı (A4): proje = kalıcı talimat + sohbetler (+ sonraki aşamalarda dosyalar, çıktılar)

**Durum: sürüm 1 (2026-12-20), TL onaylı (K1–K3 önerildiği gibi; ön yüz maketi önce).** Bu plan
**KPA-1**'i ayrıntılı yazar, KPA-2…4 başlıktır (her biri kendi planı ve kapısıyla). **Ön koşul: GR ve GSA main'de**
(GSA'nın yeni sohbet ekranı ve göçü; KPA göçü onların ardına bağlanır). "Bugün" ve etki haritası o HEAD'de yeniden ölçülür.

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "dostum ayrı iş planla kullanıcı özel proje alanı, litellm işi, genel sohbetin düzenllenmesi asistan tasarım arayüzünün sadeleşmesi, yine asistan arayüzün araç seçimi alt asistan bunların hepsini düzeletelim." Bu plan yalnızca **"kullanıcı özel proje alanı"** maddesidir; öteki dört madde ayrı planlardır.
- **Amaç:** Kullanıcı genel sohbette kendine ait projeler açar (Claude Projects benzeri): her projenin adı ve kalıcı talimatı olur; projede açılan sohbetler o talimatla çalışır ve projenin altında listelenir. Proje yalnızca sahibine görünür.
- **Kabul 1 — proje açma:** Genel sohbet ekranının geçmiş panelinde "Projeler"; kullanıcı ad (+ isteğe bağlı talimat) ile proje açar, adını / talimatını değiştirir, siler. Liste yükleniyor / boş / hata / dolu.
- **Kabul 2 — projede sohbet:** Proje sayfasında yazma alanı (GSA düzeni) ve projenin sohbetleri; projede açılan sohbet proje talimatıyla cevaplanır, geçmişte proje adıyla görünür. Proje dışı sohbet bugünkü gibi (talimat bayt bayt aynı).
- **Kabul 3 — gizlilik:** Başka kullanıcı (kurum yöneticisi dahil) ve başka kurum projeyi ve proje sohbetini göremez: 404.
- **Kabul 4 — silme ve saklama:** Proje silinince sohbetleri de silinir (onay diyaloğunda sayı). Kullanıcı kurumdan çıkarılınca projeleri gider. Proje sohbetleri bugünkü sohbet saklama süresine tabi; proje kendisi kullanıcı silene kadar durur.
- **Kabul 5 — kurum ayarı:** Kişi başına proje sayısı ve talimat uzunluğu kurum kısıtından (panelden); kısıt 0 ise projeler kurumda kapalı (menü yok, uç 403).
- **Riskli alanlar:** güvenlik ve yetki (kişisel veri saklama, sahip süzgeci; kullanıcının yazdığı talimat sistem istemine girer → kayıtta koruma denetimi; **security** danışır) · kiracı (yeni tablo RLS + FORCE) · veri (göç: yeni tablo + konuşmaya sütun) · modüller arası sözleşme (harness koşu bağlamına alan, conversations → guard denetimi) · dış API yok (portal iç uçları) · kalite: proje dışı istem değişmez; projeli istem ölçümü sonda (TL).
- **Kapsam dışı (KPA-1):** proje dosyaları (KPA-2) · Çıktılarım (KPA-3) · ön ayar / şablon (KPA-4) · var olan sohbeti projeye taşıma · paylaşım (ürün planı K9) · asistan sohbetlerinde proje · proje belleği · E2E.
- **K1 — İlk aşama ne olsun?** **TL: önerildiği gibi (2026-12-20).** Öneri: KPA-1 yalnızca proje + kalıcı talimat + sohbetler (A0.2 / A0.3 / A3'e bağlı değil; GSA'dan sonra hemen yapılabilir). Alternatif: dosyalar da ilk aşamada (iş iki katı; knowledge'ın arama yolu ve silme olayı aynı tura girer).
- **K2 — Proje dosyalarını (KPA-2) kurum yöneticisi görsün mü?** **TL: önerildiği gibi (2026-12-20).** Öneri: hayır; bugünkü sohbetler gibi yalnızca sahibi (yönetici dahil 404), kurumun koruma ve saklama kuralları geçerli. Alternatif: yönetici görür / siler (KVKK talebinde kolaylık, gizlilik vaadi zayıflar).
- **K3 — Proje dosyaları kurumun koleksiyon kotasından düşsün mü?** **TL: önerildiği gibi (2026-12-20).** Öneri: düşmesin; kişisel dosya için ayrı kişi başı kısıt (sayı + bayt, panelden). Alternatif: kurumun `collections_per_tenant` / `documents_per_collection` kotasını paylaşır (bugün 10 koleksiyon; birkaç kullanıcıda dolar).
- **Adım → sahip (KPA-1):** 0 yönetici (anayasa §2 eki, ADR-110 taslağı) · 1 frontend (hata metni, kısıt etiketi) · 2 platform (göç, servis, uçlar, kısıt, koruma denetimi) · 3 agent (koşu bağlamı, istem) · 4 platform (genel sohbeti projeye bağlama) · 5a yönetici (tıklanabilir maket, TL görsel onayı) · 5b frontend (Projeler paneli, proje sayfası; maket onayından sonra) · 6 TL (sunucuda elle bakış, ölçüm).
- **Risk:** orta. Sistem istemine son kullanıcı metni ilk kez giriyor (koruma geçidi sistem iletisini yargılamaz → kayıtta denetim, adım 2). GSA ile aynı ön yüz dosyaları: sıra ön koşulla çözülür.

## Teknik ek

### Bugün (ölçüldü, HEAD b1c4bf76)

- **Konuşma:** `conversations` (göç 0022; docs/02 › Konuşma geçmişi) `user_id` FK `users ON DELETE CASCADE`,
  `target_kind IN (assistant, collection, general)`; kullanıcı ayrımı uygulamada (`user_id = aktör`, yönetici dahil;
  göç 0022 başlık notu). Saklama `PgConversationRetention.purge_conversations` (`updated_at <
  conversation_retention_days`). Servis `modules/conversations/services/conversations.py` (279 satır: `list`, `ask`,
  `stream`, `_prepare`, `_save`); çağrı kurgusu `services/chat_calls.py::ChatCalls.general` → `Call(…, GENERAL_MODEL)`,
  portal ekleri `with_extras` (`hisar_workspace`, `hisar_summary`, `attachments`).
- **Uçlar:** `apps/portal_api/api/conversations/general_chat.py` (`POST /chat`, `/chat/stream`, ekler),
  `schemas.py::GeneralChatIn` (`message`, `conversation_id`, `attachment_ids`), `conversations.py`
  (`GET /conversations?assistant_id|collection_id`, `GET/DELETE /conversations/{id}`). İzin `Perm.CHAT_USE`
  ("kendi sohbetleri, ekleri…", `hisar_core/permissions.py:62,145`) — yeni izin gerekmez.
- **harness:** `contract/runs.py::RunContext` (portal kurar, son kullanıcı değiştiremez; `hisar_workspace`,
  `hisar_summary` yalnızca portal sohbet anahtarından, `domain/run_context.py:83-139`). Genel asistan
  `services/assistant_resolver.py::_general` → `domain/assistant.py::portal_general_assistant` (kurum talimatı
  `_with_instructions`, `GENERAL_INSTRUCTIONS_MAX = 4000`); `domain/prompt.py::compose` kurum talimatı en sonda
  (docs/07:216). Tüketiciler: `tests/modules/harness/test_general_portal.py` (bayt eşitliği `MAIN_GENERAL_PROMPT`).
- **Koruma:** `modules/guard/domain/messages.py:55-69` — sistem iletisinin metni hiçbir yolda yargılanmaz; geçit
  yalnızca son kullanıcı metnini yargılar. `modules/guard/contract/checks.py::GuardChecks.check` (metin saklanmaz,
  loglanmaz; HTTP taşıması, `GuardServiceUnavailableError`). Portal hata kodu `content_blocked`
  (`frontend/src/lib/errors.ts:128`).
- **Kişisel koleksiyon yok (KPA-2 için):** `collections` (göç 0001, 0104) yalnızca grup kademeli; boş
  `allowed_groups` = kurumdaki herkes; modül izni olan (`search_groups`, `contract/records.py:177`) bütün parçaları
  arar; `pg_vector_index.py::_WHERE` sahip süzgeci taşımaz; `collections_per_tenant = 10`.
- **Silme olayı:** `platform.user_removed` aboneleri yalnızca connections ve harness (`apps/shared/wiring/events.py:30-31`);
  conversations FK CASCADE ile gider (olay gerekmez). knowledge abone değil (KPA-2'de gerekir).
- **Kısıt:** kişi başı emsal `tasks_per_user` (`hisar_core/limits/catalog.py:148`, `infra/limits.toml:132`, panel
  etiketi `frontend/src/lib/limits/labels.ts:109`). Son göç main'de `0125`; GR ve GSA birer göç ekler.
- **Ön yüz:** sohbet `routes/_app/chat.tsx`, `features/conversations/*`; GSA bunları katlanır geçmiş + ortada yazma
  alanı düzenine çeviriyor (plan `claude/sa` 9adda1fc, tasarım UYGUN 3511b9c1).
- **Bağımlılık (ürün planı A4):** A2 (docgen) ve PY main'de; A0.2 / A0.3 / A3 yok. KPA-1 hiçbirine bağlı değil;
  KPA-3 (Çıktılarım) A0.2'nin "çıktılar referansla" kararını bekler.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Proje kaydı | (a) conversations'ta yeni tablo; (b) harness `store` (bellek ad alanı); (c) studio asistanı "kişisel asistan" | (a): ürün planı K6 (projeler conversations'da); sohbet sahiplik deseni ve CASCADE hazır. (b) bellek anlamsal arama içindir, CRUD ve sahiplik değil; (c) asistan yayın / sürüm / kademe yükü, kişisel değil. |
| Sahip süzgeci | Uygulamada `user_id = aktör` (conversations emsali) + DB'de bileşik FK / RLS'e kullanıcı bağlamı | Emsal + bileşik FK `(tenant_id, user_id, project_id)` → proje ile sohbetin sahibi DB'de aynı kalır. RLS'e kullanıcı bağlamı `hisar_core` değişikliği, kapsam dışı. |
| Kalıcı talimatı modele verme | RunContext yeni alan (`hisar_workspace` emsali) / kullanıcı iletisine gömme / yeni asistan | RunContext: yalnızca portal sohbet anahtarından okunur, istem kurgusu harness'ta kalır. İletiye gömmek her turda yinelenir ve geçmişi kirletir. |
| Talimatın koruması | (a) kayıtta `GuardChecks.check` (girdi tarafı, kurum varsayılan profili); (b) geçide sistem metnini yargılat | (a): sözleşme hazır, metin saklanmaz. (b) KYR kararını (sistem metni yargılanmaz) bozar, her istekte ek yargıç maliyeti. |
| Kurum anahtarı | `GeneralSwitch` sütunu (GY / GSA) / kısıt (`presentations_allowed` emsali) | Kısıt `projects_per_user` (0 = kapalı): sayı zaten gerekli, göç ve ikinci anahtar yok. |
| Ön yüz | GSA paneli, `EmptyState`, `ConfirmDialog`, react-hook-form + zod, TanStack Query / Router | Hepsi yığında; yeni bağımlılık yok. |

`backend/pyproject.toml`, `frontend/package.json` değişmez (§8).

### Modül ve sözleşme taslağı (alan düzeyi)

- **conversations (göç, platform-engineer):** `projects` — `tenant_id` (FK tenants CASCADE), `id`, PK `(tenant_id, id)`,
  `user_id` (FK users CASCADE, platform çekirdeği istisnası), `UNIQUE (tenant_id, user_id, id)`, `name` (1–80),
  `instructions` (NOT NULL DEFAULT '', ≤ 4000 tavan; etkin sınır kısıttan), `created_at`, `updated_at`; dizin
  `(tenant_id, user_id, updated_at DESC)`; RLS + FORCE (USING + WITH CHECK), `hisar_ro` kapalı (müşteri içeriği),
  `hisar_app` SELECT / INSERT / UPDATE / DELETE. `conversations.project_id uuid NULL` + FK `(tenant_id, user_id,
  project_id)` → `projects (tenant_id, user_id, id) ON DELETE CASCADE`; yalnızca `target_kind = 'general'` (CHECK).
  docs/02 aynı commit'te; KVKK tablosuna satır.
- **Kısıt:** `projects_per_user` (önerilen varsayılan 20; 0 = kurumda kapalı), `project_instructions_chars`
  (önerilen 4000; tavan 4000). docs/11.
- **Servis:** `Projects` (contract/services): `list`, `get`, `create`, `update`, `delete` (aktör sahibi değilse
  404 `project_not_found`); kayıtta talimat `GuardChecks` ile denetlenir (engel → `content_blocked`, servis yok →
  `guard_service_unavailable`; kurumda koruma kapalıysa denetim yok — ayrıntı security). Denetim kaydı
  `project.created|updated|deleted` (içerik yok, yalnızca kimlik).
- **Portal uçları (iç):** `GET/POST /projects`, `GET/PATCH/DELETE /projects/{id}`; `POST` `Idempotency-Key`.
  Hatalar: 404 `project_not_found`, 409 `project_limit_reached`, 403 `projects_disabled` (yeni üç kod: docs/03
  tablosu + `errors.ts`). `GeneralChatIn.project_id: UUID | None = None` (yalnızca yeni sohbette; `conversation_id`
  ile birlikte 422 `validation_error`); `ConversationOut.project_id: UUID | None = None`;
  `GET /conversations?project_id=`. Varsayılan değersiz; daraltılmayacak, çünkü proje dışı sohbette boş.
- **harness (agent-engineer):** `RunContext.hisar_project: dict` `{instructions}`; yalnızca portal sohbet anahtarı +
  portal kanalı + genel hedefte okunur, değilse yok sayılır. İstem: genel asistan talimatının ardına, kurum
  talimatlarından önce, "Kullanıcının proje talimatı (kurumun kuralları ve talimatı önceliklidir)" başlığıyla;
  uzunluk kısıtla kırpılır. Proje yoksa istem bayt bayt aynı.

### Etki haritası (§10, ADR-102 madde 4)

| Değişiklik | Tüketici | Adım (sahip) |
|---|---|---|
| `GeneralChatIn` / `ConversationOut` yeni alan, liste süzgeci | `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya), `features/conversations` | 2, 4 (platform), 5 (frontend) |
| Yeni hata kodları, kısıt anahtarları | `frontend/src/lib/errors.ts`, `lib/limits/labels.ts`, `tests/test_error_codes.py`, `infra/limits.toml` (bağlı dosya) | 1 (frontend, önce), 2 |
| `RunContext` yeni alan, `portal_general_assistant` imzası | `assistant_resolver.py`, `tests/modules/harness/test_general_portal.py` | 3 (agent) |
| conversations → guard sözleşmesi kullanımı | `apps/portal_api/wiring/conversations.py` | 2 (platform) |

Başka davranış değişikliği yok (yalnızca ekleme); uygulamada HEAD'de `git grep` ile yeniden ölçülür.

### Adımlar (KPA-1)

0. **Yönetici:** `KPA-ekler.md` Ek 0 (§2 conversations satırı) ve Ek 1 (ADR-110 taslağı) TL onaylı commit'le.
1. **frontend-engineer:** üç hata kodunun Türkçe metni, iki kısıt etiketi. Test: `i18n-keys`, `errors` vitest.
2. **platform-engineer:** göç, `projects` deposu / servisi, uçlar, kısıtlar, koruma denetimi, docs/02, 03, 11.
   Test: `tests/db` (RLS, FORCE, bileşik FK başka kullanıcının projesini reddeder, kullanıcı silinince CASCADE, göç
   up/down/up), `tests/modules/conversations` (sınır, kapalı, koruma engeli sahte port), `tests/portal_api`
   (başka kullanıcı ve yönetici 404, çapraz kiracı 404, idempotency), `test_access_map`, OpenAPI.
3. **agent-engineer:** `hisar_project` okuma ve istem; docs/07. Test: yalnızca portal anahtarı + genel hedef,
   proje yokken bayt eşitliği, sıra (kurum talimatı en sonda), kırpma.
4. **platform-engineer:** genel sohbette `project_id` → konuşmaya yazılır, `with_extras` talimatı ekler;
   `GET /conversations?project_id=`. Test: projeli yeni sohbet, başka kullanıcının `project_id`'si 404, saklama
   süpürücüsü projeyi silmez.
5a. **Yönetici — maket (TL kuralı 2026-12-20, aynen: "önerilerin uygun ancak ön yüz tasarımlarını önce tasarla
   onayladıktan sonra kodla, bunu atlama"; SAS emsali):** Projeler paneli, proje sayfası, talimat formu, silme onayı ve
   kısıt 0 durumu için tıklanabilir artifact maket (docs/design-dna.md, GSA düzeni). TL görsel onay satırı kayda aynen
   yazılır; onay olmadan 5b başlamaz. Maketten sonra kabul ölçütü değişirse plan sürüm 2 (yeni TL onayı, tasarım turu).
5b. **frontend-engineer (5a onayından sonra, maketle uyumlu):** GSA panelinde "Projeler", proje sayfası (talimat formu, sohbetler, yazma alanı), silme
   onayı; kısıt 0 ise gizli. Test: `renderRoute` dört durum, form doğrulaması kısıttan, 403/404 metni; görsel
   doğrulama tarayıcıda, docs/10.
6. **TL:** sunucuda elle bakış; projeli istem ölçümü (ai-quality seti gerekirse ayrı karar).

Göç başı: adım 2 (tek göç). Teslim kapısında `security` (kişisel veri, talimat koruması) birlikte.

### Sonraki aşamalar (başlık; ayrı plan)

- **KPA-2 — Proje dosyaları:** knowledge'da sahipli kişisel koleksiyon (sahip sütunu; liste, arama, okuma, API anahtarı
  ve yönetici yolu dahil her okuma yolunda sahip süzgeci), proje başına bir koleksiyon, harness belge aracına yalnızca
  sahibin koşusunda; `knowledge.on_user_removed` aboneliği ve nesne silme; kota K3; security veto alanı (yeni dosya
  yükleme yolu, K2). rag-engineer + agent + platform + frontend.
- **KPA-3 — Çıktılarım:** üretilen dosya 7 gün, "Kaydet" → kalıcı, kişi başı kota (ürün planı K7); harness
  `generated_files`; A0.2 çıktı başvurusu kararından sonra.
- **KPA-4 — Ön ayarlar ve kişisel sunum şablonu:** docgen kurum şablonu yolunun kişisel kapsamı; ayrı tasarım.

### İzleme

| İstek | Madde |
|---|---|
| "kullanıcı özel proje alanı" | Amaç, Kabul 1–5, KPA-1 adımları, KPA-2…4 |
| "ayrı iş planla" | Ayrı plan KPA; öteki dört madde kapsam dışı (ayrı planlar) |
| "bunların hepsini düzeltelim" | Aşama sırası (K1), ön koşul GR → GSA → KPA-1 |
