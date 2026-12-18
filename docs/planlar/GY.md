# GY — Genel sohbet yetenekleri (A1): kod, ham dosya, belge araması, bellek, web, planlama; her biri kurum anahtarı

**Durum: sürüm 1 (2026-12-18), TL onayı bekliyor.** Girdi: TL onaylı ürün planı (2026-12-18), A1 satırı, K1, K10 ve
güvenlik bölümü.

## Sayfa 1 — TL için

- **TL isteği (A1):** "Genel sohbet yetenekleri: kod çalıştırma (kalıcı çalışma alanı), ham dosya yükleme, belge
  araması (kurumun bağladığı koleksiyonlar + kullanıcı ACL), kişisel bellek (kullanıcı tercihi), planla-yürüt; her
  biri kurum anahtarı (K1: hepsi varsayılan açık, web araması kapalı). ADR-037 değişikliği."
- **Amaç:** çalışan Sohbet ekranındaki genel asistana Excel yükler, analiz ettirir, kurum belgelerinde arattırır.
  Kurum yöneticisi her yeteneği Ayarlar'dan ayrı ayrı açar ya da kapatır. Grafik ve sunum anahtarlarının yeri bu işte
  ayrılır; araçlar gelince (SM) bağlanır. Planlama anahtarı PY birleşince bağlanır.
- **Kabul:** (1) Anahtar kapalıyken araç modele verilmez. Dosya ekleme kapalıyken genel sohbete ek gönderilemez:
  düğme görünmez, sunucu reddeder. (2) Açıkken genel sohbette Excel yüklenip analiz ettirilir, üretilen dosya
  indirilir. Aynı konuşmanın sonraki iletisinde çalışma alanı korunur. (3) Belge araması yalnızca kurumun genel
  sohbete bağladığı koleksiyonlarda ve kullanıcının erişebildiği kadarıyla yapılır; bağlı koleksiyon yoksa araç yok.
  (4) Web araması yalnızca kurumun web araması ve genel sohbet anahtarı birlikte açıkken çalışır. (5) Kişisel bellek
  kullanıcının kendi "kapalı" tercihine uyar. (6) API anahtarıyla genel asistan bugünkü gibi yalnızca hesap yapar.
  (7) Anahtarları yalnızca owner/admin değiştirir. Üye anahtarları görür, bağlı koleksiyon listesini görmez.
  Değişiklik denetim kaydına içeriksiz yazılır.
- **Riskli alanlar:** güvenlik ve yetki (kod çalıştırma ve ham dosya bütün çalışanlara açılıyor; belge araması ACL'e
  bağlı → `security`). Kiracı (yeni tablo, RLS). Veri (göç; **mevcut kurumlarda da açık başlar**, K1). Kalite veto
  alanı (genel asistanın talimatı değişir → `ai-quality`). Dış API: yok (yeni yetenekler yalnızca portal sohbetinde).
- **Kapsam dışı:** planla-yürüt yeteneğinin kendisi (PY), grafik ve sunum araçları (SM), yeteneklerin gruba göre
  açılması, genel asistanın API'den kapatılması, sandbox ağ çıkışı (genel sohbette kapalı kalır), yeni kısıt anahtarı.
- **Sorular:**
  - **K1 — Mevcut kurumlar da açık başlasın mı?** Öneri: evet. K1 ile tutarlı. Belge araması koleksiyon bağlanana
    kadar fiilen etkisiz, web araması kapalı. Fiilen açılanlar kod, ham dosya ve bellek (bellek yazımı zaten kullanıcı
    onaylı). Alternatif: göç mevcut kurumlara "kapalı" satırı yazar, yalnızca yeni kurumlar açık başlar.
  - **K2 — PY ile sıra.** Öneri: GY PY'yi beklemeden başlar. Göç planlama anahtarını da ekler. Bağlama (adım 7) PY
    birleşince yapılır: açık → PY'nin "Gerektiğinde" kipi. Alternatif: GY, PY birleşene kadar bekler. Reddedilen:
    bugünkü `write_todos`'u bağlamak. Her genel sohbet çağrısına yaklaşık 2 bin jeton ekler (`run_layers.plan_layer`
    ölçümü).
  - **K3 — Sandbox kapasitesi.** Kurum başına aynı anda 4 sandbox ve 20 kalıcı alan var (24 saat). Kod çalıştırma
    bütün çalışanlara açılınca kota dolabilir. Öneri: kısıtlar aynen kalır, dolunca bugünkü "biraz sonra tekrar dene"
    hatası verilir. Kurum değeri panelden artırır, değerler sondaki sunucu ölçümünde gözden geçirilir. Alternatif: kota
    dolunca genel sohbet kalıcı olmayan alanla çalışır (sandbox modülünde yeni kod; kullanıcıya söylenir).
- **Adım → sahip:** 0 frontend-engineer (hata iletisi) · 1 platform-engineer (göç, ayar, uçlar) · 2 platform-engineer
  (sohbet çağrısı) · 3 agent-engineer (genel asistan tanımı; `ai-quality` danışılır) · 4 platform-engineer (eski
  okuma yolunu kaldırma) · 5 frontend-engineer (koleksiyon seçicinin taşınması) · 6 frontend-engineer (panel ve sohbet
  ekranı) · 7 agent-engineer + frontend-engineer (planlama, PY'den sonra) · teslim: reviewer, auditor, security,
  ai-quality · ölçüm: TL, sunucuda, sonda.
- **Risk:** orta. Yetenekler bugün asistanlarda çalışan kodla açılıyor, yeni araç yok. Risk, kapasitede (K3) ve
  talimat kalitesindedir (ölçüm sonda).

## Teknik ek

### Bugün (ölçüldü, HEAD 0f321a45)

- **Tanım:** `backend/modules/harness/domain/assistant.py:149-182`. `GENERAL_ASSISTANT` sabittir: `tools=("calculate",)`,
  `require_sources=False`. Talimatta "Kurumun dokümanlarına erişimin yok" satırı var. `general_assistant(instructions)`
  yalnızca kurum talimatını ekler. `code_exec`, `user_memory`, `planning` varsayılanda (kapalı).
- **Çözümleme:** `modules/harness/services/assistant_resolver.py:84-90` `_general`. Gömme ve telefon reddedilir,
  `self._store.general(tenant)` → `(enabled, instructions)` okunur ve koleksiyon `()` döner. **API anahtarı
  reddedilmez.** `assistant:general-assistant` `/v1` yolunda çözülür, ama docs/03'te belgelenmemiş (dış API notu
  aşağıda).
- **Sözleşme:** `modules/studio/contract/assistants.py:116` `AssistantCatalog.general -> tuple[bool, str]`
  (`PgAssistantCatalog`, `pg_assistant_catalog.py:57`). `GeneralAssistantLookup.get -> GeneralAssistantSettings`
  (`contract/records.py:270`; `enabled`, `instructions`, `changed_by`, `changed_at`). Bu sözleşmeyi conversations
  (`chat_calls.py:154`) ve platform (`services/tenant.py:31`, yalnızca `enabled`) okur.
- **Sohbet çağrısı:** `modules/conversations/services/chat_calls.py:151-157` `ChatCalls.general`, `groups=()` ile
  çağırır. Anahtar hiçbir koleksiyonu göremez. `services/conversations.py:90-91` ve `:109-110`'da genel dala
  `workspace` geçmez, asistan dalı ise `workspace=planned` geçer (ADR-053). `ChatService.ask_general` ve
  `stream_general`'da (`contract/services.py:51,68`) `workspace` parametresi yok.
- **Araç kurulumu:** `modules/harness/services/tool_setup.py:83` `code_tools_allowed(assistant_code_exec=…)`. Ham ek
  yalnızca portal sohbetinde ve `raw_key` varsa `input/` altına iner (`:97-101`). Kalıcı alan yalnızca kök çalıştırmada
  açılır (`:107-113`). Web araması (`:148-159`) dört koşul ister: kurulum, tanımda `web_search`, kanal ve
  `Limit.WEB_SEARCH_ALLOWED` (varsayılan 0).
- **WA main'de:** `git merge-base --is-ancestor claude/wa HEAD` doğru. `BUILTIN_TOOLS` içinde `web_search` var
  (`studio/contract/definition.py:24`). Görev özetindeki "WA main'de değil" bilgisi eski. Web anahtarı bu işte bağlanır.
- **Bellek:** `harness/services/long_memory.py:237-262` `open_memory`. Şunları ister: tanımda `user_memory`, portal
  sohbeti, `Limit.MEMORY_ENABLED` (limits.toml 1) ve kullanıcının `settings_namespace` "off" tercihinin olmaması. Ad
  alanı (kullanıcı, asistan kısa adı) olduğu için genel sohbetin notları ayrı tutulur.
- **Ek yükleme:** `apps/portal_api/api/conversations/general_chat.py:42-52`. `raw=true` hedefe bakmadan ham dosyayı
  saklar (`attachments.py:42-55`, `chat_attachment_raw_ttl_h` 24). Hedefe göre karar ön yüzde verilir:
  `frontend/src/features/conversations/components/chat-home.tsx:241` `rawUpload={!!current?.code_exec}`. Genel
  hedefte `current` yok, sonuç false.
- **Kurum ayarı:** göç `0028`, `tenant_general_assistant (tenant_id PK, enabled, instructions, changed_by,
  changed_at)`, RLS + FORCE. Satır yoksa açık sayılır. Sahibi studio (ANAYASA §2). Uçlar
  `apps/portal_api/api/studio/tenant_settings.py:38-51` (GET `CHAT_USE`, PUT `ASSISTANTS_MANAGE`; `access_map.py:247-248`).
  Şema `api/studio/schemas.py:19-38`. Servis `modules/studio/services/settings.py` (denetim
  `general_assistant.changed`, içeriksiz). Ön yüz `features/tenant/components/general-assistant-settings.tsx` (116
  satır, `useState`).
- **Koleksiyon bağı deseni:** `assistant_collections` (FK `collections` CASCADE) ve outbox tüketicisi
  `studio/workflows/events.py::_unlink`. `Library.visible_collections` arşivdekini ve ACL dışını eler
  (`knowledge/adapters/pg_library.py:17-22`). `chat_calls._assistant_groups` koleksiyon kuralıyla (`search_groups`)
  aynıdır.
- **Kapasite:** `infra/limits.toml` `sandbox_concurrency = 4`, `sandbox_workspaces_per_tenant = 20`,
  `sandbox_workspace_ttl_min = 1440`. Kota dolunca `sandbox_busy` 429 döner (`sandbox/adapters/k8s_cluster.py:271`).
- Son göç `0120_wa_web_search_usage.py`. PY, SM ve OS dallarında henüz commit yok (`claude/py`, `claude/sm`,
  `claude/os` = HEAD).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kod çalıştırma | `ToolSetup.code_tools` + `AssistantDefinition.code_exec` + `WorkspaceSpec` (ADR-042, ADR-053); yeni araç | Var olan yol. Genel tanımda `code_exec` anahtardan gelir, çağrıya `workspace` geçirilir. `code_network` kapalı kalır. |
| Ham dosya | `upload_for_sandbox` + `raw=true` + `code_tools` girdileri; genel sohbete ayrı uç | Var olan uç. Ön yüz genel hedefte de `raw` ister (kod ve dosya açıkken). Sunucu, kapalı anahtarda genel hedefe ek bağlamayı reddeder. |
| Belge araması | `Library.visible_collections` + `_assistant_groups` + `search_documents`/`list_documents`/`get_document`; RM `retrieval_mode` | Var olan yol, asistanla aynı ACL kuralı. Genel sohbette `routed` kipi kullanılır. `auto` her iletide ön arama yapar ("merhaba"da bile; RM dersi), bu genel sohbette gecikme demektir. |
| Koleksiyon bağını saklama | `uuid[]` sütun; JSONB; `assistant_collections` deseni (ayrı tablo + FK CASCADE + `_unlink`) | Ayrı tablo seçildi. Silinen koleksiyon FK ile ve olayla temizlenir; desen ve testleri zaten var. |
| Anahtarları saklama | `infra/limits.toml` anahtarı; JSONB harita; `tenant_general_assistant`'a boolean sütun | Sütun seçildi. Bunlar kısıt değil, genel asistanın ürün ayarı (studio). Tipli olur, varsayılanı göçte görünür. limits.toml sayısal kısıtlar ve kurum çapında bayraklar içindir. |
| Kişisel bellek | `open_memory` + kullanıcının "off" tercihi + `MEMORY_ENABLED` | Var olan yol. Genel tanımda `user_memory` anahtardan gelir; kullanıcının tercihi ve kurum kısıtı aynen geçerli. |
| Web araması | `WebSearchTool` + `web_search_allowed` + `Limit.WEB_SEARCH_ALLOWED` (WA, ADR-107) | Var olan yol. Genel tanıma `web_search` aracı yalnızca anahtar açıksa eklenir, kurum bayrağı ayrıca gerekir. |
| Planlama | Bugünkü `planning` (`TodoListMiddleware`); PY plan kipi | PY'nin kipi kullanılacak (K2). Bugünkü katman her çağrıya ~2 bin jeton ekliyor. |
| Grafik, sunum | SM araçları | Yalnızca anahtar sütunu eklenir. Bağlama ve panel satırı SM'de (tek göç, varsayılan tek yerde). |
| Panelde koleksiyon seçimi | `features/assistants/components/collection-picker.tsx::CollectionPicker` | Yeniden kullanılır. Özellikler birbirini içe aktaramaz, bu yüzden `components/shared`'e davranışsız taşınır (§4.1, §4.2.12). |
| Ayar formu | `useState` (bugün); react-hook-form + zod | Alan sayısı 2'den 10'a çıkıyor, bu bir veri girişi formu → react-hook-form + zod (`frontend-gates`). |

Yeni kütüphane, servis ya da kısıt anahtarı yok. Model rolü `strong` aynen kalır.

**Yama şüphesi:** yok. Talimat, bugünkü `general_assistant()` deseniyle (temel metin + koşullu bölümler) kurulur.
Yeni ara katman ya da çerçeve dışı yol yok.

### Modül, sözleşme ve şema taslağı (alan düzeyi)

- **Göç (studio, platform-engineer göç başı):** `tenant_general_assistant`'a şu sütunlar eklenir:
  - `code_exec`, `file_upload`, `documents`, `user_memory`, `planning`, `charts`, `presentations`: `boolean NOT NULL
    DEFAULT true`;
  - `web_search`: `boolean NOT NULL DEFAULT false`.

  Yeni tablo `general_assistant_collections (tenant_id, collection_id)`: PK ikisi; FK `tenants` CASCADE, FK
  `collections (tenant_id, id)` CASCADE; RLS + FORCE, `assistant_collections` ile aynı politika. agent-service okur,
  portal-api yazar. Satırsız kurum kod varsayılanını alır (dataclass), satırlı kurum sütun varsayılanını. İkisi de K1
  ile aynı. K1 alternatifi seçilirse göç, mevcut her kuruma kapalı değerli satır yazar. Geri alma: sütunlar ve tablo
  düşer. `down_revision` commit anında güncel başa bağlanır (PY ve SM de göç yazabilir).
- **studio sözleşmesi:** `GeneralAssistantSettings`'e sekiz anahtar ve `collection_ids` eklenir (ekleme). Yeni okuma
  yöntemi `AssistantCatalog.general_settings(tenant)` → `GeneralAssistantSettings`. Eski `general()` adım 4'te
  kaldırılır (ekle → geç → kaldır). Anahtar adları sözleşmede tek yerde, değer kümesi `StrEnum`'u olarak durur (ön
  yüz ve harness aynı adı kullanır).
- **Portal uçları (dış değil):**
  - `GET /tenants/me/general-assistant` (`CHAT_USE`) sekiz anahtarı döner. Çıkış alanları ilk adımda **varsayılan
    değersiz** `bool | None = None` olur (openapi-typescript `defaultNonNullable`; tüketici derlemesi kırılmasın).
    Daraltılmayacak, çünkü panel ve sohbet ekranı `None`'u kod varsayılanıyla okur ve tek tüketici ön yüzdür.
  - `PUT` aynı alanları isteğe bağlı alır; `None` "değişmez" demektir.
  - Yeni `GET` ve `PUT /tenants/me/general-assistant/collections` (`ASSISTANTS_MANAGE`), `{collection_ids}`. Üye bağlı
    koleksiyon listesini görmez. Doğrulama: kiracıda var ve etkin, `clean_collection_ids` sınırı; asistan kaydıyla
    aynı hata kodları.
  - `access_map.py`'ye iki satır eklenir.
- **Yeni hata kodu:** `general_attachments_disabled` 403: genel sohbette dosya ekleme kapalıyken `attachment_ids`
  gönderildi. docs/03 hata tablosuna ve `frontend/src/lib/errors.ts`'e eklenir.
- **conversations:** `ChatCalls.general` kurumun bağlı koleksiyonlarını okur. `documents` açıksa gruplar
  `_assistant_groups(actor, collections)` olur, kapalıysa bugünkü gibi `()`. `ChatService.ask_general` ve
  `stream_general` `workspace` alır, genel dal `planned`'ı geçirir. `_prepare` genel hedefte `file_upload` kapalıysa
  eki reddeder.
- **harness:** `general_assistant(settings, *, portal: bool)` tanımı anahtarlardan kurar:
  - araçlar: `calculate`; `documents` açık ve görünür koleksiyon varsa üç belge aracı; `web_search` açıksa web aracı;
  - bayraklar: `code_exec`, `user_memory`; `retrieval_mode=routed`;
  - talimat bölümleri yeteneğe göre: belge yoksa "erişimin yok" satırı kalır; belge varsa "ara, [n] ile kaynak ver";
    kod varsa `CODE_ENVIRONMENT` zaten ortam bölümünden gelir.

  `portal=False` (API anahtarı, görev) bugünkü tanımdır (yalnızca `calculate`). `_general` artık `general_settings`'i
  okur. Portal sohbetinde koleksiyonlar `visible_collections(tenant, caller.user_groups, bağlı)` ile süzülür.
  `require_sources=False` kalır (genel bilgi serbest).
- **Denetim:** `general_assistant.changed` ayrıntısı anahtar durumlarını ve koleksiyon sayısını yazar. Talimat metni
  ve koleksiyon adı yazılmaz.

### Çok kiracılık ve güvenlik

- Yeni tablo `tenant_id` + RLS + FORCE ile korunur. Başka kurumun koleksiyon kimliği PUT'ta reddedilir (kiracı
  süzgeci ve FK). Testte iki kiracılı kontrol yapılır.
- Belge araması kullanıcıyı aşmaz. Portal anahtarı `narrows_by_groups`'tur, bağlı ∩ kullanıcının görebildiği
  kesişimi aranır. Modül yöneticisi koleksiyonun tamamını görür (asistanla aynı `search_groups` kuralı).
- Kod çalıştırma ağsızdır. Ham ek yalnızca o kullanıcının o konuşmasındaki sandbox'a girer (bugünkü kural). Kalıcı
  alan yalnızca kök çalıştırmadadır.
- Web ve belge birlikte açıkken belge içeriği arama sorgusuna girebilir. Sorgu WA maskeleyicisinden geçer (ADR-107).
  Varsayılan kapalı. `security` tasarımda bakar.
- Bellek yazımı onaylıdır (AM5), kullanıcı kapatabilir. Kullanıcı silinince notları silinir (`_forget_user_memory`,
  aynen).
- Bilinen ve değişmeyen durum: `raw=true` yüklemesi hedefe bakmaz (bugün de öyle). Kapalı anahtarda ham dosya modele
  ya da sandbox'a gitmez, 24 saatte süpürülür.

### Dış API

`/v1/chat/completions` ve `/v1/runs` `assistant:general-assistant`'ı bugün reddetmiyor (belgelenmemiş yol).
Yeni yetenekler yalnızca portal sohbet anahtarına verilir, API anahtarı bugünkü tanımı alır (kabul 6, test). Dış
şema, hata kodu ve HTTP durumu değişmez. `public-api-engineer` gerekmez. Yolu kapatmak ayrı iştir (kapsam dışı).

### Etki haritası (§10, ADR-102 madde 4)

| Tüketici | Etki | Adım |
|---|---|---|
| `AssistantCatalog.general` (studio sözleşmesi) → `assistant_resolver._general`; sahte `Store` (`tests/modules/harness/test_agent_runner.py:161`, `test_phone_caller.py`, `test_tool_results.py`); `tests/contracts/studio/test_assistant_catalog.py` | Yeni yöntem eklenir (1), tüketici geçer (3), eskisi kalkar (4) | 1, 3, 4 |
| `GeneralAssistantSettings` (ekleme) → `pg_general_assistant.py`, `services/settings.py`, `tests/contracts/studio/fakes/general_assistant.py`, `tests/contracts/world.py:215`, `platform/services/tenant.py:31` (yalnızca `enabled`, değişmez) | Alan ekleme | 1 |
| `ChatCalls.general`, `ChatService.ask_general/stream_general` → `conversations.py:91,110`; `tests/contracts/conversations/test_chat.py`, `tests/portal_api/api/test_general_chat_api.py` | Gruplar, çalışma alanı, ek reddi | 2 |
| `general_assistant()`, `GENERAL_ASSISTANT` → resolver; `test_agent_runner.py`, `test_tool_results.py`, `test_phone_caller.py`; docs/07:186-189 | Tanım anahtarlardan kurulur | 3 |
| `GeneralAssistantOut/In` → `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya), `features/tenant/{types.ts,api.ts,hooks/use-tenant.ts}`, `general-assistant-settings(.test).tsx`; `tests/test_openapi_contract.py` | Yalnızca ekleme, `?:` alanlar | 1, 6 |
| `studio/workflows/events.py::_unlink` | Yeni tabloyu da temizler (DBOS adı değişmez) | 1 |
| `access_map.py` | İki satır; erişim haritası testi hedefli koşuya girer | 1 |
| `CollectionPicker` taşıması → `features/assistants/components/{wizard/step-basics.tsx,assistant-mode.tsx,…}` (`git grep CollectionPicker`) | Yalnızca içe aktarma yolu değişir | 5 |
| `chat-home.tsx:241` `rawUpload`, ek düğmesi; `routes/_app/chat.tsx` | Genel hedefte anahtardan | 6 |
| `frontend/e2e/{analytics,runs}.spec.ts` (genel asistan adı geçiyor) | Davranış değişmez; E2E yalnızca TL isterse | — |
| OS ölçüm setleri (paralel plan): genel sohbetin taban davranışı | Talimat değişir; ölçüm sonda, sunucuda | TL |

### Adımlar

0. **frontend-engineer.** `frontend/src/lib/errors.ts`'e `general_attachments_disabled` Türkçe iletisi eklenir
   (kaynaktan önce; `errors.test.ts` docs/03'ten okur). Test: `npx vitest run src/lib/errors.test.ts`, `tsc -b`.
1. **platform-engineer (göç başı).** Göç `0121`, studio sözleşmesi, depo, servis, `_unlink`, portal uçları,
   `access_map`, docs/02 ve docs/03 (uçlar), `npm run gen:api`. Test (§9): göç geri alma (otomatik), RLS ve iki
   kiracı (`tests/db/test_general_assistant.py`), sözleşme testi sahte ve Postgres ile (`tests/contracts/studio`), API
   (üye GET koleksiyon 403, PUT izin, başka kurumun koleksiyonu reddedilir, denetim içeriksiz). Kaynak commit'inde ön
   yüz `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil olmalı.
2. **platform-engineer.** conversations: genel çağrı grupları, `workspace`, ek reddi ve docs/03 hata satırı. Test:
   `tests/contracts/conversations`, `test_general_chat_api.py`: (a) belge kapalı → gruplar boş, (b) açık → kullanıcının
   grupları, (c) `hisar_workspace` var, (d) ek kapalı → 403.
3. **agent-engineer** (`ai-quality` talimat metnine danışılır). `general_assistant(settings, portal)`, `_general`,
   docs/07 satırı. Test (`tests/modules/harness`): her anahtar kapalıyken modele giden araç listesinde araç yok
   (kabul 1). Açıkken genel sohbette ham ek sahte sandbox'ta `input/` altında, kalıcı alan kimliği konuşma (kabul 2,
   birim). Bağlı ∩ görünür koleksiyon, grubu olmayan kullanıcı belgeyi görmez (kabul 3). Web iki bayrak (kabul 4).
   Kullanıcı "off" → bellek yok (kabul 5). API anahtarı → yalnızca `calculate` (kabul 6).
4. **platform-engineer.** Eski `AssistantCatalog.general` ve Postgres karşılığı kaldırılır. `git grep "\.general("`
   boş olmalı.
5. **frontend-engineer (davranışsız taşıma).** `CollectionPicker` (ve seçim kancası) `components/shared` /
   `lib/collections`'a taşınır. Test: `npx vitest run src/features/assistants`, `tsc -b`.
6. **frontend-engineer.** Ayarlar paneli (react-hook-form + zod): anahtarlar, koleksiyon seçimi (yalnızca
   `assistants.manage` izni olana, `can()`), web anahtarının yanında kurum web araması kapalıysa not
   (`useTenantLimits`). Sohbet ekranı: genel hedefte `rawUpload` = kod ve dosya açık, dosya kapalıysa ek düğmesi yok.
   docs/10. Test: panel dört durum ve kaydetme, sohbet ekranı genel hedefte `raw` isteği (vitest). Görsel kontrol
   tarayıcıda.
7. **PY birleşince (K2).** 7a agent-engineer: `planning` anahtarı PY'nin kipine bağlanır (açık → Gerektiğinde), kapalı
   → plan aracı verilmez (test). 7b frontend-engineer: panel satırı.

Aynı aşamada aynı dosya iki ajana verilmez. 3 ve 5 paralel koşabilir (ayrı dosyalar). 4, 3'ten sonra gelir.

### Doğrulama

Adım başına hedefli testler ve ilgili ruff, `tsc -b`, prettier. Kabul 1 ve 3–6 testlerinde bugünkü kodda kırmızı
örnek alınır ve rapora yazılır. Teslimden önce tam takım tek kez koşar. Kabul 2'nin uçtan uca denemesi (gerçek
sandbox ve Excel) TL'dedir: yerelde ya da sunucuda, E2E değil. Talimat kalitesi ve genel sohbet gecikmesi sonda
sunucuda güçlü modelle ölçülür (OS seti).

### ADR

ADR-037 değişikliği: `docs/planlar/GY-ekler.md` (harfiyen taslak; yürürlük TL onaylı commit ve anayasa değişikliği
incelemesiyle). Anayasa ve `.claude` değişmez.

### Çakışmalar (PY / SM / OS)

- **PY:** `harness/domain/assistant.py` ve `assistant_resolver.py`'ye dokunabilir. GY adım 3, PY birleştikten sonra
  güncel başta yazılır ya da yönetici iki işi aynı aşamada aynı dosyaya vermez. Göç numarası commit anında bağlanır.
- **SM:** `charts` ve `presentations` sütunları GY'de eklenir. SM yalnızca harness bağlamasını ve panel satırını yazar,
  göç yazmaz.
- **OS:** genel sohbet setinin tabanı GY ile değişir (araçlar, talimat). Ölçüm GY'den sonra koşulur.

### İzleme

| İstek | Madde |
|---|---|
| "kod çalıştırma (kalıcı çalışma alanı)" | Adım 2 (`workspace`), 3 (`code_exec`); K3 |
| "ham dosya yükleme" | Adım 2 (ek reddi), 6 (`rawUpload`); kabul 2 |
| "belge araması (kurumun bağladığı koleksiyonlar + kullanıcı ACL)" | Göç (yeni tablo), adım 1–3; kabul 3 |
| "kişisel bellek (kullanıcı tercihi)" | Adım 3 (`user_memory`, kullanıcı "off"); kabul 5 |
| "planla-yürüt" | K2, adım 7 |
| "her biri kurum anahtarı … hepsi varsayılan açık, web araması kapalı" | Göç varsayılanları, adım 1 ve 6; K1 |
| "anahtar kapalıyken araç modele verilmez; açıkken genel sohbette Excel yüklenip analiz ettirilir" | Kabul 1–2, adım 3 testleri, doğrulama |
| Grafik ve sunum anahtarının yeri | Göç sütunları; Çakışmalar › SM |
| "ADR-037 değişikliği" (K10) | `GY-ekler.md` |
| Güvenlik bölümü (ACL, RLS, içerik loglanmaz, veto) | Çok kiracılık ve güvenlik; riskli alanlar; teslimde `security` |
