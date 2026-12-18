# GY — Genel sohbet yetenekleri (A1): kod, ham dosya, belge araması, bellek, web, planlama, grafik, sunum; her biri kurum anahtarı

**Durum: sürüm 2 (2026-12-18), TL onayı bekliyor.** Sürüm 1 (`385f419d`) TL onaylıydı; tasarım kapısı YENİDEN dedi,
security Veto YOK (koşullu, 1–9). Kayıt: `docs/denetim/2026-12-18-gy.md` §2–§3. Bu sürüm altı bulguyu, yedi teslim
notunu ve dokuz koşulu işler (aşağıda › Tasarım kapısı izleme). Girdi: TL onaylı ürün planı (2026-12-18), A1, K1,
K10, güvenlik bölümü.

## Sayfa 1 — TL için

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
| K1 | Mevcut kurumlar | Sürüm 1'de öneri kabul edildi (`59c9a7e6` §1); düzeltilmiş bilgiyle yeniden sunulur (yukarıda) |
| K2 | PY ile sıra | GY PY'yi beklemez; planlama bağlaması PY'den sonra (adım 8). Reddedilen: bugünkü `write_todos` (çağrı başına ~2 bin jeton) |
| K3 | Sandbox kapasitesi | Kısıtlar aynen; dolunca bugünkü `sandbox_busy`; değerler sondaki sunucu ölçümünde. Reddedilen: kalıcı olmayan alana düşme |

**Yöneticinin ara kararları (2026-12-18, TL'ye raporlanır):**
- Modüller arası FK yok.
- §2 satırı ekte.
- Arama kipi ve kaynak koruması gerekçesiyle yeniden seçildi.
- Bellek kullanıcı başına kapalı başlar.
- `planning`, `charts` ve `presentations` sütunları kendi son adımlarının göçünde eklenir.
- Kabul izinle yazıldı.
- Göç numarası ve göç başını yönetici atar. Paralel aşama için TL kararını kayda yönetici yazar.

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

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kod çalıştırma | `code_tools` + `code_exec` + `WorkspaceSpec` (ADR-042, ADR-053) | Var olan yol. `code_network` ve `browser` genel tanımda sabit kapalı (koşul 3). |
| Ham dosya | `upload_for_sandbox` + `raw=true` | Var olan uç. Kapalı anahtarda yeni ve önceki ekler genel hedefte modele ve sandbox'a gitmez (koşul 4). |
| Belge araması | `visible_collections` + `_assistant_groups` + üç belge aracı | Var olan yol, asistanla aynı ACL kuralı. |
| Arama kipi (kalite veto, ai-quality bu turda) | `always`, `routed`, `auto` (yukarıdaki doğru tanımlarla) | **`auto`.** Genel sohbet iletilerinin çoğu belge istemez: `always` her ilk turda arar (RM'nin "merhaba" dersi), `routed` her ilk turda bir ek model çağrısı (gidiş-dönüş) ekler ve düşünme kipinin kapalı olmasına bağlıdır. `auto` ek çağrı yapmaz; araç açıklaması zaten "kuruma özgü bilgi gerektiren her soruda" der. Bilinen bedeli: model aramadan cevap verebilir (docs/07 14B notu). Karşılığı talimat: "kuruma özgü bilgi sorulursa önce ara, bulamazsan söyle, uydurma." Ölçüm: OS'nin genel sohbet setine kurum belgesi soruları (arama oranı, uydurma) girer; eşiği ai-quality koyar. Eşik geçilmezse `routed`'a geçmek kip değişikliğidir, yeni plan sürümü gerekmez (kapsam aynı, karar ai-quality). |
| Kaynak koruması | `require_sources=True`; `False` | **`False` kalır.** Koruma, belgesiz cevabı sabit "bulunamadı" ile değiştirir. Genel sohbette genel bilgiyle cevap meşru (yazma, çeviri, özet). Belge iddiası `[n]` ile yazılır, kaynaksız `[n]` portalda gösterilmez (docs/07). Uydurma riski talimatla ve ölçümle karşılanır. |
| Koleksiyon bağı | `uuid[]`; JSONB; ayrı tablo, **FK'sız**, `_unlink` + PUT doğrulaması + gösterge (§2, ADR-060) | Ayrı tablo. Yalnızca `tenants` FK'sı. Silinen koleksiyonu `_unlink` temizler, yetim bağ `hisar_dangling_references`'ta görünür. |
| Anahtarlar | limits.toml; JSONB; boolean sütun | Sütun: tipli, studio ürün ayarı. Her sütun onu okuyan adımın göçüyle eklenir (öneri 2). |
| Kişisel bellek | Kurum anahtarı varsayılan kapalı; kullanıcı tercihine yeni alan; yeni tablo | Kurum anahtarı izin verir (varsayılan açık). Kullanıcının genel sohbet bellek tercihi, var olan tercih kaydında yeni bir alan olur (`{"off", "general_chat"}`). Varsayılanı kapalıdır, aynı uçtan değişir. Yeni tablo ya da uç yok. Yazma öbür alanı korur. |
| Web araması | `WebSearchTool` + `WEB_SEARCH_ALLOWED` | Var olan yol; iki anahtar. |
| Planlama / grafik / sunum | PY plan kipi; SM araçları | Kendi son adımlarında bağlanır (8, 9). |
| Panelde koleksiyon seçimi | `CollectionPicker` | `components/shared`'e davranışsız taşınır. Açıklama metni çağırandan gelir. |
| Ayar formu | `useState`; react-hook-form + zod | react-hook-form + zod (veri girişi formu). |

Yeni kütüphane, servis ya da kısıt anahtarı yok. Model rolü `strong`.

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
- **Göç B (adım 8):** `planning boolean NOT NULL DEFAULT true`. **Göç C (adım 9):** `charts`, `presentations`
  aynı biçimde.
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

Değişmeyen bilinen durumlar (TL'ye görünür):
- `raw=true` yüklemesi kapalı anahtarda da 24 saat saklanır; ama modele ya da sandbox'a gitmez.
- Kişi başına sandbox payı yoktur (K3).
- Mevcut kurumlara duyuru TL'dedir (K1).

**Dağıtım notu:** sunucuda göçten sonra `make db-module-roles` koşulur (yeni tablo için `hisar_m_studio` yetkisi).

### Dış API

`/v1` yolunda `assistant:general-assistant` bugünkü tanımı alır (koşul 2). Dış şema, hata kodu ve durum değişmez.
`public-api-engineer` gerekmez. Yeni hata kodu yalnızca portal ucunda.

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
| OS genel sohbet seti | Taban değişir; kurum belgesi soruları eklenir (OS planında, ai-quality) | TL / ai-quality |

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
4. **agent-engineer** (talimat ai-quality'nin tasarım görüşüne göre). Portal genel tanımı ve `_general`; bellek tercihi
   (uç, servis, depo, `open_memory`); docs/07 (tablo satırı ve bellek). `gen:api`. Test (`tests/modules/harness`,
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
9. **SM birleşince.** 9a platform-engineer: göç C, sözleşme ve uç alanı. 9b agent-engineer: SM araçları genel portal
   tanımına anahtarla bağlanır; araç adları SM birleşince ölçülür; kapalı → araç yok (test). 9c frontend-engineer:
   panel satırları. SM planına dokunulmaz.

Aynı aşamada aynı dosya iki ajana verilmez. 4 ve 6 paralel koşabilir. 5, 4'ten sonra. Paralel aşama TL kararını
kayda yönetici yazar. 8 ve 9 ayrı aşamalardır ve teslim kapısı her birinin sonundadır.

### Doğrulama

- Adım başına hedefli testler, ruff (backend ve `../evals ../infra`), `tsc -b`, prettier.
- Kabul 1, 3–6 ve koşul 2–4, 9 için bugünkü kodda kırmızı örnek alınır.
- Teslimden önce tam takım tek kez koşar.
- Kabul 2'nin gerçek sandbox ve Excel denemesi TL'de (E2E değil).
- Talimat, arama kipi ve gecikme sonda sunucuda güçlü modelle ölçülür (OS seti; eşik ai-quality).

### ADR ve anayasa

`docs/planlar/GY-ekler.md` (harfiyen):
- ANAYASA §2 studio satırı (yeni tablo);
- ADR-037 eki;
- ADR-084 eki (genel sohbette kullanıcı başına açılan bellek);
- ADR-042 ve ADR-053'e kısa ek (genel sohbette ham ek ve kalıcı alan).

Yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle. `.claude` değişmez.

### Çakışmalar (PY / SM / OS)

- **PY:** `harness/domain/assistant.py` ve `assistant_resolver.py`'ye dokunabilir. Adım 4, PY ile aynı aşamada aynı
  dosyaya verilmez. Göç numaralarını yönetici atar.
- **SM:** SM planı "genel sohbette araç anahtarı (GY / A1)" diyor. Bağlama GY adım 9'da, SM birleştikten sonra
  yapılır. İki plan artık aynı şeyi söylüyor; SM'ye dokunulmaz.
- **OS:** genel sohbet setinin tabanı GY ile değişiyor. Kurum belgesi soruları (arama kipi ölçümü) OS'ye öneri olarak
  ai-quality üzerinden gider.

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
