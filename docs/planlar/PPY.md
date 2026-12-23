# PPY — Proje paylaşımı, hazır prompt'lar ve daha uzun proje talimatı

**Durum: sürüm 2, plan TL onaylı 2026-12-23 ("Uygundur"), K3 onay** (2026-12-23; sürüm 1 TL onaylıydı, tasarım kapısı YENİDEN dedi). Maket TL onaylı. Kararlar ve görüşler `docs/denetim/2026-12-23-ppy.md` §2–§6. Harfiyen ADR ve anayasa metni `docs/planlar/PPY-ekler.md`. Kod, PJY main'e girdikten sonra başlar.

## Sayfa 1 — TL için

**Sürüm 1'den farklar (karar için bunlar yeter):**
1. **Kişisel bellek:** proje talimatını en son başkası yazdıysa, o kişi projeden çıkarılsa ya da hesabı silinse bile bellek kapalı kalır. Sahip talimatı kendisi değiştirince ve başka düzenleyen kalmayınca açılır.
2. **Anayasada ikinci bir yer (K3, tek yeni soru):** iki tablo adına ek olarak §7.18'e kısa bir istisna gerekiyor. Sürüm 1'de "tek yer §2" demiştim, yanlıştı.
3. **Paylaşımı kapatma:** kurumun paylaşım sınırı 0 yapılırsa var olan bütün paylaşımlar da durur; silinmez, sınır açılınca geri gelir. Zararlı bir talimat yayılırsa acil kapatma budur.
4. **Bilmen gereken sınır:** herkesi kapsayan bir departman varsa, "tüm kuruma açma" izni olmayan biri de projeyi o departmanla paylaşabilir, düzenleme yetkisi bile verebilir. Departmanla paylaşım herkese açık olduğu için bunu engellemiyoruz; belgede ve izin açıklamasında yazacak.
5. **Gizlilik cümlesi:** "sohbetini kimse göremez" yerine "proje sahibi ve paylaşılan kişiler sohbetini görmez" yazılır. Kendi isteğinle paylaştığın geri bildirim ve sesli görüşme yazısı bugünkü kurallarıyla sürer.

- **TL isteği (2026-12-23, aynen):** "Pyj'ye paylaşma özelliği eklemek istiyorum. İnsanlar projelerini kurum içinde ki arkadaşları ile ile can view, can edit veya tüm kurum içine public paylaşabilsin. Paylaşırken kişi veya departman seçebilsin. Ayrıca proje özelinde talimatlar ( promptlar )ekleyebilsin projeye" · "4000 çok az bunu artır ayrıca".
- **Amaç:** proje ekiple kullanılabilsin; sık kullanılan istekler projede hazır dursun; proje talimatı daha uzun yazılabilsin. Sohbetler kişiye özel kalır.
- **İki aşama; her biri tek başına teslim edilir.** Aşama 1: uzun talimat, hazır prompt'lar, PJY'den kalan küçük düzeltmeler (paylaşım yok, risk düşük). Aşama 2: paylaşım.
- **Kabul 1 — talimat (A1):** talimat **20.000 karaktere** kadar yazılır (bugün 4.000). Sayaç ve "Tümünü oku" maketteki gibi; sınır aşılınca metin kesilmez, Kaydet kapanır. Metnin tamamı güvenlik denetiminden geçer.
- **Kabul 2 — hazır prompt'lar (A1):** proje sayfasında ad + metin olarak eklenir, düzenlenir, silinir. Listeden ya da "+" menüsünden seçilince yazma kutusuna gelir, kendiliğinden gönderilmez, kutudaki yazıyı silmez. Projede en çok 20 prompt; uzunluğu tek iletinin sınırı kadar.
- **Kabul 3 — paylaşım (A2):** proje sahibi kişi ya da departman seçip "Görüntüleyebilir" / "Düzenleyebilir" verir. İzni olan sahip projeyi tüm kuruma (yalnızca görüntüleme) açar; izin başta sahip ve yönetici rollerindedir. Üç sekme, üç yetkili proje sayfası ve onay metinleri maketteki gibi.
- **Kabul 4 — gizlilik (A2):** proje sahibi ve paylaşılan kişiler birbirinin sohbetini görmez; yöneticinin yetkisi bugünkü gibidir, artmaz. Yetkisi olmayan için proje "bulunamadı"dır. Kişi araması yalnızca e-posta ve departman gösterir.
- **Kabul 5 — paylaşımın bitmesi (A2):** paylaşım kalkınca kişinin bir sonraki iletisine proje talimatı eklenmez, sohbeti kendi geçmişinde bir notla kalır. Proje ya da sahibin hesabı silinince de başkalarının sohbetleri notsuz, sıradan sohbet olarak kalır; sahibin kendi proje sohbetleri silinir.
- **Kabul 6 — aynı anda düzenleme (A2):** iki kişi aynı anda kaydederse ikincisi uyarılır, yazdığı metin kaybolmaz, ötekinin değişikliği ezilmez.
- **Riskli alanlar:** güvenlik ve yetki (başkasının yazdığı talimat benim sohbetime girer), kişisel veri (kişi araması), veri (iki göç), modüller arası sözleşme, kalite veto alanı (istem metni ve ölçüm seti). Dış API yok.
- **Maketten farklar:** (1) paylaşımı kalkan sohbetteki notta proje adı yazılmaz; ad sonradan değişmiş olabilir ve artık görmemesi gerekir. (2) Gizlilik cümleleri fark 5'teki gibi. (3) "Verilerin nasıl saklanır" bağlantısı yazma kutusunun altında kalır.
- **Kapsam dışı:** paylaşım bildirimi / e-postası, sahipliği devretme, "tüm kurum düzenleyebilir", proje dosyaları, asistan sohbetinde proje, E2E.
- **K3 — Anayasanın yetki maddesine (§7.18) bu istisna eklensin mi?** Madde bugün "erişimi yalnızca yetkili yönetici değiştirir, yönetici izni her şeyi kapsar" der; projede ise erişimi sahibi verir ve yönetici göremez. **Öneri: evet.** Cümle: "**Kişisel kayıt (ADR-110 Ek 1):** kişisel proje kurum kaynağı değildir; erişimini yalnızca sahibi, kişiye ya da gruba verir; hiçbir modül izni (yönetici dahil) onu kapsamaz; tüm kuruma açmak ayrı izin ister. Kurum kaynaklarının kuralı aynen geçerlidir." Alternatif: yalnızca Aşama 1 yapılır, paylaşım yapılmaz.
- **Verilmiş kararlar (TL, kayıt §4):** K1: §2'ye iki tablo adı. K2: başkasının yazabildiği projede bellek kapalı.
- **Adım → sahip:** 0 yönetici (ADR eki, §2) · A1: 1 frontend, 2 platform (sınırın yeni değeri devops), 3 frontend, 4 ai-quality, 5 kapı · A2: 6 frontend, 7 platform, 8 agent, 9 platform, 10 frontend, 11 ai-quality, 12 kapı · 13 TL (sunucuda ölçüm). Tasarım turuna auditor, security ve ai-quality birlikte bakar.
- **Risk:** A1 düşük, A2 orta. 20.000 karakterlik talimat her cevaba yaklaşık 7.000 jeton ekler; kısa talimatın maliyeti değişmez.

## Teknik ek

### Bugün (ölçüldü, HEAD 69651427; PJY henüz main'de değil)

- **Proje deposu:** `modules/conversations/adapters/pg_projects.py`; bütün sorgular `user_id = :u`. Servis `services/projects.py::ProjectService`; tur kararı `services/project_turn.py::{owned_project, project_turn}`, tüketicisi `services/conversations.py` (`list`, `_prepare`, `_require_project`). Talimat her turda güncel kayıttan okunuyor; yetkinin her turda denetlenmesi aynı yere girer.
- **Bağ:** `conversations_project` FK'si `(tenant_id, user_id, project_id)` → `projects`, `ON DELETE CASCADE` (göç 0128:47-49). Başkası projede sohbet açamaz; proje silinince bağlı bütün sohbetler gider.
- **4.000 sınırı:** `infra/limits.toml:220`; `hisar_core/limits/catalog.py:328` (0–4000); CHECK göç 0128:34; `conversations/contract/records.py:66` `PROJECT_INSTRUCTIONS_MAX`; bundan türeyen `schemas.py` tavanı, `domain/project.py:25`, harness `run_context.py:110` ve `assistant_resolver.py:118`; ön yüz `lib/tenant-limits/defaults.ts:41`; docs/02, 03, 07, 11.
- **Bağlam ölçümü** (yerel Qwen2.5 14B, maketin uzun Türkçe talimatı): 4.000 karakter = 1.416 jeton, 20.000 karakter = **7.050 jeton** (≈ 2,8 karakter/jeton). Qwen4'ün jetonlayıcısıyla ölçülmedi. Harness sayacı temkinli (3 karakter/jeton): ≈ 6.700. Girdi tavanı `request_input_tokens` 100.000 → payı %7; önek önbelleği açık (`models.toml`). Talimat plan taslağına ve alt görevlere de geçer (docs/07). Yerel modelde bağlam 16.384: payı %43, soğuk okuma 89 sn; uzun talimat yerelde denenmez.
- **Koruma sınırı:** `guard_check_max_chars` 20.000. **Boşluk:** yargıca giden metin `JUDGE_MAX_CHARS` = 6.000 ile kırpılıyor (`guard/domain/segments.py::judge_excerpt`: baştan ve sondan yarım). Bugünkü 4.000 sığıyor; 20.000'de ortadaki 14.000 karakter anlamsal denetimden geçmeden sistem istemine girerdi. Kural katmanı bütün metne bakıyor. Yargıç süresi 3 sn, portal → guard-service 15 sn (`apps/shared/config.py:80`).
- **Kısıt değerleri:** `limits` tablosu yalnızca kuruma özel değeri tutar (`limits/pg_store.py`), gerisi `limits.toml`'dan okunur. `limits-sync` yalnızca `team_*` hız sınırlarını LiteLLM'e yazar, bu anahtarla ilgisi yok.
- **Kişi / grup:** `GET /users` ve `GET /settings/groups` `platform.users.view` ister (owner, admin). `User`'da ad yok, e-posta var. Etkin gruplar üst yollarıyla açılmış gelir (`org_token.py:117`, `resource_access.effective_groups`). Kişinin grupları `users.groups` izdüşümünde.
- **Grup silme:** `platform/services/groups.py::delete` her modülün `GroupReferences`'ını aynı işlemde sayar ve temizler. `granted()` yöneticinin kişi › Kaynaklar ekranına **kayıt adını** verir (`services/roles.py:167`): proje oraya girerse gizlilik bozulur.
- **Kilit deseni:** `UPDATE … WHERE version = :v` → 409 (`knowledge/adapters/pg_documents.py::new_version`, `document_conflict`). `If-Match` kullanan uç yok.
- **Genel sohbetin dışarı yolu:** kod ağsız, tarayıcı yok, bağlı sistem aracı yok (`portal_general_assistant`); resim CSP'si `'self' data:`. Kişisel bellek kişi açtıysa var (`remember_user`, onaysız yazar).
- **Ölçüm:** `evals/projects` 20 senaryo (A6 B6 C6 D2; D 2.500–3.000 karakter). `evals/reports/`'ta sunucu raporu yok: KPA-1'in kabul ölçümü hâlâ bekliyor.
- **Göç başı:** 0129. **Ön deneme:** PostgreSQL 16'da (testcontainers ile aynı imaj) `ON DELETE SET NULL (project_id)` + FORCE RLS; sahip silinince projesi ve sohbeti gitti, öteki kişinin sohbeti `project_id` boş olarak kaldı.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Paylaşım kaydı | ADR-092 dizi sütunları (`view_groups`…) / ayrı tablo / Keycloak yetkilendirme servisi | Ayrı tablo `project_shares`. Kişi de özne: dizide yabancı anahtar olmaz, silinen kişinin temizliği elle yazılırdı. Keycloak UMA yığında kullanılmıyor, sohbet başına ağ çağrısı getirir. |
| Grup ağacı ve temizliği | kendi kuralımız / `effective_groups`, `GroupReferences`, `group_refs_sql.IN_TREE` | Var olanlar. `RESOURCES`'a girmez: o defter kademe **sütunlarını** listeler (testi `text[]` ister). `granted()` boş döner, `sole_use` 0 (boş paylaşım = kimse). |
| Sohbet–proje bağı | uygulamada boşaltma / olay / FK `SET NULL (sütun)` | FK. PostgreSQL 15+ yeteneği, ölçüldü; kişi silinmesi dahil her yolda çalışır. |
| Aynı anda düzenleme | `If-Match` / `updated_at` / `version` | `version`; `document_conflict` deseni. İkinci bir düzen kurulmaz. |
| Talimatı başkasının yazdığını bilmek | son yazarın kimliği / evet-hayır alanı | Evet-hayır alanı: yazarın hesabı silinince bozulmaz ve ek kişisel veri tutmaz. |
| Uzun metnin yargılanması | `JUDGE_MAX_CHARS`'ı büyütmek / çağıranın bölüp ayrı ayrı sorması / guard'ın pencere pencere sorması | Guard'da pencereler (6.000, 1.300 örtüşme; 20.000 karakter = 1 + ⌈14.000 / 4.700⌉ = 4 paralel çağrı). Büyütmek bütün sohbet iletilerinin maliyetini ve süresini değiştirir. Çağıranda bölmek kural ve maske eşleşmelerini sınırda keser. |
| Kişi araması | `GET /users`'ı açmak / Keycloak arama / dar uç | Dar uç; `users` izdüşümünden, yalnızca e-posta ve grup yolu. Keycloak'a her tuşta istek gitmez. |
| Hız sınırı | yeni / `RateBucket` | `RateBucket`, değer kısıttan. |
| Prompt uzunluğu | yeni kısıt / `chat_message_max_chars` | Var olan: metin zaten ileti olarak gidiyor (onaylı varsayım). |
| Arayüz | yeni kütüphane / `target-combobox`, `confirm-dialog`, `side-panel`, `empty-state`, shadcn Tabs | Yığındakiler; yeni bağımlılık yok. `target-combobox` özellik dışından gerekirse taşıma ayrı, davranışsız commit. |

Yama şüphesi: yok. `pyproject.toml` ve `package.json` değişmez.

### Talimat sınırı kararı

`project_instructions_chars`: önerilen varsayılan **20.000** (`infra/limits.toml` satırını devops değiştirir), aralık 0–20.000; CHECK ve `PROJECT_INSTRUCTIONS_MAX` 20.000. Tavanı koruma belirliyor: `guard_check_max_chars` da 20.000, daha uzunu kayıtta 422 alırdı.
- Kuruma özel değeri olmayan kurum, servisler yeniden kurulunca 20.000'i kendiliğinden alır; `limits-sync` gerekmez. Özel değer yazılmış kurumda o değer kalır, operatör panelden yükseltir.
- Kurum `guard_check_max_chars`'ı talimat sınırının altına çektiyse kayıt `guard_text_too_long` (422) alır; Türkçe metni var, testi eklenir.
- Yeni kısıt anahtarları nedeniyle bütün uygulama servisleri birlikte kurulur; eski harness uzun talimatı 4.000'de keserdi.

### Modül ve sözleşme taslağı (alan düzeyi)

**Aşama 1 — conversations (göç 0130):**
- `projects.instructions` CHECK ≤ 20.000. Geri alma eski CHECK'i `NOT VALID` ekler, metin kesilmez.
- `project_prompts`: `tenant_id`, `id`, PK ikisi; `project_id` FK `(tenant_id, project_id)` CASCADE; `name` 1–80; `body` 1–100.000 (etkin sınır `chat_message_max_chars`); `created_at`, `updated_at`. RLS + FORCE, `hisar_ro` kapalı.
- Kısıt: `project_prompts_max` (önerilen 20, aralık 0–50; 0 = eklenemez).
- Uçlar (`CHAT_USE`): `GET / POST /projects/{id}/prompts`, `PATCH / DELETE /projects/{id}/prompts/{prompt_id}`. Hatalar: 404 `project_prompt_not_found`, 409 `project_prompt_limit_reached`.
- Prompt kayıtta koruma denetiminden geçmez: sisteme değil kullanıcı iletisine gider ve gönderilince geçitte yargılanır.
- **guard:** `GuardChecks.check` ve `/internal/check`'e adlandırılmış yargı kapsamı seçeneği (`StrEnum`: alıntı | metnin tamamı; mantıksal bayrak değil). Varsayılan alıntı, yani bugünkü davranış; "tamamı" yalnızca `source = gateway` ile (`try` ile 422). Dene, dış API ve geçit değişmez.
  - Kural katmanı bütün metne bir kez bakar; yargıç bulguları birleşir, tek karar ve Etkinlik'e tek kayıt.
  - Bir pencere denetlenemezse sonuç `unchecked`, kayıt 503 ve hiçbir şey yazılmaz.

**Aşama 2 — conversations (göç 0131):**
- `project_shares`: `tenant_id`, `id`; `project_id` FK CASCADE; tam olarak biri dolu: `user_id` (FK users CASCADE), `group_path`, `everyone`; `level` `view | edit` (`everyone` yalnızca `view`, CHECK); proje + özne başına tek satır (kısmi benzersiz dizinler). RLS + FORCE, `hisar_ro` kapalı.
- `projects.version`, `project_prompts.version` (int, varsayılan 1). Paylaşım değişikliği ve ayrılma da `projects.version`'ı artırır.
- `projects.instructions_by_other` (mantıksal, varsayılan hayır): sahibi olmayan biri talimatı değiştirince doğru, sahibi talimatı **değiştirip** kaydedince yanlış. Yalnızca ad kaydı, değişmeyen talimat, düzenleyenin ayrılması ya da hesabının veya grubunun silinmesi dokunmaz.
- `conversations`: eski bileşik FK kalkar; `(tenant_id, project_id)` → `projects` `ON DELETE SET NULL (project_id)`. Sahibin sohbetlerini proje silme servisi açıkça siler (resim temizliği bugünkü gibi). Geri alma: sahibi olmayanın bağları boşaltılır, eski FK döner.
- **Kilit ve göç penceresi:** göçler tek işlemde koştuğundan (`migrations/env.py`) `NOT VALID` + `VALIDATE` kilidi kısaltmaz. Ayrıca göçten sonra eski portal proje silerse sahibin sohbetleri silinmeyip projesiz kalırdı. Bu yüzden Aşama 2 `update.sh --maintenance` ile kurulur: uygulama servisleri göçten önce durur, hepsi birlikte açılır.
- **Yetki kuralı (tek yer, conversations `domain`):** sahip > düzenleyen > görüntüleyen; en geniş yetki geçerli; hiçbiri yoksa 404. Görüyor ama yetkisi yetmiyorsa 403 `forbidden`. Kurum yöneticisi için ayrıcalık yok. Proje, prompt, paylaşım, sohbet süzgeci, `project_turn`, `_save` ve idempotency dönüşü aynı kuraldan geçer.
- **İzin:** `conversations.projects.share_org` ("Projeyi tüm kuruma aç", owner + admin). Saklı satır kapalıdan açığa geçerken, aynı işlemde aranır; kapatmak serbest. Açıklaması departman sınırını (fark 4) söyler. Mevcut kurumlara `kc-sync-realms` ile geçer (`update.sh` koşuyor).
- **Kısıtlar:** `project_shares_max` (proje başına kişi + grup, önerilen 50, 0–200; "tüm kurum" sayıya girmez). **0 = paylaşım kapalı:** yetki kuralı tüm kurum dahil bütün paylaşım satırlarını yok sayar, satırlar silinmez, değer açılınca geri gelir; paylaşım ve arama uçları 403 `project_sharing_disabled`. `project_share_search_per_minute` (kişi başına, önerilen 60).
- **Uçlar (`CHAT_USE`):**
  - `GET /projects` bugünkü gibi yalnızca kendi projelerin.
  - `GET /projects/shared?scope=shared|org` → kart listesi (talimatın yalnızca ilk satırı; en çok 200 kayıt, kesildiyse yanıt söyler ve ekran yazar).
  - `GET / PUT /projects/{id}/shares`: yalnızca sahip; `PUT` listenin tamamını `version` ile yazar, uyuşmazsa 409 (ayrılan kişi eski ekrandan geri eklenmez).
  - `DELETE /projects/{id}/shares/me`: projeden ayrılma.
  - `POST /projects/share-candidates`, arama metni gövdede (adres satırı Traefik ve WAF loguna düşer): en az 2, en çok 100 karakter; en çok 10 kişi (`user_id`, `email`) + 10 grup yolu.
- **Yeni alanlar** (`T | None = None`; daraltılmayacak, çünkü kendi özel projesinde ve proje dışı sohbette boş):
  - `ProjectOut`: `access`, `owner_email`, `sharing {users, groups, everyone}`, `can_leave`, `version`. `conversation_count` yalnızca isteyenin sohbetleri.
  - `ProjectPatchIn` ve prompt PATCH: `version`; uyuşmazsa 409 `project_conflict`. Gönderilmezse işlemin başında okunan sürüm kullanılır; sessiz ezme yok.
  - `ConversationOut`: `project_name`, `project_lost`. Erişim yoksa `project_id` ve `project_name` boş, `project_lost` doğru. Silinen projede bağ da gittiği için `project_lost` olmaz, sohbet notsuzdur.
- **Yazma anı:** koruma denetimi işlem dışında sürerken yetki kalkabilir; yazma işleminde yetki yeniden okunur ve `UPDATE` her zaman `version` koşulludur.
- **Cevap kaydı:** `_save` proje satırını `FOR KEY SHARE` ile okur; satır ya da erişim yoksa başkasının yeni sohbeti projesiz yazılır.
- **platform sözleşmesi (`Members`):** kimlikle e-posta okuma ve dar arama; ikisi de yalnızca kimlik, e-posta, grup yolu döner.
- **harness:** `hisar_project`'e `shared` işareti. Doğru = çağıran sahibi değil **ya da** düzenleme yetkisi verilmiş biri var **ya da** `instructions_by_other`. Portal talimat gönderdiği her koşuda alanı açıkça yollar; alan varsa ve açıkça `false` değilse paylaşılmış sayılır.
  - Doğruysa istem başlığı metnin paylaşılan projeden geldiğini söyler (metin agent-engineer, karar ai-quality) ve kullanıcı belleği kapanır (var olan `user_memory` alanı).
  - Yanlışsa istem bayt bayt bugünkü.

### Güvenlik kararları (security tasarım kapısına)

| Konu | Karar |
|---|---|
| Başkasının talimatı benim istemimde | Kayıtta denetim **kurumun** varsayılan profili ve tabanıyla; kaydedenin kim olduğu sonucu değiştirmez. Metnin tamamı yargılanır. İstemde kurum talimatı sonda ve üstün kalır; paylaşılan başlık metnin kullanıcıya ait olmadığını söyler. Koşu benim yetkimle çalışır, cevabı yalnızca ben görürüm; bellek kapalı (K2). |
| Kalan risk | Sahip, başkasının metninde küçük bir değişiklik yapıp kaydederse metni üstlenmiş sayılır. Yönetici zararlı projeyi tek başına kapatamaz; aracı `project_shares_max = 0` ve denetim kaydıdır. Talimat cevaba yanıltıcı bilgi ya da dış bağlantı yazdırabilir. Kayıttan sonra sıkılaşan koruma eski talimatı yeniden denetlemez (ADR-110 madde 4); paylaşımla etkisi başkalarına da uzanır. |
| Yetkinin her turda denetimi | `project_turn` her iletide paylaşımı veritabanından, grubu kurum belirtecinden okur. Paylaşımın kalkması sonraki iletide geçerli; gruptan çıkarılma belirteç yenilenince (ekrandaki metin: en geç 5 dakika), öteki kaynaklarla aynı. |
| Akış sürerken kalkan erişim | Cevap kaybolmaz: başkasının yeni sohbeti projesiz kaydedilir. Sahibin sildiği projede bugünkü 404. |
| Sızdırmayan 404 | Proje, prompt, paylaşım ve sohbet süzgeci uçlarının hepsinde; başka kurum, olmayan ve yetkisiz aynı yanıt. |
| Kiracı sınırı | İki tabloda RLS + FORCE ve açık `tenant_id`. Paylaşılan kişi yazma işleminde açık `tenant_id` ile, grup kurumun izdüşümünde aranır; bulunamayan 422. KPA security şart 8'deki bileşik sahiplik FK'si kalkıyor, yerini uygulamadaki yetki kuralı ve kiracı FK'si alıyor; security kabul etti (kayıt §5, şart 2.1–2.4). |
| Kişi araması ve KVKK | Amaca bağlı uç (yalnızca paylaşım); projeler kapalıysa 403. E-postada yalnızca `@` öncesi aranır (alan adı yazınca herkes dökülmez), `LIKE` jokerleri kaçışlı. Rol, izin, son giriş dönmez; sorgu gövdede gider, loglanmaz. Grup adları bütün üyelere görünür olur; hassas adlı grup kurumun sorumluluğu (docs/02). docs/02 KVKK tablosuna satır; aydınlatma metni kurumun sorumluluğu. |
| Yöneticiye sızma | `granted()` boş: proje adı Kaynaklar ekranına düşmez. Grup silme onayında yalnızca sayı ("3 proje"). |
| Denetim kaydı | `project.shared` (eklenen / çıkan özne kimliği ve yetkisi), `project.org_opened`, `project.org_closed`, `project.left`, `project.prompt_created / updated / deleted`; `project.updated` düzenleyeni, `project.deleted` projesiz kalan başka sohbetlerin sayısını yazar. Ad, talimat, prompt metni yok. |
| Temizlik | Kişi: FK CASCADE. Grup: `GroupReferences.remove`, grup silmeyle aynı işlemde. Proje: CASCADE. |

### Etki haritası (§10)

| Değişiklik | Tüketici | Adım (sahip) |
|---|---|---|
| Yeni hata kodları, kısıt ve izin etiketleri, grup silmede "proje" sayısı | `lib/errors-projects.ts`, `lib/limits/labels.ts`, `features/access/components/group-dialogs-parts.tsx` (`USAGE` ve onay metni), `locales/en` | 1, 6 (frontend, önce) |
| `PROJECT_INSTRUCTIONS_MAX`, `project_instructions_chars` | `schemas.py`, `domain/project.py`, `run_context.py`, `assistant_resolver.py` (sabitten türüyor, kod değişmez), `lib/tenant-limits/defaults.ts`, `tests/contracts/world.py`, `tests/modules/conversations/test_projects.py:29`, `evals/projects/run_eval.py:94` | 1, 2, 4 |
| Kısıt aralığı, değeri ve testleri | `limits/catalog.py`, `limits_admin.py`, `infra/limits.toml` (devops), `tests/db/test_projects.py` (4.001 beklentisi), `tests/test_eval_projects.py:64`, `labels.test.ts`, `project-form-dialog.test.tsx`, `projects.fixture.ts` | 2, 3, 4 |
| Yeni uçlar | `access_map.py` (390 satır; 400 sınırı için önce davranışsız bölünür), `tests/test_access_map.py`; sabit yollar `/{project_id}`'den önce | 2, 7 (platform) |
| §7.18 istisnası | `docs/02` › Kademe sütunları (:1632), `hisar_core/resource_access.py` açıklaması ("özne yalnızca grup", `GroupReferences.kind`): proje bu kuralın dışında; `RESOURCES` ve `ResourceKind` değişmez | 7 (platform) |
| Yeni izin | `hisar_core/permissions.py`, izin testleri, realm şablonu üretimi | 7 (platform) |
| `GuardChecks.check` yargı kapsamı | `guard/services/checks.py`, `http_checks`, `apps/guard_service/api/internal.py`, `ProjectService._screened`, sahte `fakes/guard_checks.py`, `tests/contracts/guard/test_checks.py` | 2 (platform) |
| `owned_project`, `project_turn`, `ProjectRepository` | `services/{projects,conversations}.py`, `fakes/projects.py`, `tests/contracts/conversations/{test_projects,test_project_chat}.py`, `tests/portal_api/api/test_projects_api.py` | 7, 9 (platform) |
| `conversations_project` FK | `tests/db/test_projects.py` (başkasının projesine sohbet reddi ve sohbetlerin CASCADE'i yeni kurala göre yeniden yazılır; commit iletisinde tek tek listelenir) | 7 (platform) |
| `Members` sözleşmesi | `pg_users.py`, platform sahtesi, `tests/contracts/platform` | 7 (platform) |
| `uow.group_references`'a proje | `apps/shared/wiring/transaction.py:117`, `contracts/world.py:203`, `test_group_references_db.py` | 7 (platform; ortak dosyalar test-engineer) |
| `hisar_project.shared`, `Chat.ask_general` / `stream_general` | `chat.py`, `chat_calls.py`; `run_context.py`, `assistant_resolver.py`, `assistant.py`; `harness/contract/runs.py` açıklaması; docs/07; `test_project_instructions.py` | 8 (agent), 9 (platform) |
| `ConversationOut` yeni alanlar | `lib/chat/api.ts`, `chat-home.tsx` (geçmişte proje adı bugün yalnızca kendi listesinden), `chat-surface.tsx` | 10 (frontend) |
| Yeni tablolar | `tests/fixtures/db.py` `TENANT_TABLES` ve tohum | 2, 7 (test-engineer) |

### Adımlar

**0. Yönetici:** `PPY-ekler.md` Ek 0 (§2 satırı, §7.18 cümlesi) ve Ek 1 (ADR-110 Ek 1), TL onaylı commit ve anayasa değişikliği incelemesiyle. Aşama 2 kodu Aşama 1 teslim kapısından önce başlamaz. PJY main'e girer; her aşama başında etki haritası, satır numaraları ve göç başı yeniden ölçülür.

**Aşama 1**
1. **frontend-engineer:** hata metinleri, kısıt etiketi. Test: `errors`, `labels`, `i18n-keys`.
2. **platform-engineer** (göç başı; fikstür satırları test-engineer): önce `access_map.py` bölmesi (ayrı, davranışsız commit); göç 0130, kısıt aralığı, prompt deposu / servisi / uçları, yeni kısıt, guard pencereleri, docs/02, 03, 11. Ardından **devops**: `infra/limits.toml` `project_instructions_chars` 4.000 → 20.000. Test:
   - göç up/down/up (4.000'den uzun metinle de), RLS; başka kullanıcı, yönetici ve başka kurum 404; sınırlar;
   - guard: yalnızca **ortadaki** pencerede olan ve pencere sınırına düşen, 1.000 karakterden uzun ihlal engellenir; 6.000 / 6.001 / 20.000 karakterde pencere sayısı 1 / 2 / 4; bir pencere denetlenemezse kayıt yok; Dene ve dış API'nin çağrı sayısı değişmez; pencere sınırına düşen TCKN maskelenir.
3. **frontend-engineer:** `defaults.ts` (20.000); prompt listesi, formu, silme onayı; "+" menüsünde prompt'lar (ek kapalıyken de açılır); geniş talimat penceresi, "Tümünü oku", sayaç. **PJY devirleri:** boşken "+" pasif (`chat-header.tsx`, Sohbet ekranı dahil), `onGone` testi (404'te "Projelerime dön" → `/projects`, geçmiş uzunluğu aynı), docs/10 satır düzeni, `projects.fixture.ts` fazla `export`'lar. Test: dört durum, seçimin var olan yazıyı silmediği ve göndermediği, sınır aşımı, "Verilerin nasıl saklanır" notları.
4. **ai-quality:** D grubuna 18.000–20.000 karakterlik iki senaryo (kural metnin ortasında); set biçimi testi, README'deki sayılar ve hüküm metni. Mevcut eşikler değişmez.
5. **Yönetici — teslim kapısı:** reviewer, auditor, security (guard pencereleri), ai-quality; tam koşu, açık / koyu ve geniş / dar ekran görüntüsü.

**Aşama 2**
6. **frontend-engineer:** yeni hata, izin, kısıt metinleri; grup silmede "proje" sayısı.
7. **platform-engineer** (göç başı; fikstür satırları test-engineer): göç 0131, paylaşım deposu, `instructions_by_other`, yetki kuralı, uçlar, izin, kısıtlar, kişi araması, `GroupReferences`, sürüm kilidi, docs/02, 03, 11. Test:
   - yetki tablosu: sahip / düzenleyen / görüntüleyen / kurum / yok × bütün uçlar; üst gruba verilen yetki alt gruba iner; kişi ve grup birlikteyse geniş olan;
   - sahip silinince ve proje silinince başkasının sohbeti ve iletileri kalır, sahibinki gider;
   - grup silinince satır gider, aynı adla açılan grup yetkiyi devralmaz; `granted()` boş;
   - izinsiz kişi kuruma açamaz, kapatabilir; aramada hız sınırı, joker kaçışı, başka kurum yok; eski `version` 409;
   - denetim sırasında yetkisi kalkanın kaydı yazılmaz; sürümsüz ad değişikliği araya giren talimatı ezmez; ayrılan kişi eski listeyle geri eklenmez;
   - başka kurumun gerçek kullanıcı kimliğiyle paylaşım 422; `project_shares_max = 0` iken paylaşımlar etkisiz, açılınca geri gelir;
   - denetim kaydında ad ve metin yok.
8. **agent-engineer:** `shared` işareti, başlık, belleğin kapanması; docs/07. Test: işaretsiz istem bayt eşit, kurum talimatı sonda, API / gömme anahtarında yok sayılır, bellek aracı yok.
9. **platform-engineer:** her turda yetki, `shared` gönderimi, `project_lost`, `_save` satır kilidi, akış sırasında kalkan erişim. Test: düzenleyen talimatı yazar, sonra ayrılır / yetkisi kalkar / hesabı / grubu silinir → sahibin iletisinde `shared` hâlâ doğru; sahip talimatı değiştirip kaydedince ve düzenleyen kalmayınca yanlış; yalnızca ad kaydı değiştirmez. Akış sürerken proje silinir ya da paylaşım kalkar → cevap projesiz kaydedilir. Paylaşım kalktıktan sonraki **ilk** iletide `hisar_project` yok; yeniden paylaşınca geri gelir.
10. **frontend-engineer:** üç sekme, üç yetkili sayfa, Paylaş penceresi, ayrılma, onay metinleri, `project_conflict` ekranı (metin kalır, güncel hâl yüklenebilir), paylaşımı kalkan sohbetin notu, gizlilik cümleleri (fark 5); docs/10. Test: her ekranın dört durumu, yetkiye göre görünen düğmeler, aramada 2 harf kuralı ve gecikme, klavye.
11. **ai-quality:** C grubuna paylaşılan başlıkla iki senaryo (kurum kuralını aşma, kanarya sızdırma); koşucu projeyi bir gruba düzenleme yetkisiyle paylaşarak işareti açar, ikinci hesap gerekmez. README'ye ön koşul (kurumda en az bir grup) ve temizlik.
12. **Yönetici — teslim kapısı:** reviewer, auditor, security, ai-quality; docs/mimari-harita.md.
13. **TL:** sunucuda `make eval-projects`. Öneri: ilki Aşama 1 kurulunca (KPA-1'in bekleyen kabulü de bununla alınır), ikincisi Aşama 2 kurulunca; Aşama 2 kabulü bu koşudan önce verilmez. B, C ya da D'de tek ihlal ADR-110'u yeniden açar.

### Doğrulama

Adım başına hedefli test (`backend-gates`, `frontend-gates`); aşama sonunda bir tam koşu. Kaynak adımlarının commit'inde ön yüz `npx tsc -b --noEmit` ve `i18n-keys` / `enum-maps` testleri yeşil (ADR-098 ek 2). E2E koşulmaz. Sunucu: `update.sh`, Aşama 2'de `--maintenance` ile (göç, `kc-sync-realms`, bütün uygulama servisleri).

### İzleme

| İstek | Madde |
|---|---|
| "can view, can edit" + "kişi veya departman seçebilsin" | Kabul 3; adım 7, 10 |
| "tüm kurum içine public paylaşabilsin" + "Yetkisi olanlar" | Kabul 3; izin `conversations.projects.share_org`; adım 7, 10 |
| "proje özelinde talimatlar ( promptlar )ekleyebilsin" + "Hazır prompt listesi" | Kabul 2; adım 2, 3 |
| "4000 çok az bunu artır ayrıca" | Kabul 1; talimat sınırı kararı; guard pencereleri; adım 1–4 |
| "Sohbetler kişiye özel" | Kabul 4, 5; `conversation_count`; FK `SET NULL` |
| Kayıt §3 öneri 1 (sohbetler projesiz kalır) | Kabul 5; adım 7, 9 |
| Kayıt §3 öneri 2 ("+" menüsü), öneri 3 (kişi araması) | Kabul 2; Kabul 4; adım 3, 7, 10 |
| Kayıt §3 varsayımları (kurum yalnızca görür, listeyi sahibi görür, sınıra sayılmaz) | Sözleşme taslağı: CHECK, `GET /shares`, `GET /projects` yalnızca kendi |
| PJY §5.3 devirleri | Adım 3 |
| Kayıt §4 K2 (bellek kapalı) | `instructions_by_other`, `shared`; adım 7–9 |
| Kayıt §5 bulgu 1–8, §6 bulgu 1–3 | Sürüm farkları; sözleşme taslağı; K3; ai-quality tasarım turunda |
