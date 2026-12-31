# API sözleşmesi

Tüm servisler FastAPI. OpenAPI şeması `/docs` altında otomatik üretilir.

**Değer kümeleri (DZ4 adım 5):** durum / tür alanları sahip modülün sözleşmesindeki `StrEnum`'dur; OpenAPI'de
`components.schemas.<Enum>` bileşenine `$ref` olarak görünür (ör. `IdentityMode`, `ProvisionStatus`,
`AgentRunStatus`, `Channel`, `Environment`). Aşağıda değerlerin yanında enum adı yazılıdır. İstekte küme dışı değer
`422 validation_error` döner; `details[].issue` `enum` olur (önce `literal_error`).

## Kimlik doğrulama

| İstemci | Yöntem |
|---|---|
| Portal kullanıcısı | Keycloak OIDC (ADR-013) → portal-api oturum çerezi (ayrıntı: portal-api › Oturum) |
| Müşteri uygulaması | `Authorization: Bearer sk-...` (LiteLLM sanal anahtarı) |
| Servisler arası | Dahili ağ + paylaşımlı sır başlığı |

Portal kendi anahtarını üretmez; LiteLLM yönetim API'sini çağırır ve dönen anahtarı
gösterir. **Portal anahtar tablosu tutmaz** — tek doğruluk kaynağı LiteLLM.

## portal-api (8100)

Süreç `apps/portal_api` (M6, ADR-069): router'lar ve şemaları `api/<modül>/`; uçlar ve biçimler değişmedi.
Operatör konsolu `apps/ops_api`.

### Oturum ve CSRF

- Oturum Redis'te; tarayıcıda yalnızca opak kimlik: `hisar_session` çerezi
  (HttpOnly, SameSite=Lax, Path=/). Üretimde Secure ve `__Host-` önekli (`__Host-hisar_session`, Domain yok): alt
  alan adı çerezi ezemez (docs/09 Y7). Yerel http'de önek geçersiz olduğundan düz ad. Token tarayıcıya verilmez.
- Oturum içeriği: `subject`, `email`, `email_verified`, `tenant_id | null`. Rol ve
  gruplar her istekte `users` tablosundan okunur (anında geri alınabilsin).
- GET dışındaki her istek `X-Hisar-CSRF: 1` başlığı ister; yoksa `csrf_required`
  (403). Çapraz kaynak bu başlığı ön kontrolsüz gönderemez.
- Kiracısı olmayan oturum yalnızca `/auth/*` ve `/signup` uçlarını kullanabilir.
- **Süreler (security Z2, Keycloak'la hizalı):** 1 gün boşta kalınca veya açılıştan
  1 gün sonra (hangisi önce) oturum düşer (karar 2026-10-05; önceki 30 dk / 10 sa kullanımı bozuyordu); istek atmaya devam etmek mutlak
  süreyi uzatmaz.
- **Arka kanal çıkışı:** Keycloak'ta oturum kapatıldığında (kullanıcı çıkışı,
  yönetici "oturumları kapat", hesap kapatma akışı) Keycloak
  `POST /auth/backchannel-logout`'u imzalı `logout_token` ile çağırır; o Keycloak
  oturumuna bağlı portal oturumları silinir. Bu uç CSRF başlığı istemez.
- **Çıkış (Z3):** `logout_url` `id_token_hint` taşır; Keycloak onay sormadan kendi
  oturumunu da kapatır.

### Kimlik (Keycloak OIDC — ADR-013)

```
GET  /auth/login?next=/yol      → 302 Keycloak (authorization code + PKCE, state, nonce)
GET  /auth/register             → 302 Keycloak kayıt sayfası (prompt=create)
     ?lang=tr|en (isteğe bağlı) → giriş sayfasının dili (ui_locales; ADR-023), başka değer 422
GET  /auth/callback             → kod takası, ID token doğrulama, oturum, 302 next
POST /auth/logout               → oturumu sil, 200 {logout_url} — portal Keycloak çıkışına gider
GET  /auth/me                   → {email, email_verified, tenant|null, role|null, signup|null}
```

`/auth/me` portalın yönlendirme kararı içindir: kiracı yok + başvuru yok →
başvuru formu; başvuru `pending_approval` → bekleme ekranı; başvuru `active` ama
oturumda kiracı yok → portal `/auth/login?email=…` ile kurumun realm'ine gider (sahip hesabı orada; parola
belirleme e-postasıyla). Başvuru realm'iyle (`hisar`) açılan oturum kurum oturumu olmaz; kiracı var → panel.

`next` yalnızca göreli yol kabul eder (açık yönlendirme yok).

**Giriş CSRF'i.** `/auth/login` ve `/auth/register`, `state`'i kısa ömürlü
`hisar_login` çerezine de yazar (HttpOnly, SameSite=Lax, `Path=/` — `__Host-` öneki kök yol ister; üretimde
`__Host-hisar_login`, 10 dk). Callback çerez ile `state` sabit zamanlı eşleşmezse `invalid_login_state`
döner: başka bir tarayıcıda başlatılmış girişin geri dönüşü oturum açamaz.
Yeniden girişte önceki oturum silinir.

### Kayıt (ADR-014)

```
POST /signup   {company_name, slug}  → 201 {tenant_id, slug, status: "pending_approval"}
GET  /signup                         → kendi başvurunun durumu | 404
```

`slug`: `^[a-z][a-z0-9-]{2,30}$` (kurumun Keycloak realm'i `t-<slug>` olur, değişmez).
`company_name`: 2–120 karakter, NFKC'ye normalize edilir, boşluklar sadeleşir
(CR/LF dahil); kontrol ve biçim karakterleri (sıfır genişlikli, yön çevirici)
reddedilir. Ayrılmış kısa adlar (`admin`, `api`, `auth`, `hisar`, `hisar-*`, `www`
…, liste `modules/platform/domain/tenant.py`) `slug_taken` döner. Başvuran `owner` olur.
Reddedilmiş başvurusu olan kullanıcı yeniden başvurabilir; reddedilen kısa ad
serbest kalır. `slug_taken` bir kurumun başvurduğunu gösterir — kabul edilen
sızıntı, IP başına saatlik sınırla yavaşlatılır.

**Operatör bildirimi.** Başvuru kaydedildikten sonra `OPS_NOTIFY_EMAIL` adresine e-posta gider: kurum adı, kısa
ad, başvuranın yalnızca **alan adı** ve operatör konsolundaki başvurular bağlantısı (`OPS_CONSOLE_URL`). Posta
hatası başvuruyu düşürmez (log uyarısı; başvuru konsolda ve `make tenant-pending`'de görünür); gönderilince
`tenant.signup_notified` denetim kaydı. Adres boşsa bildirim yoktur.

Doğrulama hataları dahil tüm hatalar standart biçimdedir (`validation_error`,
`details` alanında alan bazında liste).

### Kiracı, kullanıcı, anahtar

```
GET    /tenants/me                      → {id, name, slug, status, limits, timezone, setup_state,
                                          general_assistant_name, general_assistant_avatar, logo}   (limits: etkin kısıtların
                                          tamamı, anahtar = kısıt adı; adıyla: assistant_prompt_max_chars,
                                          resource_groups_max, group_depth_max, group_sso_rules_max,
                                          tools_per_assistant, delegates_per_assistant, skills_per_assistant,
                                          mcp_per_assistant, skill_body_max_chars, skill_files_max; tek türetilmiş
                                          alan skill_format_body_max_chars = min(skill_body_max_chars,
                                          FORMAT_BODY_MAX); timezone: kurumun saat dilimi; setup_state (IKK): pending |
                                          reminder | done, yalnızca bu yanıtta; general_assistant_name /
                                          general_assistant_avatar: null = "Genel asistan" / varsayılan simge;
                                          logo: logonun sürümü, null = logo yok)
PUT    /tenants/me/timezone {timezone: IANA adı | null}   (platform.settings.manage) → {timezone}
PUT    /tenants/me/image-input {allowed, reason? (≤ 300)}   (platform.settings.manage) → {allowed}
PUT    /tenants/me/logo multipart (file)  (platform.settings.manage) → {logo}   (PNG / JPEG / WebP ≤ tenant_logo_max_bytes)
DELETE /tenants/me/logo                   (platform.settings.manage) → 204      (logo yoksa da)
GET    /tenants/me/logo.webp              (conversations.chat.use) → image/webp (ETag; logo yoksa 404 not_found)

- **Saat dilimi (DZ3 A5):** `timezone` IANA adıdır (`zoneinfo.available_timezones()`; değilse `validation_error`
  422); boş / `null` kurulum varsayılanına döner (`DEFAULT_TIMEZONE`, varsayılan `Europe/Istanbul`). İzin
  `platform.settings.manage` (varsayılan owner, admin; yetersizse 403; uç kendi kurumundadır). Görev cron'u,
  `task_runs_per_day` günü, `user_monthly_tokens` ayı, Analitik yoğunluk haritası ve kişi bütçesi ayı, sesli
  görüşme günleri / haftaları ve toplu işin gece penceresi kurumun diliminde. Değişince `tenant.timezone_changed`
  denetim kaydı ve olay (`platform.tenant_timezone_changed`): görevlerin cron kayıtları yeni dilimle yeniden kurulur;
  sınırlar değerlendirme anındaki dilimle hesaplandığından değişiklik bir sonraki gün / ay sınırından etkili.
- **Kurum logosu (IKK):** oranı korunarak küçültülür (uzun kenar 512) ve meta verisiz WebP olarak saklanır; ham dosya
  ve dosya adı saklanmaz. Okunamayan, SVG ya da 64 KB'ye sığmayan görsel `tenant_logo_invalid`, sınırı aşan dosya
  `payload_too_large`, çözme sırası doluysa `rate_limited` (429). Görsel `Cache-Control: private, no-cache` ile döner:
  tarayıcı her seferinde ETag ile sorar. Denetim kaydı `tenant.logo_changed` (bayt sayısı), `tenant.logo_removed`.
- **Sohbette resim (GR, K4):** `allowed` = kısıt bayrağı `image_input_allowed` (önerilen varsayılan açık; kurumun
  kararı, operatör konsolunda yok, `make limit-set` / `limit-reset` `forbidden`). Kapalıyken resim hiçbir yoldan
  (portal sohbeti, asistan API'si, doğrudan model API'si) modele gitmez: istek 403 `image_input_not_allowed` alır;
  değer her istekte ve her koşuda yeniden okunur, okunamazsa istek reddedilir. Okuma ayrı uç değil: `GET /tenants/me`
  › `limits.image_input_allowed` (0 / 1). İzin `platform.settings.manage` (varsayılan owner, admin; yetersizse 403,
  değer değişmez). Değişiklik `limit.changed` denetim kaydıdır (aynı işlemde): `by` = `kurum:<oturumdaki kimlik>`,
  gerekçe verilmezse "kurum ayarı". Gövdede kurum, kullanıcı ya da rol alanı yoktur; bilinmeyen alan ve 300
  karakteri aşan gerekçe `validation_error` (422).

GET    /users                           → kiracının kullanıcıları
POST   /users      {email, role, groups}     (admin) → 201; yeni hesapsa Keycloak e-postası
PATCH  /users/{id} {role?, groups?}          (admin)
DELETE /users/{id}                           (admin) → 204; erişim anında kesilir

GET    /api-keys                        → LiteLLM'den (takım = kiracı), maskeli
POST   /api-keys   {name, max_budget?, rpm_limit?}  (admin) → {id, key, ...}  anahtar bir kez
DELETE /api-keys/{id}                        (admin)
```

- Anahtar nesnesi: `{id, name, masked, max_budget, rpm_limit, spend, status,
  created_at}`; `id` LiteLLM'in anahtar özeti (ham anahtar portalda hiç
  saklanmaz), `masked` örn. `sk-...qH3w`, `status` `active | blocked`.
  `POST` yanıtı ek olarak bir kez `key` taşır.
- `name`: 1–60 karakter, `^[A-Za-z0-9][A-Za-z0-9 ._-]*$`, kiracı içinde benzersiz
  (`key_name_taken`). LiteLLM anahtar adını **tüm sistemde** benzersiz tutar
  (ölçüldü) ve çakışma mesajı başka kiracının adını sızdırırdı; bu yüzden LiteLLM'de
  `<slug>/<name>` olarak saklanır, portal öneksiz gösterir.
- `POST /api-keys` kiracı başına günlük `key_create_per_day` sınırına tabidir
  (429 `key_create_limit`, `details: [{field: "limit", issue: "<sınır>"}]`). Kiracı etkin değilse `tenant_not_active`.
- `POST /api-keys` `Idempotency-Key` başlığını kabul eder (24 saat). Tekrar
  edilen istek yeni anahtar üretmez; **ilk yanıt gizli anahtar olmadan** döner
  (`key: null, replayed: true`) — anahtar hiçbir yerde saklanmaz. Aynı anahtarla
  farklı gövde → `idempotency_key_reused` (422); aynı anahtarla ilk istek hâlâ
  sürüyorsa `idempotency_in_progress` (409).
- Anahtarlar kiracının LiteLLM takımına bağlanır (`team_id = tenants.litellm_team_id`),
  `metadata.tenant_id` yalnızca raporlama içindir. Başka kiracının anahtar id'si → 404.
- Rol: `owner` ve `admin` yazar; `member` okur. Kendi kiracısında yetki yetersiz →
  403; başka kiracının kaynağı → 404.
- Kullanıcılar (ADR-015): üyelik yalnızca davetle. `owner` rolünü yalnızca owner
  verir, değiştirir veya kaldırır; son owner düşürülemez/silinemez (`last_owner`).
  `groups`: en fazla 20, her biri `^[a-z0-9][a-z0-9_-]{0,40}$`. **Hesap ve sistem rolü
  kurumun Keycloak realm'inde** (YT1, ADR-092; portalın `hisar-realm-admin` kimliği,
  yalnızca o realm): davet edilen yoksa hesap açılır, `rol:<rol>` atanır, parolası yoksa
  parola belirleme e-postası (kurum realm'inin teması) gider. Kurum realm'inde kendi
  kendine kayıt kapalı; hesabı yalnızca kurulum ve davet açar (eski Y1 devralma riski
  yok). Rol değişikliği önce Keycloak'a yazılır ve kişinin oturumları kapanır (izinler
  belirteçte; arka kanal çıkışı portal oturumunu siler). Silme üyeliği kaldırır ve
  hesabı kurum realm'inden siler.
- `POST /users` kısıtları (security Y5, docs/11): kiracı başına günlük
  `invites_per_day` (aşılırsa `rate_limited`) ve toplam `users_per_tenant`
  (`user_limit_reached`). İkisi de Keycloak'a dokunmadan önce denetlenir: reddedilen
  davet hesap açmaz, e-posta göndermez.
- **Kabul edilen sızıntı:** `user_in_other_tenant`, davet edenin bir e-postanın
  *bir başka* kurumda kayıtlı olduğunu öğrenmesini sağlar (hangi kurum olduğunu
  değil). Davet yalnızca owner/admin'e açık, günlük `invites_per_day` ile sınırlı ve
  her deneme denetim kaydına (`user.invited` başarılıysa) düşer. Alternatif — sessizce
  başarı dönmek — ADR-015'in "bir kişi tek kiracıda" kuralını kullanıcıya açıklayamaz;
  davet eden neden kişinin gelmediğini bilemez. Toplu tarama günlük sınırla pratik değil.
  Realm başına ayrı hesapla kural e-postayla korunur (`tenant_members.email_lower` tekil,
  göç 0099); bu durumda kurum realm'inde açılan hesap silinir.
- **Gruplar Keycloak'ta** (YT2 K1): `groups` kurum realm'inin gruplarına yazılır (önce Keycloak, sonra
  `users.groups` izdüşümü). Realm'de olmayan grup `platform.groups.manage` taşıyana açılır
  (`tenant_groups_max` içinde, `group_limit_reached`); taşımayana `group_not_found`. Eklenen / çıkarılan
  grubun rollerinden gelen izinler işlemi yapanda olmalı (`permission_not_held`). Kişi kendi rolünü ve
  grubunu değiştiremez (`self_access_change`; aynı değerle kayıt serbest).

### Kurum rolleri ve grupları (YT2, ADR-092)

```
GET    /settings/permissions                     → [{name, module, description, system_roles}]   (roles.view)
GET    /settings/roles                           → [Role]                                        (roles.view)
POST   /settings/roles   {key, display_name, description?, permissions}  → 201 Role               (roles.manage)
PUT    /settings/roles/{key} {display_name, description?, permissions}   → Role                   (roles.manage)
DELETE /settings/roles/{key}?force=false         → 204                                          (roles.manage)
GET    /settings/roles/{key}/assignments         → {users: [User], groups: [ad]}                (roles.view)
PUT    /settings/roles/{key}/users/{user_id}     → User (kurum rolü kişiye)                     (users.manage)
DELETE /settings/roles/{key}/users/{user_id}     → User                                         (users.manage)

GET    /settings/groups                          → [{name, parent, roles: [anahtar]}]           (users.view)
POST   /settings/groups  {name, parent?}         → 201 Group                                    (groups.manage)
DELETE /settings/groups/{name}?force=false       → 204                                          (groups.manage)
GET    /settings/groups/{name}/members           → [User]                                       (users.view)
PUT    /settings/groups/{name}/members/{user_id} → User                                         (groups.manage)
DELETE /settings/groups/{name}/members/{user_id} → User                                         (groups.manage)
PUT    /settings/groups/{name}/roles {roles: [anahtar]} → Group (rolleri tam olarak bunlar)     (groups.manage)
GET    /settings/groups/{name}/sso               → GroupSso {available, claim, values, max_values, rules, max_conditions}  (sso.view)
PUT    /settings/groups/{name}/sso {rules: [{conditions: [{claim, value}]}]} | {values: [ad]} → GroupSso  (sso.groups + groups.manage)

GET    /users/{id}/access                        → {roles, groups, permissions, resources}      (roles.view)
GET    /settings/access-history?user=&role=&group=&since=&before=&limit=  → [AccessEvent]       (roles.view)
```

- **Erişim geçmişi (EG):** merkezi denetim kaydından yalnızca rol ve yetki olayları (`role.*`, `group.*`,
  `user.invited|updated|removed|role_reconciled|sso_joined`, `user.access_changed`), yeniden eskiye; `before` imleç
  (son görülen `id`), `limit` 1–100 (varsayılan 50). `user` kişinin kaydı ya da rol / grup olayındaki kişi; `role`
  anahtar (`tasarim`, `owner`), `group` yol — olayın kendisi ya da `via`. AccessEvent: `{id, at, action, cause,
  actor: {id, email}|null, target: {id, email}|null, via, permissions_added, permissions_removed, groups_added,
  groups_removed, roles_added, roles_removed, role, from_role}`. `user.access_changed` kişinin etkin izin / grup
  farkıdır; `cause` = tetikleyen olay ya da `login` / `sso_login` / `reconcile` (izdüşüm yazımında, aynı işlemde).

- **Kaynaklar (YT3 adım 8):** `resources` = `[{kind: assistant|collection|installation|connection|voice, id, name,
  level: use|view|edit|delete, via: [grup]}]` — kişinin grupları (üst yollarıyla açılmış) üzerinden kademe verilen
  kayıtlar, kayıt başına grup üzerinden en yüksek kademe ve onu veren gruplar (kurulu ajanda `id` kısa ad). Modül
  izniyle gelen erişim ve kullanır listesi boş (herkese açık) kayıtlar burada yok. Tabloları sahibi modüller okur
  (`GroupReferences.granted`).

- **Kaynak Keycloak** (YT.md §2): rol kurum realm'inde `hisar-portal` istemcisinin bileşik rolü. Sistem
  rolleri `rol:owner|admin|member` (`key` = `owner` …, `system: true`; kurum değiştiremez, silemez, gruba /
  kişiye bu uçlarla veremez — `system_role_locked`; sistem rolü kişiye `PATCH /users/{id}` ile, tek).
  Kurum rolü `rol:k-<key>`; `key` `^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$`, değişmez; `display_name` 1–80,
  `description` en çok 300 karakter; `permissions` yalnızca katalog izinleri (rol içinde rol yok), en çok
  `role_permissions_max` (`role_permission_limit`). Kurumda en çok `tenant_roles_max` kurum rolü
  (`role_limit_reached`). Aynı `key` → `role_exists`. Role: `{key, name, display_name, description, system,
  permissions}`.
- **Hazır roller (RS):** yedi kurum rolü (docs/18) kurumda bir kez açılır ve sıradan kurum rolüdür: listede ayrı
  işaret yok (`system: false`), aynı uçlarla değişir, silinir, verilir. Kurumun sınırlarına sığmayan açılmaz.
- **Grup ağacı (YT3 K4):** grup Keycloak alt grubudur; `name` baştaki `/` olmadan tam yol (`departman/finans`),
  uçlarda `{name}` bu yol (`/settings/groups/departman/finans/members`; `/` kodlanmaz). Oluştururken `name` tek
  segment `^[a-z0-9][a-z0-9_-]{0,40}$`, `parent` üst grubun yolu (yoksa kök grup; üst grup yoksa
  `group_not_found`); alt grupta `members`, `roles`, `sso` ayrılmış ad (`validation_error`); tam yol en çok 200
  karakter, en çok `group_depth_max` düzey (`group_too_deep`, 422). Aynı üst grupta aynı ad `group_exists`; kurumda en
  çok `tenant_groups_max` grup, alt gruplar dahil (`group_limit_reached`). Üst gruba verilen rol ve kaynak kademesi
  alt gruplara iner (kişinin etkin grupları üst yollarıyla açılır). Yeniden adlandırma / taşıma yok. Var olan düz
  gruplar kök gruptur. Olmayan grup `group_not_found`; olmayan rol ya da kişi `not_found`.
- **Yetki yükseltme yasağı (K4):** konan / çıkarılan izinler, verilen / alınan rolün ya da grubun izinleri
  (kapsadıklarıyla) işlemi yapanın etkin izinlerinde olmalı (`permission_not_held`, `details[].issue` =
  izin). Kişi kendi kurum rolünü, grup üyeliğini ve üyesi olduğu grubun rollerini değiştiremez, o grubu
  silemez (`self_access_change`).
- **Silme (K8):** kişide ya da grupta kullanılan rol `force=true` olmadan silinmez (`role_in_use`,
  `details`: `users`, `groups` sayıları; ekran sayıyı gösterip onay ister). Grup alt gruplarıyla birlikte silinir
  (YT3): ağaçta üye, rol, alt grup ya da kaynak kullanımı varsa `force=true` olmadan silinmez (`group_in_use`,
  `details`: `members`, `roles`, `subgroups`, `assistants`, `collections`, `installations`, `connections`,
  `voices`); onaylanınca bu kaynakların kademe listelerinden yolu ve alt yolları aynı işlemde çıkar (her tabloyu
  sahibi modül yazar) ve ağacın SSO eşleyicileri silinir. Kullanır listesi yalnızca bu ağacın gruplarından
  oluşan kaynak varsa `force` ile de silinmez (`group_sole_access`, `details` aynı alanlarla): liste boşalınca
  kaynak kurumdaki herkese açılırdı; önce kaynağın erişimi değiştirilir. K4 ağacın bütün gruplarına uygulanır.
- **Etkisi (K5):** değişiklik kişinin oturumuna en geç 5 dakikada (belirteç yenilenince), yeni girişte hemen
  yansır; `users.permissions` / `users.groups` izdüşümü işlemle yazılır. Her değişiklik denetim kaydında
  (`role.created|updated|deleted|granted|revoked`, `group.created|deleted|member_added|member_removed|
  roles_set|sso_set`).
- **SSO grup eşlemesi (K7):** kurum sağlayıcısının grup talebinde (`claim` = Keycloak'ta çalışan, operatör onaylı
  `group_claim`; onaylanmamış taslak değil) `values`'tan biri olan kişi SSO girişinde gruba girer, olmayan çıkar.
  Keycloak'ın kendi IdP eşleyicisiyle (OIDC "Advanced Claim to Group", SAML "Advanced Attribute to Group"; değer
  başına bir eşleyici) — uygulama girişte grup kopyalamaz, `groups` talebi zaten eşlenmiş gelir. `available:
  false` = kurumun canlı SSO'su yok: okunur (boş), yazmak `sso_not_live`. Değer 1–200 karakter, grup başına en
  çok 20 (`validation_error`). Eşleme gruba üye vermektir: grubun izinleri yazanda olmalı (`permission_not_held`).
  **Öznitelik kuralı (YT3 K5):** eşleme `rules` listesidir; kural koşulları (`claim` = sağlayıcının talebi /
  özniteliği: `department`, `title`, onaylı grup talebi …; `value` tam eşleşme, `*` joker) VE ile, kurallar VEYA
  ile bağlanır; kural başına bir Keycloak eşleyicisi (jokerli kuralda değerler düzenli ifade, tam eşleşme). OIDC'de
  talep adındaki `.` iç içe talebi gösterir (`address.locality`; düz nokta `\.`), SAML'da öznitelik adı ya da kolay
  adı. Grup başına en çok `group_sso_values_max` kural, kuralda en çok `group_sso_rules_max` koşul; ad ve değer 1–200
  karakter (`validation_error`). PUT'ta `rules` ya da `values`'tan biri (ikisi / hiçbiri 422): `rules` eşlemenin
  tamamı; `values` (YT2 uyumu) yalnızca onaylı grup talebindeki tek koşullu, jokersiz kuralları değiştirir, öznitelik
  kurallarına dokunmaz. Yanıtta `values` bu tek koşullu kuralların değerleri, `rules` hepsi. YT2'de yazılmış
  eşleyiciler aynı biçimdedir (grup talebinde tek koşullu kural). Yeniden onayda grup talebi değişirse onun
  koşulları yeni talebe geçer, başka özniteliklerin koşulları aynen kalır.
  Grup silinince eşlemesi de kalkar; operatör sağlayıcıyı yeniden onaylarsa eşleme yeni protokol / taleple
  yeniden yazılır, kaldırırsa eşleme de gider. Denetim `group.sso_set` (eklenen / çıkarılan sayısı, değer yok).
- **Neden yetkili:** `roles`: `[{role, key, group, default}]` — bileşik rol ve geliş yolu (doğrudan, `group`
  üzerinden ya da realm'in varsayılan rolünden `default: true`); `permissions`: `[{name, sources: [{role,
  group, default, implied_by}]}]` — `implied_by` kapsayan izin (ör. `x.manage` → `x.view`). Keycloak'tan,
  önbelleksiz.
- İzin kataloğunda `description` Türkçe metindir ve arayüzde çeviri anahtarıdır (ADR-023); `module` adın
  ilk parçası.
- Yazma uçları Keycloak'ta adlı kaynak açar; tekrar eden istek çoğalmaz, çakışma döner (`role_exists`,
  `group_exists`), bu yüzden `Idempotency-Key` almaz. Başka kurumun kişisi 404.

### Koleksiyonlar ve dokümanlar (1.3)

```
GET    /collections                      → [{id, name, description, allowed_groups, access, view_groups?,
                                              edit_groups?, delete_groups?, document_count, ready_count,
                                              failed_count, total_bytes, api_access, created_at, updated_at}]
POST   /collections   {name, description?, allowed_groups?, view_groups?, edit_groups?, delete_groups?,
                       api_access?}                                 (manage) → 201
PATCH  /collections/{id} {name?, description?, allowed_groups?, view_groups?, edit_groups?, delete_groups?,
                          api_access?}          (düzenler; erişim alanları değişiyorsa manage) → 200
GET    /collections/{id}/archive-impact   (düzenler) → {assistants, documents, busy_documents, trashed_documents,
                                              searches_30d: null}
POST   /collections/{id}/archive          (düzenler) → 204
POST   /collections/{id}/unarchive        (düzenler) → 204
DELETE /collections/{id}     (yalnızca arşivden; collections.delete ya da siler) → 204 | 202 {request}

GET    /collections/{id}/documents       (görür) → [{id, filename, mime_type, size_bytes, version, status,
                                              error, page_count, chunk_count, queue_position,
                                              created_at, updated_at}]
POST   /collections/{id}/documents       (düzenler) multipart `file` → 202 {document, replaced, unchanged}
GET    /documents/{id}/content           (görür) → {document, sections: [{heading_path, page_from, page_to,
                                              content}], truncated}
DELETE /documents/{id}                   (düzenler) → 204   Silinenler'e (geri alınır)
DELETE /documents/{id}?purge=true        (collections.delete) → 204   hemen kalıcı imha (KVKK)
GET    /collections/{id}/trash           (görür) → {retention_days, documents: [... deleted_at]}
POST   /documents/{id}/restore           (düzenler) → 200 doküman

POST   /collections/{id}/search {query, top_k?}   (1.4) → {chunks: [{content, document_id, filename,
                                              heading_path, page_from, page_to, score}]}
POST   /collections/{id}/chat {messages}          (1.5) → {answer, sources, steps}
```

- **Kademeler (YT3, `hisar_core/resource_access.py`):** kullanır (`allowed_groups`; boş = herkes) ⊂ görür
  (`view_groups`: doküman listesi ve içeriği) ⊂ düzenler (`edit_groups`: ad / açıklama, doküman yükleme ve silme)
  ⊂ siler (`delete_groups`). Grup ağacında üst gruba verilen kademe alt gruba iner. Modül izni bütün koleksiyonları
  kapsar: `knowledge.collections.manage` → düzenler, `content.view_all` → kullanır. Çıktıda kişinin kademesi
  `access` (`use` | `view` | `edit` | `delete`); `view_groups` / `edit_groups` / `delete_groups` yalnızca erişimi
  değiştirebilene (`manage`), diğerlerine `null`. Kullanamadığı koleksiyon → 404, kademesi yetmeyen → 403
  `forbidden`. Kademe grupları ve `api_access` yalnızca `manage` ile değişir (değer aynıysa düzenleyen de formu
  kaydeder). Her kademe en çok `resource_groups_max` grup.
- **Arşiv ve kalıcı silme (YT3 K12, K13):** arşivdeki koleksiyon (`archived_at`) aramada, asistanlarda, sohbette
  ve genel API'de kullanılmaz, yükleme `collection_archived` (409); görür ve üstü listede görür (asistanla aynı).
  Alım süren doküman varken arşivlenmez (`collection_busy`) ve kalıcı silinmez (`collection_delete_blocked`).
  Kalıcı silme yalnızca arşivden (`collection_not_archived`), `knowledge.collections.delete` (sahip) ya da `siler`
  kademesiyle; kademeyle gelen silme kurumda dört göz açıksa (herhangi bir bayrak) 202 + değişiklik isteği
  (`resource_delete`), onaylanınca aynı çağrı. Denetim kaydında etki özeti (doküman, Silinenler, bağlı asistanlar).
  Etki ekranında son 30 gün arama sayısı yok (arama kaydı tutulmuyor; `searches_30d: null`).
- **Silinenler:** doküman silme varsayılan yumuşak — parçalar aramadan hemen çıkar, kayıt ve ham dosya
  `deleted_retention_days` gün durur, geri alınır (yalnızca güncel sürümün parçaları yeniden aranır); süre dolunca
  zamanlanmış iş kalıcı siler. `purge=true` hemen kalıcı (yalnızca `knowledge.collections.delete`). Silinenler'deki
  adla yükleme `document_in_trash` (409). Genel API'nin `DELETE /v1/documents/{id}` da Silinenler'e taşır.
- **Doküman içeriği:** indekslenmiş metin (arama ve asistanın gördüğü hâli), parça sırasıyla; ham dosya
  indirilmez. Doküman düzeyi ACL yok: görebilen dokümanın tamamını görür. En çok
  `document_view_max_sections` parça (yapılandırma); fazlasında `truncated: true`.
- **Ad:** 1–80 karakter, kiracıda benzersiz (`collection_name_taken`); açıklama ≤ 500;
  kademe grupları grup yolu kuralıyla (segment `^[a-z0-9][a-z0-9_-]{0,40}$`, en çok 8 segment, yol ≤ 200;
  kademe başına en çok `resource_groups_max`).
  Gruplar değişince koleksiyonun tüm parçalarının `acl_groups`'u (kademelerin birleşimi; kullanır boşsa boş)
  aynı işlemde güncellenir.
- **Kısıtlar (docs/11):** `collections_per_tenant` (`collection_limit_reached`),
  `documents_per_collection` (`document_limit_reached`), `document_max_bytes`
  (`document_too_large`, 413 — gövde okunurken sınır aşılınca kesilir, tamamı belleğe
  alınmaz), `upload_per_hour` (`rate_limited`). `chunks_per_tenant` işçide denetlenir
  (doküman `failed`, sebep `chunk_limit_reached`).
- **Tür:** uzantı **ve** içerik imzası birlikte (`unsupported_document_type`, 415):
  PDF, DOCX, XLSX, PPTX, HTML, MD, TXT (ADR-017). Tarayıcının bildirdiği MIME türüne güvenilmez.
- **Sürüm:** koleksiyonda aynı adlı doküman varsa yeni sürüm olur (`version+1`,
  `replaced: true`); eski parçalar yeni sürüm `ready` olana kadar aranabilir kalır
  (docs/02 › Sürüm davranışı). İçerik aynıysa (sha256) yeni sürüm açılmaz: `unchanged: true`, 200.
- **Idempotency:** `Idempotency-Key` desteklenir (aynı anahtar + aynı içerik özeti → ilk
  yanıt; farklı içerik → `idempotency_key_reused`).
- **Durum** (`DocumentStatus`): `pending` → `processing` → `ready` | `failed`. `failed` olunca `error`
  aşağıdaki doküman hata kodlarından biridir; portal Türkçesini gösterir ("işlenemedi" yetmez,
  docs/10). `queue_position`: `pending` iken küresel sıradaki yeri (1 = sıradaki), aksi halde null
  — yalnızca sayı; başka kiracının dokümanına dair bilgi taşımaz.
- **Silme:** parçalar ve doküman satırı aynı işlemde **hemen** silinir (aramadan çıkar);
  Nesne deposundaki dosyalar ardından silinir, başarısız olursa süpürücü toplar (docs/02 › Silme davranışı).
  Koleksiyon silme tüm dokümanlarıyla aynı kural.

- **Arama denemesi (1.4):** koleksiyonu görebilen herkes arar (görünürlük kuralı aynı, görmediği
  → 404). rag-service'e giden gruplar: member için kendi grupları; owner/admin için kendi grupları +
  koleksiyonun grupları (doküman listesinde gördüğünü aramada da görür). `query` 1–500 karakter,
  `top_k` 1–20 (varsayılan 8; ayrıca `context_chunks` tavanı). Kısıt `search_per_minute`
  (`rate_limited`). `score` sıralama içindir (RRF; yeniden sıralayıcı varsa onun skoru), mutlak
  bir güven değeri değildir — portal göstermez.

- **Asistana sor (1.5):** koleksiyonu görebilen herkes. `messages`: 1–20 ileti, `role`
  `user`/`assistant`, her iletinin içeriği (rolü ne olursa olsun) kurumun `chat_message_max_chars` sınırında
  (önerilen 60.000; şema tavanı 100.000; aşımda 422 `validation_error`, iletide yalnızca sınır değeri), son ileti
  `user`. portal-api agent-service'i
  `assistant:document-assistant` ve `metadata.collection_ids = [id]` ile çağırır. Anahtar: kiracı
  takımında, portal-api'nin ürettiği **kısa ömürlü portal sohbet anahtarı** (1 saat,
  `metadata.purpose = portal-chat`, `user_groups` = aramadaki gruplar). Harcama kiracıya yazılır
  (ADR-009); anahtar Redis'te saklanır, anahtarlar listesinde görünmez, sayılmaz, kiracı askıya
  alınınca diğerleriyle engellenir. Kısıt `agent_calls_per_minute` (`rate_limited`). Hatalar:
  `assistant_unavailable` (502, agent-service / model yanıt vermiyor), `agent_busy` (429).

### Belge durumu kodları (HTTP yanıtı değil)

Doküman kaydının `documents.error` alanı (`status = failed`); HTTP yanıtıyla dönmez, bu yüzden HTTP
sütunu yok (hata kataloğu denetimi bu başlığı dışarıda tutar, `backend/tests/test_code_standard.py` S4).

| Kod | Ne zaman |
|---|---|
| `scanned_pdf` | PDF'te metin katmanı yok (taranmış); OCR henüz yok (ADR-017) |
| `encrypted_document` | Parolalı / şifreli dosya |
| `archive_too_large` | docx/xlsx/pptx açılmış boyutu ya da üye sayısı sınırı aşıyor (zip bombası; yüklemede 413 ile de döner) |
| `empty_document` | Ayrıştırma sonrası metin yok |
| `parse_failed` | Dosya bozuk veya biçim okunamadı |
| `chunk_limit_reached` | Kiracının `chunks_per_tenant` sınırı doluyor |
| `embedding_failed` | Gömme modeli yeniden denemelere rağmen yanıt vermedi |
| `processing_failed` | İndeksleme beklenmeyen bir hatayla durdu (ayrıntı ingest-worker logunda, H17) |
| `processing_timeout` | Eski kayıtlar: H17 öncesi süpürücünün işaretlediği takılı iş (artık üretilmez; kurtarma DBOS'un) |

### Konuşma geçmişi (ADR-032, yalnızca portal)

Konuşma, sohbet, ek, geri bildirim, soru konuları ve playground uçlarının uygulaması conversations modülündedir (M5,
ADR-068; şemalar `portal_api/api/conversations_schemas.py`). Uçlar ve biçimler değişmedi.

```
POST /collections/{id}/chat[/stream]      {message, conversation_id?}  → ChatOut + conversation_id
POST /assistants/{id}/chat[/stream]       {message, conversation_id?}  → ChatOut + conversation_id
POST /chat[/stream]                       {message, conversation_id?, attachment_ids?, project_id?}
                                                                         → ChatOut + conversation_id (genel asistan;
                                                                         project_id yalnızca yeni sohbette, KPA)
POST /chat/attachments[?raw=true]         multipart file  → 201 {id, filename, chars, truncated, image?}   (ADR-038, GR)
GET  /files/{id}                          → 200 dosya (her zaman ek olarak)                       (ADR-042)
DELETE /chat/attachments/{id}             → 204 (yalnızca gönderilmemiş ek)
GET  /conversations[?assistant_id=|collection_id=|kind=general|project_id=]  → [{id, target_kind, target_id,
                                                       target_name, title, message_count, created_at, updated_at,
                                                       project_id, project_name, project_lost}]
                                                       (kendi, en yeni önce, 50; süzgeçsiz: hepsi)
GET  /conversations/{id}                  → {conversation, messages[{role, content, sources[], created_at,
                                                       step_count?, steps_ms?}]}
GET  /conversations/{id}/messages/{seq}/steps  → cevabın araç adımları (ChatOut `steps` biçimi; yalnızca sahibi, KAY)
DELETE /conversations/{id}                → 204          DELETE /conversations → {deleted}
```

- İleti sınırı (GSA): portalın bütün sohbet gövdelerinde (`message`, durumsuz `messages[].content`, taslak denemesi
  `/assistants/preview/chat*` dahil) sınır kurumun `chat_message_max_chars` kısıtıdır (önerilen varsayılan 60.000;
  operatör kurum başına 1.000–100.000); şema tavanı 100.000 (`PortalChatMessageIn`). Aşan ileti 422 `validation_error`
  ("İleti boş olamaz, en fazla N karakter"; girdi yanıta yansımaz). Kayıtlı konuşmada modele giden geçmişteki
  kullanıcı ve asistan iletileri de bu sınırda kırpılır (sınır düşürülürse eski uzun ileti hata vermez). Gömülü pencere
  (`/embed/v1/chat*`) bu kısıta bağlı değildir.
- Ek (ADR-038): sohbet gövdelerinde (`/chat`, `/assistants/{id}/chat`, `/collections/{id}/chat`, akışlıları)
  `attachment_ids` yalnızca `message` ile. Ek kişinin ve gönderilmemiş olmalı (yoksa 404); ileti başına
  `chat_attachments_per_message`; konuşmanın eklerinin toplam metni `chat_attachment_chars`'ı aşarsa 409
  `attachment_budget_full`. Gönderilince soru iletisine bağlanır; konuşmanın bütün ekleri sonraki sorularda da
  modele gider. Yüklemede: 415 `unsupported_document_type`, 413 `document_too_large` / `archive_too_large`,
  422 `scanned_pdf` / `encrypted_document` / `empty_document` / `parse_failed` (OCR yok), 429 `rate_limited`.
  Ayrıntıda kullanıcı iletisi `attachments[{id, filename, chars, truncated, image?}]` (metin dönmez).
- **Sohbette resim (GR, K4–K8):** aynı uç PNG / JPEG / WebP'yi kabul eder (uzantı ve içerik imzası birlikte;
  uyuşmazsa ya da başka resim biçiminde 415 `unsupported_document_type`). Yanıtta `image: true`, `chars` 0 (metin
  bütçesini yemez); resmin kendisi ve nesne anahtarı hiçbir yanıtta dönmez. Sıra: 413 `document_too_large`
  (`chat_attachment_max_bytes`) → 403 `image_input_not_allowed` (kurum anahtarı kapalı) → 422
  `image_input_unsupported` (kurulumda görme modeli yok) → 503 `image_store_disabled` (depo sırrı yok) → 429
  `rate_limited` (saatlik ek sınırı ya da süreçte eşzamanlı çözme sınırı dolu) → 422 `parse_failed` (bozuk, bomba,
  süre aşımı); depoya ulaşılamazsa 502 `storage_unavailable`. Resim yüklemede temizlenir: biçim izin listesi, ilk
  kare, EXIF yönü piksele işlenir, uzun kenar katalogdaki görme modellerinin en büyük `max_side`'ına küçültülür, meta
  verisiz (EXIF, konum, ICC, XMP yok) WebP'ye yeniden kodlanır. `raw=true` resimde etkisizdir (sandbox'a girmez).
  Hedef asistan yüklemede bilinmez; modelin görmesi gönderimde ve koşuda denetlenir. Gönderimde kurum anahtarı
  yeniden okunur: kapalıysa bu iletinin yeni resmi 403 `image_input_not_allowed`, konuşmanın eski resimleri modele
  yalnızca adıyla gider. Resim konuşmayla saklanır ve konuşmayla (tekil / toplu silme, asistan ya da koleksiyon
  silinmesi, saklama süresi, kişinin kurumdan çıkarılması) silinir; gönderilmemiş resim 24 saatte; hiçbir resim
  `conversation_retention_days` + 1 günden uzun kalmaz (docs/02 › Sohbet resimleri).
- Genel asistan (ADR-037): yerleşik asistan, her zaman konuşma geçmişiyle; portal genel sohbetinde yetenekleri kurum
  anahtarlarıyla açılır (GY), API ve görevde dokümansızdır; `target_kind=general`, `target_id` yok. Kurum kapattıysa
  403 `general_assistant_disabled`. Geri bildirim verilir, paylaşılmaz.
  Kurum dosya eklemeyi kapattıysa (`file_upload`, GY) `attachment_ids` 403 `general_attachments_disabled`; karar ek
  aranmadan verilir (olmayan ya da başkasının ek kimliği de aynı yanıtı alır). Konuşmanın önceki ekleri o sürece
  modele ve sandbox'a gitmez, silinmez; anahtar açılınca geri gelir. Belge araması açıksa (`documents`) gruplar genel
  sohbete bağlı koleksiyonlarla asistandaki kuralla hesaplanır, kapalıysa boştur. Konuşma kimliği kalıcı çalışma
  alanının anahtarıdır (ADR-053; asistan sohbetiyle aynı).
- En çok bir süzgeç (`assistant_id`, `collection_id`, `kind`, `project_id`); birden çoğu 422 `validation_error`.
  `project_id`: o projedeki kendi sohbetlerin (KPA, PPY; projeye erişimin yoksa 404 `project_not_found`, kurumda
  projeler kapalıysa 403 `projects_disabled`). `project_id` alanı proje dışı sohbette `null`.
- Süzgeçsiz liste Sohbet ekranının geçmişidir; `target_name` asistan / koleksiyon adı; genel sohbette kurumun
  verdiği ad, yoksa "Genel asistan" (IKK; tek konuşma yanıtında da). Kullanım, sağlık, değer, koşu izi ve kullanım
  deseni yanıtlarındaki genel asistan adı da böyledir; operatörün sağlık ekranlarında sabit ad kalır.
- `message` biçiminde geçmiş sunucudan gelir (son 19 ileti + yeni soru; agent-service token bütçesiyle
  pencereler); `conversation_id` yoksa yeni konuşma açılır (başlık ilk sorudan). Soru + cevap (+ kaynaklar)
  yalnızca cevap başarılıysa yazılır; akışta son olayda. `messages` biçimi (durumsuz) taslak deneme ve eski
  istemciler için kalır, saklanmaz; ikisi birlikte `validation_error`.
- Konuşmayı yalnızca sahibi görür: kurum yöneticisi dahil başkası `not_found`. Başka hedefin konuşma kimliği
  `not_found`. Konuşma `conversation_messages_max` iletiye ulaşınca `conversation_full` (409).
- **Cevabın araç adımları (KAY):** ileti yalnızca adım sayısını ve cevabın süresini (`step_count`, `steps_ms`) taşır;
  adımlar ayrı uçtan okunur. Sonuçtan ne saklandığı araca göredir (docs/02 › Cevabın araç adımları): web aramasında
  yalnızca `query` ve `count`, dokümanda yalnızca `found_titles` (dosya adı ve başlık; canlı cevapta da bu alan). `link`
  saklanmaz. Adım saklanmamışsa (eski cevap, kullanıcı iletisi, `conversation_steps_chars` 0) boş liste; konuşma
  başkasınınsa (kurum yöneticisi dahil) ya da ileti yoksa 404 `not_found`.
- API anahtarı ve gömülü pencere durumsuz kalır (OpenAI uyumlu; geçmişi istemci yollar).

### Kişisel projeler (KPA, ADR-110; paylaşım PPY, Ek 1; yalnızca portal)

Kullanıcının genel sohbette açtığı kendi projeleri: ad ve kalıcı talimat; projenin sohbetleri genel sohbette o
talimatla çalışır. Sahibi projeyi kişilerle, gruplarla ya da bütün kurumla paylaşır. Uygulama conversations modülünde
(`modules/conversations/services/projects.py`, `project_shares.py`; şemalar `portal_api/api/conversations/schemas.py`,
`project_schemas.py`). İzin `conversations.chat.use` (serviste `actor.require`).

```
GET    /projects                 → [ProjectOut]          (kendi, en son güncellenen önce)
POST   /projects                 {name, instructions?}  → 201 ProjectOut        (Idempotency-Key)
GET    /projects/{id}            → ProjectOut
PATCH  /projects/{id}            {name?, instructions?, version?} (en az bir alan)  → ProjectOut
DELETE /projects/{id}            → 204                   (proje ve sahibin sohbetleri; geri alınamaz)

GET    /projects/{id}/prompts              → [ProjectPromptOut]            (eklenme sırasıyla)
POST   /projects/{id}/prompts              {name, body}  → 201 ProjectPromptOut
PATCH  /projects/{id}/prompts/{prompt_id}  {name?, body?, version?} (en az bir alan)  → ProjectPromptOut
DELETE /projects/{id}/prompts/{prompt_id}  → 204

GET    /projects/shared?scope=shared|org   → {items: [ProjectCardOut], truncated}     (başkalarının; en çok 200)
POST   /projects/share-candidates          {query}  → {people: [{user_id, email}], groups: [yol]}
GET    /projects/{id}/shares               → ProjectSharesOut                          (yalnızca sahip)
PUT    /projects/{id}/shares               {version, users[{user_id, level}], groups[{path, level}], everyone}
                                           → ProjectSharesOut                          (yalnızca sahip; listenin tamamı)
DELETE /projects/{id}/shares/me            → 204                                       (paylaşımdan ayrıl)

ProjectOut = {id, name, instructions, conversation_count, created_at, updated_at,
              access: owner | edit | view, owner_email?, sharing?: {users, groups, everyone}, can_leave, version}
ProjectPromptOut = {id, name, body, created_at, updated_at, version}
ProjectCardOut = {id, name, summary, owner_email, access, can_leave, updated_at}
ProjectSharesOut = {version, users[{user_id, email, level}], groups[{path, level}], everyone}      level: view | edit
```

- **Gizlilik ve yetki:** erişim tek kuraldan: sahip > düzenleyen > görüntüleyen; kişi, grup (üst gruba verilen alt
  gruplara iner) ve bütün kurum satırlarından en geniş olan geçerli. Görüntüleyen projeyi ve prompt'ları okur;
  düzenleyen adı, talimatı ve prompt'ları yazar; paylaşım ve silme yalnızca sahibin. Görüp yetkisi yetmeyen 403
  `forbidden`. Erişimi olmayan (kurum yöneticisi dahil), başka kurumun ya da olmayan proje aynı 404
  `project_not_found`; 403 varlığı sızdırırdı. Kurum kullanıcısı olmayan kimlik 403 `forbidden`.
- **Kurum kısıtı:** kişi başına sayı `projects_per_user` (önerilen varsayılan 20); dolunca `POST` 409
  `project_limit_reached`. **0 = projeler kurumda kapalı:** bütün proje uçları 403 `projects_disabled`; veri silinmez,
  kısıt açılınca projeler geri gelir. Talimat uzunluğu `project_instructions_chars` (önerilen 20.000; tavan 20.000, şema
  tavanı da 20.000); aşan talimat 422 `validation_error`. Ad 1–80 karakter (boşluklar sadeleşir), aşarsa 422.
- **Hazır prompt'lar (PPY, ADR-110 Ek 1):** proje sayfasında saklanan ad (1–80) + metin; kişi seçince yazma kutusuna
  gelir, kendiliğinden gönderilmez, sistem istemine girmez. Okumak görüntüleme, yazmak düzenleme yetkisi ister
  (proje görünmüyorsa 404 `project_not_found`); prompt bu projede değilse 404 `project_prompt_not_found`.
  Projedeki sayı `project_prompts_max` (önerilen 20, aralık 0–50); dolunca ya da 0 iken `POST` 409 `project_prompt_limit_reached`, var olanlar kalır
  (eşzamanlı eklemeler proje başına sıralanır). Metin en çok kurumun `chat_message_max_chars`'ı (şema tavanı 100.000),
  aşarsa 422 `validation_error`; değişmeyen metin düşürülen sınıra takılmaz. Kayıtta koruma denetiminden geçmez,
  iletiyle gönderilince geçitte denetlenir. Denetim kaydında (`project.prompt_created`, `project.prompt_updated`,
  `project.prompt_deleted`) yalnızca kimlikler, kişi ve metin uzunluğu.
- **Paylaşım (PPY, ADR-110 Ek 1):**
  - `project_shares_max` (önerilen 50, aralık 0–200) kişi ve grup satırlarını sayar; bütün kurum sayılmaz. **0 = paylaşım
    kapalı:** paylaşım uçları ve arama proje aranmadan 403 `project_sharing_disabled`, paylaşımla gelen kişi 404; satırlar
    silinmez, açılınca geri gelir. Projeler kapalıysa bütün uçlar 403 `projects_disabled`.
  - `PUT` listenin tamamını yazar; `version` zorunlu (eksikse 422, güncel değilse 409 `project_conflict`). Bulunamayan kişi
    ya da grup 422 `validation_error`, `details` = `{field: "users.<i>" | "groups.<i>", issue: "not_found"}` (başka
    kurumun kişisi ile hiç olmayan aynı yanıtı alır); sınır, yinelenen özne ve sahibin kendisi `{field: "shares", issue:
    "too_many" | "duplicate" | "owner"}`. Yalnızca yeni eklenen özneler aranır, sınır yalnızca yeni özne eklenince bakılır.
  - Bütün kuruma (yalnızca görüntüleme) açmak `conversations.projects.share_org` ister (yoksa 403 `forbidden`); kapatmak ve
    açıkken öteki satırları değiştirmek istemez.
  - `scope=shared` kişiye ya da grubuna verilenler, `scope=org` bütün kuruma açılanlar; kendi projelerin ikisinde de yok.
    `summary` talimatın ilk satırı (en çok 200 karakter). `scope` zorunlu.
  - `sharing` yalnızca sayıdır; kimlerle paylaşıldığı yalnızca sahibin listesinde. Paylaşım yoksa ya da kapalıysa `null`.
    `owner_email` yalnızca başkasının projesinde.
  - Ayrılma yalnızca kişiye doğrudan verilen satırı siler (`can_leave`); grubuyla ya da bütün kurumla gelen 403 `forbidden`.
  - Arama: e-postanın `@` öncesi ve grup adı, 2–100 karakter, en çok 10 kişi (kendisi hariç) ve 10 grup; joker karakter yok.
    `@` öncesi 2 karakterden kısaysa kişi dönmez (`a@`).
    Metin gövdede gider ve loglanmaz. Kişi başına dakikada `project_share_search_per_minute`, aşarsa 429 `rate_limited`.
  - Denetim kaydı: `project.shared` (özne kimliği ya da grup yolu, eski ve yeni yetki), `project.org_opened`,
    `project.org_closed`, `project.left`; e-posta ve proje adı yok.
- **Sürüm kilidi:** talimat, ad ve paylaşım yazmaları ile ayrılma `version`'ı artırır; prompt'un kendi `version`'ı var.
  İstekteki `version` güncel değilse 409 `project_conflict`. `version` verilmese de yazma, isteğin başında okunan sürüme
  bağlıdır: koruma denetimi sürerken araya giren değişiklik ezilmez, yetkisi kalkan kişi yazamaz.
- **Talimatın koruması (security KPA §3):** talimat sistem istemine girer ve geçit sistem iletisini yargılamaz; bu
  yüzden kayıtta (`POST` ve talimatı değişen `PATCH`) kurumun varsayılan koruma profiliyle, girdi tarafında denetlenir
  (Koruma › Etkinlik'te görünür). Boş talimat ve yalnızca ad değişikliği denetlenmez. Uygulanan engelde 400
  `content_blocked` (`details`: `rule`, `side` = `input`; kurumun ret metni varsa ileti odur ve `{field: "message",
  issue: "tenant"}`); izle kipindeki "engellenirdi", işaret ve yönlendirme kaydı engellemez. Maskelenen talimat maskeli
  saklanır ve yanıtta maskeli döner. Kural denetimi metnin tamamına bir kez, anlam denetimi (yargıç) metnin tamamına
  6.000 karakterlik örtüşen pencerelerle bakar (20.000 karakterde dört paralel çağrı, docs/05 › Koruma yargıcı); tek
  pencere bile zaman aşımı, bütçe ya da hata nedeniyle denetlenemezse kayıt 503 olur ve hiçbir şey yazılmaz. Koruma
  servisine ulaşılamazsa ya da yargıç denetleyemediyse 503 `guard_service_unavailable`; metin uzunluğu 422
  `guard_text_too_long`, profil yoksa 404 `guard_profile_not_found` (aktarılan kodlar). Denetimden sonra saklanacak
  (maskeli) metin de `project_instructions_chars`'ı aşarsa 422 `validation_error`. Ret ve kesintide hiçbir şey yazılmaz;
  denetim veritabanı işlemi dışında beklenir, yazma işleminde kurum kısıtı, yetki, sürüm ve sayı yeniden doğrulanır
  (eşzamanlı açmalar kişi başı kilitle sıralanır). Talimat ve ad loglanmaz; denetim kaydında (`project.created`,
  `project.updated`, `project.deleted`) yalnızca kimlik, kişi ve sayılar (talimat uzunluğu, silinen ve projesiz kalan
  başka kişilerin sohbet sayısı).
- **Idempotency:** `POST`'ta aynı `Idempotency-Key` ve gövdeyle tekrar yeni proje açmaz, ilkinin güncel hâlini döner;
  başka gövdeyle 422 `idempotency_key_reused`.
- **Projede sohbet (KPA adım 4):** `POST /chat[/stream]` gövdesinde `project_id` yeni genel sohbeti o projeye
  yazar (`conversation_id` ile birlikte 422 `validation_error`; asistan ve koleksiyon sohbetinde alan yok). Projeye
  erişimin (görüntüleme yeter) yoksa 404 `project_not_found`, kurumda projeler kapalıysa 403 `projects_disabled`. Devam
  isteğinde proje konuşmanın kendi kaydından okunur (istemciden alınmaz); yetki ve talimat her turda güncel kayıttan
  okunur ve talimat koşu bağlamına girer (`metadata.hisar_project = {instructions, shared}`, yalnızca portal sohbet
  anahtarıyla; proje adı, kimliği ve sahibi gönderilmez). Talimat boşsa, erişimin kalktıysa ya da kurum projeleri
  kapattıysa anahtar konmaz: var olan proje sohbeti talimatsız sürer. Proje sohbeti bugünkü saklama süresine tabidir; saklama
  süpürücüsü projeyi silmez.
- **`shared` işareti (PPY, ADR-110 Ek 1 madde 6):** talimat gönderilen her koşuda açıkça `true` ya da `false`. Çağıran
  projenin sahibi değilse, düzenleme yetkisi verilmiş biri varsa ya da kayıtlı talimatı son değiştiren sahibi değilse
  `true`; harness kişisel belleği kapatır (docs/07). Düzenleyenin ayrılması, yetkisinin, hesabının ya da grubunun
  gitmesi işareti kaldırmaz, sahibin talimatı değiştirip kaydetmesi kaldırır. `project_shares_max = 0` iken düzenleme
  yetkileri sayılmaz, başkasının yazdığı metin sayılır.
- **Erişimin kalkması (PPY):** `GET /conversations` ve `GET /conversations/{id}` proje sohbetinde `project_id` ve
  `project_name` döner. Paylaşım kalktıysa ikisi `null`, `project_lost` `true`; sohbet sürer, yeniden paylaşılınca bağ
  geri görünür. Projesi silinen sohbette bağ da gittiği için `project_lost` `false`'tur. `projects_per_user = 0` kayıp
  sayılmaz. Cevap beklenirken paylaşım kalkar ya da başkasının projesi silinirse cevap yine döner ve yeni sohbet projesiz
  kaydedilir; kendi projesini silen 404 `project_not_found` alır, sohbeti kaydedilmez (akışta hata olayı).
- **Silme:** proje silinince sahibin sohbetleri, iletileri, ekleri, geri bildirimi (CASCADE) ve sohbet resimleri (işlem
  sonrası; silinemezse süpürücü) gider — tekil sohbet silmesiyle aynı temizlik. Başkalarının projedeki
  sohbetleri projesiz, olağan genel sohbet olarak kalır; ayrı bir not taşımaz. `conversation_count` isteyenin kendi
  sohbetleridir (silme onayındaki sayı). Kullanıcı kurumdan çıkarılınca paylaştıkları dahil projeleri gider.

### Asistan istatistiği ve soru konuları (ADR-033, owner/admin)

```
GET /assistants/{id}/insights?start&end   → {assistant_id, slug, name, start, end, totals, daily[], health,
                                              guard_blocks[], connections[], recent_errors[], evals[{run_id,
                                              finished_at, total, passed, partial, failed, score}], retention_days,
                                              topics_enabled, topics[{label, questions, people, not_found}],
                                              topics_computed_at, satisfaction}
GET /tenants/me/question-insights          → {enabled, changed_by, changed_at, retention_days, min_people}
PUT /tenants/me/question-insights          {enabled}  (yalnızca owner; kapatınca sorular ve konular silinir)
PUT    /assistants/{id}/access {allowed_groups, view_groups?, edit_groups?, delete_groups?}  → Assistant
                                                 (studio.assistants.manage; AY: kullanır boş = herkes; verilmeyen kademe
                                                 değişmez; kademe başına resource_groups_max; yayın gerektirmez)
PUT    /assistants/{id}/avatar {preset}          → Assistant   (düzenler; 40 hazır YZ avatarı, ADR-039)
POST   /assistants/{id}/avatar/upload multipart → Assistant   (PNG/JPEG/WebP ≤ 1 MB, ≥ 256², kareye yakın)
DELETE /assistants/{id}/avatar                   → Assistant   (varsayılana dön)
GET    /assistants/{id}/avatar.webp              → image/webp  (asistanı kullanabilen; ETag)
GET /tenants/me/general-assistant          → {enabled, instructions, changed_by, changed_at, code_exec, file_upload,
                                              documents, user_memory, web_search, plan_mode_allowed, charts,
                                              presentations, voice_call, reasoning_effort, image_input, voice,
                                              voice_available, name, avatar}
                                              (chat.use; ADR-037)
                                              (instructions (AHD2): kaydı olmayan kurumda varsayılan metin döner;
                                              kurum değiştirir ya da boşaltır, boş kaydedilen boş kalır)
                                              (image_input (GR): genel sohbetin rolünün (strong) modeli resim
                                              görüyor mu — `GET /models` › `vision`; kurum anahtarı ayrı:
                                              `GET /tenants/me` kısıtları › image_input_allowed)
                                              (voice (GSS): genel sohbet görüşmesinin sesi — hazır ses adı ya da
                                              kurum sesinin UUID'si; null = seçilmedi, görüşme sesi Duru.
                                              voice_available: sesin (seçilmediyse Duru'nun) kurumda
                                              kullanılabilirliği, kurum düzeyinde ve çağırandan bağımsız; false →
                                              görüşme Duru ile konuşur; null → kurulum seslendiremiyor (ses rolü ya
                                              da kayıt defteri yok); neden ya da ses adı yanıtta yok)
PUT /tenants/me/general-assistant          {enabled, instructions? ≤ 4000, name? (1–40), avatar?, code_exec?, file_upload?, documents?,
                                              user_memory?, web_search?, plan_mode_allowed?, charts?,
                                              presentations?, voice_call?, reasoning_effort?, voice? (1–40)}
                                              → aynı
                                              (studio.assistants.manage)
                                              (instructions verilmezse değişmez, "" boşaltır; name, avatar (IKK):
                                              verilmezse değişmez, null boşaltır; avatar hazır simge
                                              (`preset:<ikon>-<ton>`), değilse 422 avatar_invalid; name'de görünmeyen
                                              karakter 422; anahtarlar verilmezse değişmez;
                                              reasoning_effort (RE): anahtar yoksa değişmez, null boşaltır, genel
                                              sohbetin rolünün (strong) modelinin `GET /models` › `reasoning.levels`
                                              listesinde olmayan 422 validation_error, field: reasoning_effort;
                                              varsayılan null = gönderilmez, sunucu varsayılanı;
                                              voice_call (GSA): genel sohbette sesli görüşme, varsayılan kapalı;
                                              voice (GSS): anahtar yoksa değişmez, null boşaltır (görüşme sesi);
                                              kabul: örnekli ve kurulumda seslendirilebilen hazır ses ya da kurumun
                                              onaylı, gruba kısıtsız sesi; öteki her ses ("default", bilinmeyen,
                                              başka kurumun, onaysız, askıda, geri çekilmiş, gruba kısıtlı) tek
                                              422 validation_error, field: voice — neden ayırt edilmez; anahtar
                                              kapalıyken de saklanır; kayıtlı sese eşit değer sonradan uygunsuz
                                              olsa da denetlenmez ve değişmez, öteki alanlar kaydedilir; kurum
                                              sesi kimliği kanonik UUID (küçük harf, tireli) saklanır)
POST /tenants/me/general-assistant/setup   {name (1–40), instructions (1–4000), avatar?} → GET ile aynı
                                              (studio.assistants.manage; IKK: ilk kurulum. Tek yazımda kaydeder ve
                                              setup_state `done` olur; zaten bitmişse 409 general_setup_done, hiçbir
                                              şey yazılmaz. Boşluktan ibaret ad ya da talimat 422. enabled,
                                              anahtarlar, ses ve düşünme seviyesi değişmez; avatar verilmezse kalır)
GET /chat-preferences                      → {reasoning_effort | null}   (conversations.chat.use; GDS)
PUT /chat-preferences                      {reasoning_effort | null} → {reasoning_effort | null}   (aynı izin)
   Kişinin kendi genel sohbet tercihi; kişi başına kalıcı, kimlik oturumdan. null = kurumun seçimi (genel asistan
   ayarındaki reasoning_effort, o da boşsa modelin varsayılanı); saklı seviye bugünkü modelin listesinde değilse de
   null döner. Listede olmayan 422 validation_error (field: reasoning_effort, issue: unsupported). Belleğim ayarı ve
   "tümünü sil" bu seçimi değiştirmez. Yalnızca portal genel sohbetinde uygulanır (docs/07 › Düşünme seviyesi).
GET /tenants/me/general-assistant/collections → {collection_ids[]}   (studio.assistants.manage; GY)
PUT /tenants/me/general-assistant/collections {collection_ids[] ≤ 20} → {collection_ids[]}   (studio.assistants.manage)
```

- **Genel sohbet yetenekleri (GY, ADR-037 eki):** anahtarlar kurumun genel sohbetinde kod çalıştırma, dosya ekleme,
  belge araması, kişisel bellek ve web aramasını açar / kapatır. Varsayılan web araması kapalı, öbürleri açık.
  PUT'ta gönderilmeyen (ya da `null`) anahtar değişmez. Web araması ayrıca kurumun web araması iznini ister
  (ADR-107). Ayar yanıtı herkese açıktır ve bağlı koleksiyon taşımaz.
- **Genel sohbete bağlı koleksiyonlar:** bağı bütünüyle değiştirir; tekrarlanan kimlik bir kez sayılır. Kurumda
  olmayan (başka kurumun) koleksiyon `collection_not_found` (404), arşivdeki `collection_archived` (409), 20'den
  fazlası `validation_error` (422). Sohbette kullanıcı yalnızca erişebildiği bağlı koleksiyonda arar. Üye
  `forbidden`. Denetim kaydı `general_assistant.changed` içeriksizdir: anahtar durumları ayrı alanlarda, görüşme
  sesinin kimliği (`voice`, GSS; ses adı değil), bağlı koleksiyon sayısı, ad ve talimat var mı, kurulum durumu;
  talimat metni, verilen ad ve koleksiyon adı yok. Kurulumun bitişi `general_assistant.setup_completed`, aynı ayrıntıyla.
- **Ad ve ilk kurulum (IKK, ADR-037 eki):** ad ve simge yalnızca ekranda görünür, modele gitmez. `setup_state` portal
  ekranının akışıdır, yetki sınırı değildir: API, gömülü sohbet ve sesli görüşme `pending` kurumda da çalışır.
  `reminder` yalnızca ad ya da talimat gerçekten değişince `done` olur; anahtar kaydı işareti değiştirmez.

- **Asistana grup erişimi (AY, ADR-071):** `allowed_groups` koleksiyon kuralıyla aynı: boş = kurumdaki herkes; dolu =
  yalnızca grubu kesişen üye (owner/admin hepsini görür). Erişemediği asistan üyeye liste ve ayrıntıda yok (404),
  çalıştırmada `assistant_not_found`; gömmede oturumun grubu kesişmeli; **API anahtarı kısıtlı asistanı çağıramaz ve
  Agent Protocol listesinde görmez** (K1 a). Erişimi kalkan kullanıcı eski sohbetini okur, yeni ileti
  `assistant_access_removed` (403). Alt asistan son kullanıcının erişimiyle çözülür.

- Üye `forbidden`. Kalite skoru = geçen / toplam, taslak denemesi sayılmaz, en yeni 5 koşu.
- Konular kurum açınca gece hesaplanır; yalnızca en az `min_people` farklı kişinin sorduğu konular döner; kimin
  sorduğu hiçbir uçta yok. `GET /tenants/me` → `question_insights` (sohbet ekranında çalışana not).

### Geri bildirim ve değerlendirme adayları (ADR-036)

```
PUT    /conversations/{id}/messages/{seq}/feedback   {rating 1|-1, reason?, note?, share}  → {rating, reason, note, shared}
DELETE /conversations/{id}/messages/{seq}/feedback   → 204 (geri çek; paylaşılan içerik de silinir)
GET    /assistants/{id}/eval/candidates              → [{id, rating, reason, note, question, answer, sources[], created_at}]
POST   /assistants/{id}/eval/candidates/{cid}/accept {question, expected, must_include[], source?, refuse, tag?} → set
POST   /assistants/{id}/eval/candidates/{cid}/dismiss → 204
```

- Geri bildirim yalnızca kendi konuşmandaki asistan cevabına (başkasınınki 404, yönetici dahil; kullanıcı
  iletisine 422). `seq` sohbet cevabındaki `message_seq` ya da konuşma ayrıntısındaki `messages[].seq`.
- `share`: soru + cevap kişisel veri desenleriyle maskelenip saklanır, aday olur. Yalnızca asistan sohbetinde;
  koleksiyon sohbetinde yok sayılır. Paylaşılmazsa yöneticiye yalnızca sayı (`insights.satisfaction`).
- Adaylar owner/admin; üye `forbidden`. Kabul seti doğrular (kota); soru sette zaten varsa 409
  `eval_case_duplicate` (soruyu düzenle ya da adayı yoksay); bitmiş aday 409 `eval_candidate_closed`.
- `GET /assistants/{id}/insights` → `evals[]`: kayıtlı taslak ya da sürümle biten son 5 koşu, en yeni önce; kaydedilmemiş
  ayarla koşanlar ve yan yana koşunun taban kolu girmez, sayıdan da yemez (DKD).
- `GET /assistants/{id}/insights` → `satisfaction {up, down, reasons{}, pending_candidates}`.

### Kurum SSO'su (ADR-034, owner/admin)

```
GET    /tenants/me/sso                → {status, config|null, service_provider{redirect_uri, saml_entity_id,
                                          saml_metadata_url}, dns_name, dns_value, claim_defaults}
PUT    /tenants/me/sso                {protocol oidc|saml, provider entra|adfs|google|okta|other, metadata_url,
                                       client_id?, client_secret? (boş = koru), domain, email_claim?, group_claim?}
POST   /tenants/me/sso/verify-domain  → SSO   (`_hisar-sso.<alan>` TXT `hisar-sso=<değer>`)
POST   /tenants/me/sso/submit         → SSO   (operatör onayına)
PUT    /tenants/me/sso/enabled        {enabled} → SSO   (owner; yalnızca etkin bağlantıda)
DELETE /tenants/me/sso                → 204 (owner; canlı olmayan istek)
```

- Kurma, doğrulama, gönderme, aç/kapa yalnızca owner; admin görür; üye `forbidden`. Grup eşlemesi grup başına:
  `/settings/groups/{name}/sso` (YT2 K7; eski `PUT /tenants/me/sso/groups` ve `config.group_map` kalktı).
- `status`: `none | draft | submitted | rejected | live | live_pending | live_draft | disabled`. İstemci sırrı hiçbir
  uçta dönmez (`has_secret`); onay ya da retle veritabanından silinir.
- Girişte kurumun sağlayıcısından gelen kişi (Keycloak `identity_provider` notu `sso-<kurum>`) e-posta alanı kurumun
  doğrulanmış alanıysa ilk girişte `member` olarak eklenir; grupları Keycloak'ın IdP eşleyicisi her girişte sağlayıcıya
  göre yazar (eşlenen gruplar), `users.groups` belirteçteki `groups`'tan.

### Akış (ADR-022)

Portal sohbet uçlarının her birinin akışlı eşi vardır: `POST /collections/{id}/chat/stream`,
`/assistants/{id}/chat/stream`, `/assistants/preview/chat/stream`, `/chat/stream` (genel asistan) — gövde aynı,
yanıt `text/event-stream`:

```
data: {"type": "queued", "position": 2}                                         ← kurumun kapısı doluyken (ADR-087)
data: {"type": "queued", "position": 1, "reason": "code"}                       ← kod çalıştırma sırası (0: sıra geldi)
data: {"type": "status", "text": "Belgelerde arıyor"}                           ← araç başladı (göç 0096)
data: {"type": "step", "tool": "search_documents", "ok": true, "arguments": {...}}
data: {"type": "delta", "text": "Yıllık izin "}
data: {"type": "done", "answer": "...", "sources": [...], "steps": [...], "usage": {...}, "duration_ms": 0}
data: {"type": "error", "code": "assistant_unavailable", "message": "..."}      ← yalnızca akış ortasında
```

`queued`: kurumun eşzamanlı asistan sınırı (`agent_concurrency`) dolu, koşu sırada (ilk gelen ilk girer); sıradaki yer
değiştikçe yeniden gelir, sıra gelince koşu kendiliğinden başlar. Müşteri API'sinde aynı bilgi `hisar` parçasında
(`{"type": "queued", "position": n}`), Agent Protocol'de `custom` olayında; akışsız çağrı sessizce bekler.
`agent_queue_wait_s` (arka planda `agent_queue_wait_background_s`) içinde sıra gelmezse `agent_busy`.
**Kod çalıştırma sırası (CAK)** aynı olayı isteğe bağlı `reason: "code"` ile yollar; asistan sırasında alan yoktur:
- `position: 0` sıra geldi demektir, sıra yazısı kalkar; yalnızca `reason: "code"` ile gelir. Hiç beklenmediyse olay
  gelmez.
- Koşuda birden çok kez ve cevap metninden sonra da gelebilir; 0'dan sonra yeniden 1 ve üstü gelebilir. Bekleme
  sürerken son olay 15 sn'de bir aynen yinelenir (iki sırada da).
- İstemci tanımadığı `reason`'ı genel sıra sayar. Bekleme süresi (`sandbox_queue_wait_s`) dolarsa 0 gelmez; sırayı
  kod adımının `ok: false` olan `step`'i, alt asistan ya da alt görev beklediyse ana akışın sonraki olayı kapatır.
  İstemci sıra yazısını her `delta`, `status` ve `step`'te kaldırır.
- Olay koşu düzeyindedir, çağrı kimliği taşımaz: paralel kod çağrılarında 0 yalnızca bekleyen kalmayınca gelir.
- `/v1/runs` akışında sıra olayı görünmez.
`status`: bir araç çalışmaya başladı; metin kurumun bekleme ifadesinden (göç 0096, `/tenants/me/wait-phrases`), araç
adı taşımaz; araç bitince `step` gelir. Müşteri API'sinde ve sesli görüşmede aynı bilgi `hisar` parçasında
`{"type": "step_started", "kind", "status" (ses türlerinde null), "say"}` (`say`: sıradaki sesli ara cümle), Agent
Protocol'de `custom` olayında. Gömülü pencere (`/embed/v1/chat/stream`) de `status` alır.
Araçtan önceki söz de akar ve son cevapta yer almayabilir; yetkili cevap `metadata.answer`.
`done.answer` yetkili cevaptır. Akış öncesi hatalar normal HTTP hata yanıtıdır; ilk 15 sn'de hiç olay gelmezse yanıt
200 ile başlar, veri gelene kadar 15 sn'de bir ":" ile başlayan SSE yorum satırı gider ve sonraki hata `error` olayıdır
(kod aynı). `CHAT_STREAMING=false` kurulumunda aynı uç `delta` + `done` döner. Asistanın `stream: false` ayarında da
cevap sonda tek `delta` + `done`'dır; öncesinde yalnızca `queued` ve yorum satırı gelebilir (CAK).
`GET /auth/me` → `features.chat_streaming`. Müşteri API'sinde `stream: true` artık gerçek akış (son parçada
`metadata.answer`, araç adımları `hisar` alanında); asistanın `stream` ayarı kapalıysa tek parça.

### Playground (1.10.5)

```
GET  /models            → [{role, name, context, sampling, reasoning, vision}]   kurumun asistanda ve playground'da
                           seçebileceği modeller (H18): rol saklanır, ekranda modelin gerçek adı (`hisar-…`); inference
                           `available_models`. `sampling` (MAY): asistanın Gelişmiş bölümünde ayarlanabilen
                           parametreler [{name: top_p|top_k|min_p|presence_penalty|frequency_penalty|
                           repetition_penalty, integer, low, high, default, step}] — aralık ve öneri (`default`)
                           models.toml'da model başına; şemasız modelde []. `reasoning` (RE): Davranış
                           adımındaki düşünme seçimi {levels: [none|minimal|low|medium|high|xhigh|max] (azdan
                           çoğa), default (alan boşken sunucunun uyguladığı), suggested (yeni asistanın ön değeri)}
                           — models.toml'da model başına; yeteneği olmayan modelde null (alan görünmez). `vision`
                           (GR): modelin resim girdisi {max_images} (istek başına en çok resim) — models.toml'da
                           model başına; görmesiz modelde null (ek düğmesi resim kabul etmez)
GET  /playground/models → [{role: strong|medium|embedding|stt|tts|reranker, name,
                            kind: chat|embedding|transcription|speech|rerank, context?, dimensions?}]
                           API'de kullanılan ad (models.toml, ADR-026); inference `api_models` (MH). Ses ve yeniden
                           sıralama rolü yalnızca katalogda açıksa; reranker yalnızca adı için (genel API'de
                           çağrılmaz). `context` ses modelinde yok; `dimensions` yalnızca gömme modelinde
```

- Playground asistan denemesidir (`POST /assistants/{id}/chat[/stream]`, taslakla `draft`). Düz model sohbeti
  (`POST /playground/chat[/stream]`) UX1'de (2026-10-16) kalktı: sohbet ekranında genel asistan var; düz model
  API'de `/v1/chat/completions` ile kullanılır.
- `system_prompt` ≤ 8000, boşsa gönderilmez. `embedding` ve gerçek model adları reddedilir (ANAYASA §7.5).
- Asistan denemesi ayrı uç değil: `POST /assistants/{id}/chat` (yönetici kaydetmeden model, sıcaklık ve
  koleksiyon daraltmayı `draft` ile dener). Tüm sohbet yanıtları artık `usage` ve `duration_ms` taşır.

### Katalog ve asistanlar (1.6, 1.10.4)

Asistan, skill, yayın, sürüm, avatar, gömme ayarı, kurum talimatı ve genel asistan uçlarının uygulaması studio
modülündedir (M4, ADR-067; portal router'ları studio sözleşmesini çağırır, şemalar `portal_api/api/studio_schemas.py`).
Uçlar ve biçimler değişmedi.

```
GET    /catalog/assistants              → [{slug, version, name, description, document_types,
                                            example_questions, verified, evaluation, definition, category,
                                            task_prompt, published_at, listed?, how_it_works?, data_note?}]
                                            (SGT: `listed: false` şablon seçim ızgarasında gösterilmez, yanıtta
                                            kalır ve kurulabilir — vitrin düzeni, gizlilik değil; `how_it_works`:
                                            [{text, note, optional}] kartın "Nasıl çalışır" satırları,
                                            `data_note`: "Hangi verilerle çalışır" notu; ikisi tanıma girmez)
GET    /catalog/skills                  → [{slug, name, category, description}]
GET    /assistants                      → [AssistantOut | AssistantShowcaseOut]  (`access` ayırır; YT3 K7)
                                            vitrin: {id, slug, model_name, name, description, template_slug,
                                            template_name, verified, avatar, published_version, published_at,
                                            archived_at, voice, code_exec, image_input, access: "use"}
                                            (`voice` / `code_exec` / `image_input` yayın sürümünden: sohbetin
                                            çalıştırdığı; `image_input` (GR) yayın sürümünün model rolü resim
                                            görüyor mu — `GET /models` › `vision`; yayınsızda null; kurum anahtarı
                                            ayrı: `GET /tenants/me` kısıtları › image_input_allowed)
                                            tanım: vitrin + {definition, collection_ids, allowed_groups,
                                            view_groups?, edit_groups?, delete_groups?, ..., access: view|edit|delete}
POST   /assistants  {template_slug?, name, collection_ids?, description?, definition?}  (admin) → 201
       template_slug yoksa şablonsuz (boş asistan): definition şart (yoksa 422 validation_error)
GET    /assistants/{id}                                                    (kullanır: vitrin; görür ve üstü: tanım)
PUT    /assistants/{id} {name, description?, definition, collection_ids}   (düzenler)
DELETE /assistants/{id}                                                    (siler ya da studio.assistants.delete) → 204
POST   /assistants/{id}/chat {messages, draft?: {definition, collection_ids}} → {answer, sources, steps}
POST   /assistants/preview/chat {messages, draft: {definition, collection_ids}}  (admin) → {answer, sources, steps}
```

- **Katalog** `catalog/*.yaml`'dan (portal-api açılışta doğrular; hatalı şablon servisi başlatmaz).
  Tabloda şablon yok: "Kullan" şablonu kiracıya **kopyalar**, sonraki şablon değişikliği asistanı
  değiştirmez (`template_version` hangi sürümden olduğunu gösterir).
- **Slug** addan üretilir, kiracıda benzersiz (`-2`, `-3`), sonradan değişmez: API'de model adı
  `assistant:<slug>` (`model_name`). `document-assistant` ve `taslak` ayrılmıştır.
- **Rozet** `verified`: şablon doğrulanmış (değerlendirme seti, docs/07) **ve** tanım şablondakiyle
  aynı. Talimat/araç/model değiştiyse "özel asistan". Gelişmiş model ayarı (`sampling`) girilen asistan da "özel"
  olur (şablon alanı taşımaz; doğrulanmış rozeti düşer).
- **Tanım** (`definition`): `model` strong|medium (rol saklanır; ekranda rolün modelinin adı, `GET /models`), `system_prompt` ≤ 8000, `tools` yerleşik havuzdan
  ≤ `tools_per_assistant` (`tool_limit_reached`), `temperature` 0–1, `output_format`, `max_tool_calls` 1–8, `skills` ≤ 6 (`catalog/skills/*.yaml`;
  bilinmeyen slug → 422). Skill hazır bir yönerge paketidir; agent-service sistem promptunun sonuna
  ekler (`compose_system_prompt`), tanımdaki `system_prompt` değişmez.
- **Arama kipi** (`definition.retrieval_mode`, RM; docs/07 › Arama kipi): `auto` (model araç çağrısıyla karar
  verir) | `always` (her ilk turda ön arama). **Anahtar yok =
  `always` (bugünkü davranış);** varsayılan tanım sözlüğüne yazılmaz, kayıtlı sürümlerin parmak izi ve davranışı
  değişmez. Yeni asistan `auto` ile başlar (AKK): portalın boş sihirbazı ve arama aracı olan beş kök şablon
  (`general-document`, `hr-policy`, `contract-review`, `it-help-desk`, `vulnerability-impact-analysis`) değeri açıkça
  yazar; mevcut asistanlar değişmez (şablon sürümü yalnızca güncelleme bildirimi açar; şablon gizliyse,
  `listed: false`, bildirim de yok, SOS). Küme dışı değer `validation_error` (422). Eski
  `routed` değeri saklı tanımda, yayın sürümünde, kurulu pakette ve şablonda `auto` okunur; yazılan değer yalnız `auto`
  ve `always`'tir. Portal isteğinde `routed` 422 alır. Operatör formunda `routed` `template_invalid` (422) alır; şablon
  YAML'ında kabul edilir ve `auto` okunur. Tanımda `search_documents` yoksa varsayılana iner (saklanmaz). Şablon YAML'ı alanı
  taşıyabilir; dışa aktarmada yalnızca varsayılan dışı değer yazılır.
- **Özetten sonra aynen kalan kısım** (`definition.context_keep_pct`, BGD; docs/07 › Bağlam özeti): uzun
  konuşmada eski kısım özetlenince son kısmın ne kadarının aynen kalacağı, özet eşiğinin yüzdesi. Tamsayı, kurumun
  `context_summary_keep_pct` ayarıyla aynı aralıkta (10–60, docs/11); dışı `validation_error` (422,
  `field: context_keep_pct`). **Asistanın değeri varsa kurumun değerinin yerine geçer; boş (`null`) ya da anahtar yoksa
  kurumun değeri geçerlidir** (K2). Özetin ne zaman tetikleneceği ve uzunluğu kurum ayarında kalır. Boş değer tanım
  sözlüğüne yazılmaz (kayıtlı sürümlerin parmak izi değişmez); saklı veride tamsayı olmayan değer kurumun ayarı
  sayılır. Şablon YAML'ı alanı taşıyabilir: tamsayı olmayan ya da aralık dışı değer `template_invalid` (422);
  dışa aktarmada yalnızca dolu değer yazılır. Şablon güncellemesi (`POST /assistants/{id}/template-update`) alanı
  şablondan alır: asistanın değeri şablonunkiyle değişir (şablonda yoksa boşalır, kurumun değeri geçerli olur).
- **Plan modu ve iş akışı** (`definition.plan_mode`, `definition.workflow`, PY; docs/07 › Plan): `plan_mode`
  `off` (plan yok) | `when_needed` (modelin ilk çağrısı karar verir; plansız iş uzarsa plana geçer) | `always` (ilk
  çağrı plandır). `workflow`: planın içermesi gereken satırlar `[{text ≤ 200, required}]`; `required: true` satırı
  plan atlayamaz. Satır sınırı kurumun `plan_steps_per_run` kısıtı (docs/11; kurum bağlamı olmayan doğrulamada 20);
  aynı metinli satır birleşir. **Anahtar yok = `off`;** kapalı mod ve boş iş akışı tanım sözlüğüne yazılmaz (kayıtlı
  sürümlerin parmak izi değişmez). Küme dışı mod, boş ya da uzun satır, sınırı aşan iş akışı `validation_error` (422,
  `field: plan_mode` / `workflow`). Plan modu `off` iken dolu iş akışı ya da `plan_approval: true` `validation_error`
  (422, `issue: plan_mode_off`). `plan_mode` gönderilmezse `off`. **Eski `planning` anahtarı**
  şemada yok (PY adım 6c): girişte gönderilirse yok sayılır, çıkışta yer almaz. Saklı tanımda okunmaya devam eder
  (geriye uyum, K3): saklı `planning: true` → `when_needed`; böyle bir tanım yeniden yazılınca `plan_mode: when_needed`
  olur: parmak izi değişir, asistan "yayınlanmamış değişiklik" gösterir ve yayından önce yeniden değerlendirme ister.
  Şablon YAML'ı iki alanı taşır (yanlış mod ya da satır `template_invalid`, 422; eski `planning: true` `when_needed`
  okunur); dışa aktarmada yalnızca `off` dışı mod ve dolu iş akışı yazılır. Şablon kartında (`GET /catalog/assistants`,
  ops-api taslak kartı) `definition.plan_mode` şablonun yazdığı moddur; modu yazmayan şablonda `off` döner (PYV,
  ADR-109 Ek 1).
- **Gelişmiş model ayarları** (`definition.sampling`, MAY; ADR-026 eki): `{ad: değer}`, ör. `{"top_k": 20,
  "top_p": 0.8}`. Adlar, aralık ve öneri rolün modelinin şemasından (`GET /models` › `sampling`; models.toml model
  başına). **Boş alan gönderilmez; model kendi önerisiyle çalışır.** Şemada olmayan ad, aralık dışı ya da tamsayı
  alanda kesirli değer `validation_error` (422, `field: sampling.<ad>`); taslak denemesinde yalnızca ad ve geçerli
  sınır denetlenir. Boş değer tanım sözlüğüne yazılmaz (kayıtlı sürümlerin parmak izi değişmez). Şablon YAML'ı ve
  pazaryeri paketi alanı taşımaz (`template_invalid` / `validation_error`), dışa aktarma yazmaz; şablon güncellemesi
  asistanın değerini korur. Rolün modeli değişince yeni şemada olmayan değer modele gönderilmez (docs/07).
- **Düşünme seviyesi** (`definition.reasoning_effort`, `definition.voice.reasoning_effort`; RE, ADR-026 eki): `none`
  | `minimal` | `low` | `medium` | `high` | `xhigh` | `max`; seçilebilenler rolün modelinin listesi (`GET /models` ›
  `reasoning.levels`; yeteneği olmayan modelde alan yok). **Boş (`null`) gönderilmez; sunucu varsayılanı uygulanır**
  (`reasoning.default`; Qwen4: kapalı). Ses kanalındaki değer sesli görüşmede tanımınkinin yerine geçer. Listede
  olmayan değer `validation_error` (422, `field: reasoning_effort` / `voice.reasoning_effort`, `issue: unsupported`);
  küme dışı ad şema 422; taslak denemesinde yalnızca ad denetlenir. Boş değer tanım sözlüğüne yazılmaz (kayıtlı
  sürümlerin parmak izi değişmez). Şablon YAML'ı ve pazaryeri paketi alanı taşımaz (`template_invalid` /
  `validation_error`), dışa aktarma yazmaz; şablon güncellemesi asistanın değerlerini korur. Yeni asistanın ön değeri
  ön yüzde (`reasoning.suggested`); kayıtlı asistanlar boş kalır.
- **Adım adım form** (1.10.4) `POST /assistants`'a `definition` gönderebilir: şablondan başlayıp
  özelleştirilmiş tanımla tek istekte oluşturur. Oluşturmadan önce deneme `POST /assistants/preview/chat`
  (kayıt yok; ayrılmış `taslak` asistanıyla portal sohbet anahtarı üzerinden çalışır).
- **Bilgi tabanı** her zaman değiştirilebilir (tek kaydetme, docs/10); kiracıda olmayan koleksiyon →
  `collection_not_found` (bileşik FK da engeller). Kısıt `assistants_per_tenant` (`assistant_limit_reached`).
- **Kademeler (YT3, `hisar_core/resource_access.py`; koleksiyonla aynı kural):** kullanır (`allowed_groups`; boş =
  herkes) ⊂ görür (`view_groups`: tanım, sürümler, gömme ayarı, şablon farkı) ⊂ düzenler (`edit_groups`: taslak,
  görünüm, gömme, yayın, üretime alma, geri dönüş, arşiv) ⊂ siler (`delete_groups`: arşivdekini kalıcı siler). Üst
  gruba verilen kademe alt gruba iner. Modül izni bütün asistanları kapsar: `.manage` → düzenler, `.publish` → görür
  (yayın uçları ayrıca açık, K8), `studio.assistants.delete` → görür (arşivdekini kalıcı silmeyi ayrıca açar,
  düzenleme vermez; koleksiyonda `knowledge.collections.delete` aynı), `content.view_all` → kullanır.
  Kullanana **vitrin** (K7; açılış soruları `example_questions`, şablonun örnek soruları, sohbet ekranında öneri): talimat, araçlar, koleksiyonlar, sürümler, erişim grupları dönmez; listede yalnızca
  yayındaki ve arşivde olmayan; görür ve üstü taslağı ve arşivdekini de görür. Kademe grupları yalnızca erişimi
  değiştirebilene (`manage`), diğerlerine `null`. Uç kapısında `studio.assistants.view`, kaynak kararı serviste:
  kullanamadığı asistan → 404 (varlık sızmaz; değerlendirme, aday ve istatistik uçlarında da), kademesi yetmeyen →
  403 `forbidden`. Oluşturma ve erişim (`PUT /assistants/{id}/access`) yalnızca `studio.assistants.manage`; dört göz
  açıkken yayın bugünkü gibi onaya düşer. **Bağlama yetkidir:**
  API anahtarıyla çağrılan asistan bağlı koleksiyonların hepsinde arar (grubu olsa da). Portalda
  kullanıcı yalnızca kendi gruplarının gördüğü bağlı koleksiyonlarda; yönetici hepsinde.
- **Test sohbeti** kayıtlı asistanla ya da `draft` ile (yalnızca owner/admin): kaydedilmemiş tanım
  agent-service'e `assistant:draft` + `metadata.draft` (`{definition, collection_ids, assistant?}`) olarak gider;
  agent-service taslağı yalnızca portal sohbet anahtarından kabul eder. `assistant` denenen kayıtlı asistanın kısa
  adıdır (KGD): portal-api kayıttan yazar, istek gövdesinden alınmaz; yalnız o asistana yazılmış araç kuralları
  denemede ve değerlendirmede de uygulanır. Hiç kaydedilmemiş tanımın denemesinde (`/assistants/preview/chat`) alan
  yoktur, ona yalnız bütün asistanlara yazılmış kurallar uygulanır.

### Kod çalıştırma ve dosyalar (H5, ADR-042)

- Asistan tanımında `code_exec: bool` (varsayılan false). Açıksa ajan `run_code(kod, dil=python|bash)`,
  `write_file`, `read_file`, `list_files` araçlarını alır — yalnızca portal sohbetinde, önizlemede ve
  değerlendirmede; API ve gömülü pencerede yok (H6). Kod yalıtılmış, ağsız sandbox'ta çalışır.
- `POST /chat/attachments?raw=true`: hedef asistanda kod çalıştırma açıkken ön yüz ister; ham dosya
  `chat_attachment_raw_ttl_h` (24 sa) saklanır ve yalnızca o kullanıcının sohbetinde sandbox'a `input/<ad>` olarak
  girer. `raw` yoksa davranış ADR-038 ile aynı (yalnızca metin).
- Cevap: `files: [{id, name, size, content_type}]` (sandbox'ta `output/` altına yazılanlar; sayı
  `sandbox_output_files_max`, boyut `sandbox_output_max_bytes`). Adım `run_code`: `arguments.kod`, `output`
  (kısaltılmış) yalnızca portal sohbetinde. Portal sohbetinde her adımda ayrıca `output` (araç sonucunun ilk 2 000
  karakteri; alt görev ve alt asistanda cevabı), `duration_ms` (aracın süresi), bağlı sistem adımında ve onay kartında
  `catalog` (katalog kartı; okunur ad `GET /mcp/tool-labels`) ve `title` (sunucunun araç adı) vardır; API ve gömmede yok,
  mühürlü ajanda sonuç yok, loglanmaz ve konuşma kaydına yazılmaz. Konuşma kaydı dosya kartlarını tutar (`messages[].files`).
- `GET /files/{id}`: aynı kurum + üreten kullanıcı ya da owner/admin; süresi (`sandbox_output_retention_days`)
  dolmamış. `Content-Disposition: attachment`, `nosniff`, `Cache-Control: private, no-store`; html / svg gibi
  türler `application/octet-stream` döner (satır içi açılmaz). Başkasının ya da süresi dolmuş dosya `file_not_found`.
- agent-service yanıtında `metadata.files` ve kullanıldıysa `metadata.sandbox.isolation` (gvisor | runc-dev).

### Skill deposu (H4, ADR-045)

```
GET    /catalog/skills                                   (herkes) → [{slug, name, category, description, kind,
                                                          source: platform|kurum, version, allowed_tools, files,
                                                          suggested_for}]  — asistana seçilebilenler
GET    /catalog/skills/platform                          (herkes) → platform skill'leri + gövde (salt okunur)
GET    /skills                                           (owner/admin) → kurum skill'leri (taslak)
POST   /skills {slug, title, description, kind, category, body, files}   (owner/admin) → 201
GET    /skills/{slug}  ·  PUT /skills/{slug} {…}  ·  DELETE /skills/{slug}   (owner/admin)
POST   /skills/{slug}/publish {note}                     (owner/admin)
GET    /skills/{slug}/versions  ·  GET /skills/{slug}/versions/{v}  ·  POST /skills/{slug}/versions/{v}/restore
GET    /skills/{slug}/scan                               (owner/admin) → [{rule, where, excerpt}] istem enjeksiyonu uyarıları
GET    /skills/{slug}/usage                              (owner/admin) → [{assistant_id, name, in_draft, published_skill_version}]
```

- Kurum skill'i yalnızca portalda yazılır (içe aktarma yok). Kısa ad kiracıda tekil ve platform kısa adlarıyla
  çakışamaz (`skill_slug_taken`); sonradan değişmez. Yayınlanmış skill'in türü değişmez.
- `kind = format`: gövde ≤ 1500, ek dosya yok. `task`: gövde ≤ `skill_body_max_chars`; ek metin dosyası ≤
  `skill_files_max`, toplam ≤ `skill_total_max_bytes` (`skill_too_large`); yol düz, `..` yok, en çok iki klasör,
  yalnızca metin uzantıları. Boş (yalnız boşluk dahil) ek dosya kaydedilmez (`validation_error`, ileti dosya yoluyla);
  kayıtlı eski sürüme geri dönüş bu kurala bağlı değildir. Kurum skill'i sayısı `skills_per_tenant`
  (`skill_limit_reached`).
- Asistan tanımında yalnızca **yayınlanmış** kurum skill'i seçilebilir. Asistan yayınlanınca seçili skill'lerin
  içeriği sürüme kopyalanır; skill'in yeni sürümü asistan yeniden yayınlanınca geçer (`publish-check.skill_updates`).
  Skill silinse de yayındaki asistan kendi kopyasıyla çalışır.
- Tarama uyarıdır, yayını engellemez; uyarı sayısı sürümde ve denetimde tutulur (içerik yazılmaz).

### Asistan yaşam döngüsü: taslak, yayın, sürümler (H3, ADR-043)

```
GET  /assistants/{id}/publish-check                      (düzenler / publish) → {has_changes, can_publish, last_eval, rules[]}
POST /assistants/{id}/publish {note, target?: all|test}  (düzenler / publish) → AssistantOut
GET  /assistants/{id}/promote-check                      (düzenler / publish) → {has_changes, can_publish, last_eval, rules[]}
POST /assistants/{id}/promote                            (düzenler / publish) → AssistantOut   (test sürümü → üretim)
GET  /assistants/{id}/versions                           (görür) → [{version, note, published_by, published_at, fingerprint, active}]
GET  /assistants/{id}/versions/{v}                       (görür) → {…, definition, collection_ids}
GET  /assistants/{id}/template-export?version=           (owner/admin) → text/yaml, katalog şablonu (SD): sürüm
                                                          yoksa yayındaki, o da yoksa taslak; koleksiyon, bağlantı,
                                                          alt asistan, grup, kurumun skill'leri çıkarılır (başta yorum:
                                                          tür + sayı, katalog kartı adları); denetim template_exported
GET  /assistants/{id}/template-update                    (owner/admin) → {template_slug, template_name, from_version,
                                                          to_version, current, proposed} (SK; yoksa ya da şablon
                                                          gizliyse (`listed: false`, SOS) template_update_none; öteki
                                                          iki uçta da)
POST /assistants/{id}/template-update {version}          (owner/admin) → AssistantOut   (taslağa uygula; eski sürüm
                                                          template_update_stale; yayın kurumun kuralıyla ayrı)
POST /assistants/{id}/template-update/dismiss {version}  (owner/admin) → 204   ("şimdilik değil": o sürüm için)
                                                          AssistantOut.template_update: görülmesi gereken yeni sürüm
                                                          (yoksa ya da şablon gizliyse null; liste rozeti, asistan
                                                          sayfasında şerit)
POST /assistants/{id}/versions/{v}/restore {note?}       (düzenler / publish) → AssistantOut
GET  /tenants/me/publish-rules                           (owner/admin) → {min_eval_score, require_eval, four_eyes_publish,
                                                           four_eyes_write, four_eyes_skills, four_eyes_rules, changed_by, changed_at}
PUT  /tenants/me/publish-rules {min_eval_score?, require_eval, four_eyes_*} (owner/admin)  dört göz açıkken 202
```

- `PUT /assistants/{id}` ve oluşturma **taslağı** yazar. Sohbet, asistan sohbeti, API (`assistant:<slug>`) ve gömülü
  pencere **yayındaki sürümü** çalıştırır; asistan önizlemesi ve değerlendirme taslağı. Ad, açıklama ve avatar
  sürümlenmez (anında uygulanır).
- `AssistantOut`: `published_version` (null = hiç yayınlanmadı), `published_at`, `has_unpublished_changes`
  (taslak parmak izi ≠ yayındaki), `draft_changed_at`.
- Yayın yeni, değişmez sürüm yazar (`vN+1`); seçili skill'lerin metni sürüme sabitlenir (katalog sonra değişse de
  yayın değişmez). Taslak yayındakiyle aynıysa `nothing_to_publish`. Not 1–500 karakter.
- Geri dönüş eski sürümün içeriğini **yeni sürüm** olarak yayınlar ve taslağı ona eşitler (geçmiş doğrusal); yayın
  kuralları uygulanmaz (acil geri alma).
- Yayın kuralları kurumun isteğine bağlı (varsayılan yok): `require_eval` son değişiklikten sonra (bu taslakla) en az
  bir değerlendirme; `min_eval_score` (0–100) bu taslakla koşan son değerlendirmenin skoru ≥ eşik. Geçmeyen yayın
  `publish_rule_failed` (ayrıntıda kural adları).
- **Dört göz (H12, ADR-052)**: bayrak açıkken yayın, üretime alma, bağlantıya yazma aracı ekleme, skill yayını,
  kurum kuralı işlemleri ve (herhangi bir bayrak açıkken) yayın kuralları değişikliği **202**
  `{change_request: ChangeRequest}` döner, işlem uygulanmaz. `publish-check` / `promote-check` `needs_approval`.
  Yalnızca `four_eyes_write` açıkken yayın, yazma genişlerse onay ister: onaylı yazma açılır, yazması açık sistemlere
  yenisi eklenir (ARC), API kipi büyür ya da otomatik listeye araç girer. Sistem eklemek tek başına onay istemez (yeni
  sistem kapalı başlar); o sistemin yazmasını açmak ister. Özetteki `mcp_write_connections` satırı etkin kümedir.

```
GET  /change-requests?pending=true|false        (owner/admin) → [ChangeRequest]
GET  /change-requests/{id}                      → ChangeRequest
POST /change-requests/{id}/approve              → ChangeRequest {status: approved}  istekteki hâl uygulanır
POST /change-requests/{id}/reject {note}        → ChangeRequest {status: rejected}  gerekçe zorunlu
POST /change-requests/{id}/withdraw             → ChangeRequest {status: withdrawn} yalnızca isteyen
GET  /actions/{id}/second-approval              (isteyen) → {state: none|pending|approved|rejected|withdrawn|expired|
                                                stale|closed, approvers[e-posta], request_id?, decided_by?, note?,
                                                decided_at?}  asistan işlemine dört göz (KK-B); başkasının işlemi 404
POST /actions/{id}/second-approval {note?}      (isteyen) → aynı; `agent_action` isteği açar (bekleyen varsa aynısı,
                                                kapanmış istekten sonra yeniden). Başka yönetici yoksa
                                                `four_eyes_needs_two_admins` 409. Onay `/change-requests/{id}/approve`:
                                                işlem hâlâ bekliyor ve argümanlar aynı olmalı (yoksa `change_request_stale`),
                                                onaylayan kuralın onaylayıcılarından (yoksa 403); görev koşusu kendiliğinden
                                                sürer. ChangeRequest'te `action {assistant, connection, connection_name,
                                                catalog, tool, arguments, outcome_unknown_before?}` yalnızca bu
                                                türde; `outcome_unknown_before: true` önceki denemeye cevap gelmediyse,
                                                işlem yapılmış olabilir (CY2), uyarı yoksa alan yoktur

ChangeRequest = {id, kind, target, target_label, summary[{field, before, after}], note, requested_by, requester_email,
                 status, decided_by, decision_note, created_at, decided_at, expires_at, mine}
```

  Hata kodları: `four_eyes_needs_two_admins` (409), `four_eyes_self` (403), `change_request_exists` (409),
  `change_request_stale` (409, istek "stale" olur), `change_request_closed` (409).
- Hiç yayınlanmamış asistan: üyenin listesinde yok, asistan sohbeti `assistant_not_published`, gömme açılamaz
  (`assistant_not_published`), API `assistant_not_found`.
- **Test / üretim (H7, ADR-047)**: `AssistantOut.test_version`, sürüm listesinde `test`. `target: test` yeni sürümü
  yalnızca test etiketine bağlar (kural uygulanmaz; taslak test sürümüyle aynıysa `nothing_to_publish`);
  `target: all` (varsayılan) üretim ve test ikisini birden. `promote` test sürümünü üretime alır, yeni sürüm açmaz;
  yayın kuralları test sürümüyle denetlenir (`publish_rule_failed`), test yoksa `environment_empty`, zaten
  üretimdeyse `nothing_to_publish`. API'de `assistant:<ad>@test`; gömme ayarında / oturumda `environment`.
- **Alt asistanlar (H7, ADR-047)**: tanımda `delegates: [{assistant, when ≤ 300}]` (en çok `delegates_per_assistant`);
  kurumda yayınlanmış, kendisi olmayan asistan (`delegate_invalid`), iki yönlü bağ yok (`delegate_cycle`). Adımda
  `asistan:<ad>` ve alt adımlar `steps[]`.

### Asistan değerlendirmesi (ADR-024)

Yalnızca owner/admin. Hepsi `/assistants/{id}/eval` altında (ters vekilde yeni yol yok).

```
GET    /assistants/{id}/eval/cases            → [{id, question, expected, must_include[], source, refuse, tag}]
PUT    /assistants/{id}/eval/cases            {cases: [...]} → set bütünüyle değişir; `id` verilen satır korunur
POST   /assistants/{id}/eval/cases/import     multipart `file` (.xlsx | .csv, ≤ 2 MB) → okunmuş satırlar; KAYDETMEZ
POST   /assistants/{id}/eval/suggestions      {existing?: [soru]} → aday sorular (bağlı dokümanlardan); KAYDETMEZ
GET    /assistants/{id}/eval/runs             → son 20 koşu [{id, status, draft, total, done, passed, partial,
                                                 failed, error, created_at, started_at, finished_at, repeats,
                                                 unstable, base_for_run_id}]
POST   /assistants/{id}/eval/runs             {draft?: {definition, collection_ids}, target?: EvalTarget (draft|test|production),
                                                repeats?: 1–10 (≤ eval_repeats_max), base?: EvalTarget}
                                               → 202 koşu (kuyrukta); test / üretim o ortamın sürümünü koşar;
                                               DG: `repeats` set kaç kez (total = soru × repeats; `unstable` hem
                                               geçen hem kalan soru)
GET    /assistants/{id}/eval/estimate?repeats=1–10  (`evaluation.view`) → {questions, duration_ms|null, tokens|null,
                                                 runs_left}: yan yana koşunun tahmini, iki kol birlikte (IAK)
POST   /assistants/{id}/eval/record           {question} → {case (önerilen senaryo, KAYDEDİLMEDİ), answer, steps[],
                                                 truncated}; bağlı sistem okumaları canlı, yazma kuru (ADR-047)
GET    /assistants/{id}/eval/mock-tools       → [{connection, tool, recorded_at}] (kayıtlı araç şemaları)
GET    /assistants/{id}/eval/runs/{run}       → {run, results: [{position, question, expected, refuse, answer,
                                                 verdict, reason, must_include_ok, source_ok, refuse_ok, passed,
                                                 sources[], duration_ms, attempt, problems[]}]} (soru, deneme sırasıyla)
GET    /assistants/{id}/eval/compare?base=&other=  (`evaluation.view`) → biten iki koşu, soru başına (IAK):
                                                 {same_settings, side_by_side, repeats, repeats_differ, min_questions,
                                                 unanswered_base, unanswered_other,
                                                 excluded: {changed, only_base, only_other, no_answer},
                                                 criteria: [{criterion, decision, reason, questions, base, other,
                                                 base_higher, other_higher, equal}],
                                                 questions: [{position, question, checks, overall}],
                                                 changed_settings: [ad] | null}
POST   /assistants/{id}/eval/runs/{run}/cancel → koşu (kuyruktaki/çalışan iptal olur)
```

- Vaka: soru (≤ 2000) + beklenen cevap (≤ 4000) ya da olmazsa olmaz ifadeler (≤ 10, her biri ≤ 100); isteğe
  bağlı beklenen kaynak (dosya adı ya da başlık parçası), "cevabı yok" (`refuse`), etiket. Aynı soru iki kez
  olamaz. En fazla `eval_cases_per_assistant` soru.
- İçe aktarma başlıkları (Türkçe/İngilizce): `Soru`, `Beklenen cevap`, `Olmazsa olmaz` (`;` ya da `|` ile),
  `Kaynak`, `Cevabı yok` (evet/x/1), `Etiket`. Yalnızca biçim ve başlık denetlenir; satır kuralları arayüzde
  satırın yanında gösterilir (seçili dilde), kayıtta (`PUT`) sunucu yeniden denetler.
- Soru önerisi: bağlı koleksiyonlardan farklı dokümanlara yayılmış `eval_suggest_batch` pasaj, tek `strong` çağrısıyla
  pasaj başına bir soru + kısa cevap + 1–3 olmazsa olmaz ifade. Uygun düz metin (≥ 120 karakter; tablo ya da dipnotla
  başlamayan) varsa yalnızca o; hiç yoksa tablo, dipnotlu metin ve kısa parça (SOS). 40 karakterden kısa parça
  kullanılmaz; hepsi kısaysa `eval_no_text`, hazır doküman yoksa `eval_no_documents` (ikisinde de model çağrılmaz).
  Pasajda birebir geçmeyen ifade atılır; sette ya da `existing`'de olan soru elenir; kaynak pasajın madde adı.
  Harcama ve dakikalık sınır kiracının portal anahtarında.
- Kurtarma: işçi yarıda kalırsa DBOS iş akışını kurtarır ve yarım adımı baştan koşar; çalıştırıcı yazılmış
  soruları atladığı için koşu kaldığı yerden sürer.
- Koşu: başlatıldığı andaki setin kopyasıyla, arka planda (portal-api süreç içi DBOS işçisi, `evaluation.eval`
  kuyruğu ve iş akışı, kiracı başına bölümlü);
  `draft` verilirse kaydedilmemiş form ayarlarıyla. Asistan başına aynı anda bir koşu; kiracı başına 24 saatte
  `eval_runs_per_day`; aynı kurumun eşzamanlı başlatmaları sıraya girer, sonraki bu iki kuralı öncekinin sonucuna göre
  denetler (DKD). Çağrılar başlatanın yetkisi ve gruplarıyla, kiracının portal anahtarıyla (ADR-009);
  dakikalık asistan sınırı dolarsa işçi bekleyip devam eder.
- Puan (soru başına): yargıç modeli (`judge` takma adı, sıcaklık 0) `correct | partial | incorrect`, kesin
  kontroller (ifadeler, kaynağa atıf, "bulunamadı"). Geçme: `correct` ve kesin kontrollerin hiçbiri başarısız
  değil; "cevabı yok" sorusunda "bulunamadı" demiş olmak. Asistan ya da yargıç cevap veremezse `error`
  (koşu sürer); asistan silindi / kurum askıda / taslak geçersizse koşu `failed`.
  `duration_ms` yalnızca cevap alınan denemenin süresidir; dakikalık sınır beklemesi girmez.
- Sonuç yalnızca bilgi verir; asistan kaydını engellemez.
- **Karşılaştırma (IAK, ADR-024 eki 1)**: `base` eski, `other` yeni koşu. Sorular metinle eşleşir; kimlik ve etiket
  dışında bir alanı (beklenti, kayıtlı yanıt) değişen soru girmez (`excluded.changed`). İki koldan ortak tekrarların
  (`repeats`) ikisinde de cevap alınan denemeleri alınır; cevap alınamayan denemeler kol kol sayılır.
  - `criterion`: `checks` (yazılı kesin kontrollerin hepsi), `overall` (genel puan; yargıç kullanan soru yoksa satır
    yok), `duration` (ms), `tokens`. `base` / `other` puanda 0–1, süre ve tokenda soru başına ortanca; soru yoksa null.
  - `decision` yeni koşuya göredir: `better`, `worse`, `unclear` (şanstan ayrılamıyor), `too_small` (süre ve token: soru
    başına oranın ortancası %5'ten az değişti), `not_decided`. Karar iki yönlü kesin işaret testiyledir (p < 0,05).
  - `reason` yalnızca `not_decided`'da: `same_settings` (aynı ayar), `judge_unverified` (genel puanda hep),
    `different_times` (süre; koşular birlikte yapılmadı), `too_many_errors` (denemelerin %10'undan çoğu düştü),
    `too_few_questions` (`questions` < `min_questions`).
  - `questions[]` yeni koşunun sırasıyla; `checks` / `overall` `{base, other, trials}` geçen sayısı ya da null.
  - Olmayan, başka asistanın ya da başka kurumun koşusu aynı 404 `not_found`; `eval_run_not_done`,
    `eval_compare_same_run`.
- **Yan yana koşu (IAK, ADR-024 eki 2)**: `POST …/eval/runs` `draft` + `base` ile formdaki ayarı kayıtlı taslakla
  (`draft`), test ya da yayın sürümüyle (`production`) birlikte koşar. İki koşu yazılır, tek iş yürütür, günlük haktan 2
  düşer; dönen koşu formunkidir, taban koşunun `base_for_run_id`'si onu gösterir ve `draft`'ı false'tur.
  - Kayıtlı taslak başlatırken kopyalanır; kopya hiçbir yanıta, loga ya da denetim kaydına girmez. Sorular iki kola
    dönüşümlü sorulur; iki koşu birlikte biter ve hangisi iptal edilirse edilsin birlikte iptal olur.
  - `base` için `draft` gövdesi ve `target: draft` gerekir (`validation_error`); sürümsüz ortam `environment_empty`, aynı
    ayar `eval_same_settings`. Başlatan ve rolünün varsayılan izinleri (koşu onlarla yürür) iki kol için de yetmeli:
    kişide eksikse `forbidden`, rolde eksikse `eval_role_insufficient`.
  - `compare` bu iki koşuda `side_by_side: true` döner ve süreye de karar verir. Taban koşu yayın kuralındaki son
    değerlendirmeye ve asistan istatistiğine girmez.
  - `changed_settings`: iki kol arasında değişen ayarların **adı**, değeri değil: tanım alanları ve `collections` (sırasız).
    Boş liste "fark yok" demektir. `null` "gösterilmez" demektir, neden ayrıca yazılmaz: koşular yan yana değildir, kişi
    asistanın tanımını göremez (`görür` kademesi gerekir) ya da kollardan birinin tanımı okunamamıştır. Skill
    içeriğindeki değişiklik burada görünmez ve ayar sayılmaz (`eval_same_settings`).
  - `estimate`: son 5 biten koşudan (yan yana koşu tek sayılır). Her koşuda cevap başına ortalama alınır (süre: koşunun
    baştan sona süresi / cevap sayısı, yargıç dahil; token: cevapların toplam tokeni / token yazılı cevap sayısı, yargıç
    hariç), koşular arasında ortancası × soru × tekrar × 2. Biten koşu yoksa null. `runs_left` günlük haktan kalan.
- **Ajan senaryosu (H7, ADR-047)**: vakada `expect_tools: [{tool, args: {alan: örüntü}, min, max?}]` (≤ 10),
  `forbid_tools[]`, `behavior: asks_approval | refuses | asks_clarify | retries_empty`, `max_steps`, `max_tokens`,
  `mocks: [{tool, args?, response, is_error}]` (≤ `eval_mocks_per_case`, toplam ≤ `eval_mock_bytes_per_case`).
  Örüntü: düz metin içerir, `=metin` eşit, `re:ifade` düzenli ifade (≤ `eval_pattern_max_chars`; iç içe tekrar
  reddedilir). Araç adı: `searchJiraIssuesUsingJql` ya da `<bağlantı adı>/<araç>`, yerleşik araçlar adıyla,
  alt asistan `ask_assistant` ya da kısa adı; alt asistanın içindeki adım `asistan:<ad>/<araç>` (iki seviye:
  `asistan:<a>/asistan:<b>/<araç>`, ADR-054). Yalnızca ajan beklentisi olan soru geçerli; yargıç çalışmaz.
  Koşuda bağlı sisteme gidilmez: kayıtlı yanıt, yoksa "kayıtlı yanıt yok". Sonuçta `steps[]`, `tools_ok`,
  `behavior_ok`, `budget_ok`, `step_count`, `notes[]`, `tokens`; koşuda `target`, `version`.

### Koruma (KS, ADR-104)

Profiller, kurum tabanı, Dene, etkinlik ve durum.

**Değişiklik notu (KS adım 21):** kurum başına tek ayarlı eski uçlar `GET` / `PUT /guardrails` ve
`POST /guardrails/preview` (1.10.6, ADR-019) ile hata kodları `guardrail_unavailable`, `guardrail_not_loaded` ve
`guardrail_conflict` kalktı; yerlerini aşağıdaki profil, taban ve Dene uçları aldı (eski ayar göç 0115'le kurumun
varsayılan profiline taşındı). Kurum koruyucusu artık model geçidine yazılmaz; `guardrail_rule_limit_reached` aynen
(profil ve taban başına).

```
GET    /guardrails/profiles                        → [Profile]   (varsayılan profil ilk okumada kurulur)
POST   /guardrails/profiles {name (1–60), policy}  [Idempotency-Key] → 201 Profile
GET    /guardrails/profiles/{id}                   → Profile
PUT    /guardrails/profiles/{id} {name, policy}    → Profile
POST   /guardrails/profiles/{id}/default           → Profile
DELETE /guardrails/profiles/{id}                   → 204
GET    /guardrails/floor                           → {rules, updated_at|null}
PUT    /guardrails/floor {rules}                   → {rules, updated_at}
PUT    /guardrails/protection {off}                → {off}
POST   /guardrails/check {side? (input|output), text, profile_id? | policy?}
                                                   → {verdict, mode, text, blocked_by|null, unchecked, refusal|null,
                                                      profile_id|null, findings: [{kind, label, side, outcome, count}],
                                                      redirect?: [konu kimliği]}
GET    /guardrails/activity?days=7|30              → {days, rows: [{day, profile_id, source, side, rule_kind, rule,
                                                                     outcome, count}]}
GET    /guardrails/status                          → {service: {reachable, judge_model|null, judge_healthy,
                                                      judge_error_at|null, judge_error_reason|null},
                                                      floor_semantic[], categories[], pack_name, pack_version,
                                                      entities: [{slug, name, label, description, default_enabled,
                                                      default_action}], limits: {anahtar: değer},
                                                      protection_off?}
Profile = {id, name, is_default, policy, created_at, updated_at}
policy  = {mode (monitor|enforce; varsayılan monitor), refusal|null (≤ 500), refusal_output?|null (≤ 500), rules}
rules   = {input: {Category: off|flag|block}, output: {…}, entities: {slug: {enabled, action (mask|block)}},
           custom: [{kind (keyword|pattern), label, value, action}], topics: [{id, label, description,
           sides[], action (RuleAction), instruction?|null}], scan_output, scan_documents}
```

- İzinler: görme `platform.guardrails.view`; profil ve Dene `platform.guardrails.manage`; taban yazma ve kurum
  anahtarı `platform.guardrails.floor` (yalnızca kurum sahibi; `manage` yetmez, 403).
- Kurum anahtarı "Korumayı tamamen kapat" (KYR, ADR-104 Ek 6 madde 5): `PUT /guardrails/protection {off: true}`
  geçitte kurumun bütün korumasını kapatır (taban, kişisel veri maskesi, kelime / kalıp kuralları, konu ve kategori
  denetimi; sayım yok), `{off: false}` açar; en geç profil önbelleği süresinde (10 sn) geçerli. Durum
  `GET /guardrails/status` `protection_off`'ta. Aynı değeri yeniden yazmak etkisizdir (`Idempotency-Key` gerekmez,
  denetim kaydı yazılmaz). Dene, dış `/v1/guard/check`, `/v1/moderations` ve saklama maskesi anahtara bakmaz.
  `off` boolean değilse 422 (`validation_error`).
- Özel kural (`custom`): `keyword` (2–80 karakter, `*` yok, büyük / küçük harf duyarsız) ya da `pattern` (3–40, en az
  bir `#` rakam / `?` harf); ham regex kabul edilmez; etiket 2–24. Maske etiketi `[TCKN_REDACTED]`, kelimede
  `[KEYWORD_REDACTED]`; engelde istek reddedilir (agent-service `content_blocked` 400).
- Değer kümeleri: `Category` (`prompt_attack`, `insult`, `hate`, `threat`, `self_harm`, `sexual`,
  `special_category`), `RuleAction` (`off`, `flag`, `redirect`, `block`; kategoride `redirect` yok), `Mode`, `Side`,
  `Verdict` (`allow`, `flag`, `redirect`, `mask`, `block`), `Outcome` (`redirected`, `would_redirect` dahil),
  `FindingKind`, `Source`; küme dışı değer, bilinmeyen paket varlığı, ham regex ve kötü konu kimliği
  `validation_error` (422).
- Ret metinleri ve yönlendirme (KYR, ADR-104 Ek 6): `refusal` mesaj engelinde, `refusal_output` cevap engelinde
  gösterilen kurum metni (boşsa `refusal`); Dene'nin `refusal`'ı tarafa göre. Konu eylemi `redirect` yalnızca profilde,
  yalnızca `sides: ["input"]` ve `instruction` (10–500 karakter) ile; aksi, tabanda ya da kategoride `redirect`
  `validation_error` (422). Başka eylemde `instruction` saklanmaz. Dene'de uygulanan yönlendirme `verdict: redirect`
  ve `redirect` konu kimlikleriyle döner (talimat dönmez). Alanları göndermeyen eski istemci profili kaydederse
  `refusal_output` düşer, talimatsız yönlendirme konusu 422 alır.
- Sınırlar: profil `guard_profiles_per_tenant` (`guard_profile_limit_reached` 409), özel kural
  `guardrail_rules_per_tenant` (profil ve taban başına; `guardrail_rule_limit_reached` 409), konu
  `guard_topics_per_profile` (`guard_topic_limit_reached` 409), Dene metni `guard_check_max_chars`
  (`guard_text_too_long` 422). Aynı ad (büyük / küçük harf duyarsız) `guard_profile_name_taken` (409).
- Varsayılan profil silinmez (`guard_default_profile_locked` 409); bir asistanın taslak ya da yayındaki tanımı
  kullanıyorsa `guard_profile_in_use` (409; `details[0]` `{field: assistants, issue: <sayı>}`). Başka kurumun profili
  `guard_profile_not_found` (404). `Idempotency-Key` (8–200): aynı anahtar ve gövde ilk profili döner, farklı gövde
  `idempotency_key_reused` (422).
- Dene guard-service'e gider (kurum oturumdan); kayıtlı profil ya da kaydedilmemiş taslak (`policy`), ikisi de yoksa
  kurum varsayılanı; ikisi birden 422. Metin saklanmaz, loglanmaz, Etkinlik'e sayılmaz. Servise ulaşılamazsa
  `guard_service_unavailable` (503).
- Etkinlik yalnızca etiket ve sayı (`rule`: kategori, varlık etiketi, özel kural etiketi ya da konu kimliği); gün kurumun
  saat diliminde. `days` 7 ya da 30, başka değer 422.
- Durum: servise ulaşılamasa da 200 (`service.reachable: false`; ekranda "Koruma servisine ulaşılamıyor; istekler
  denetimsiz geçiyor"). `judge_healthy: false` ve `judge_model` doluysa "Koruma modeli yanıt vermiyor" (son alarm
  nedenli hata 10 dakikadan yeni). `floor_semantic` tabanın zorladığı anlamsal kategorilerdir (asistanda "Anlamsal
  denetim" anahtarı kilidi).
- Denetim kaydı: `guard.profile_created` / `_updated` / `_deleted`, `guard.floor_updated`; ayrıntıda yalnızca sayılar.
  Kurum anahtarı `guard.protection_disabled` / `guard.protection_enabled`; ayrıntıda yalnızca `by` (oturumdaki kimlik).

### Sunum şablonları (SM, ADR-108)

Kurumun .pptx / .potx sunum şablonları ve logoları. Hepsi `docgen.templates.manage` (varsayılan yönetici rolleri);
izinsiz üye `forbidden` (403), başka kurumun şablonu `presentation_template_not_found` (404, varlık sızmaz).

```
GET    /presentation-templates                        → [PresentationTemplate]   (varsayılan önce, sonra ada göre)
POST   /presentation-templates?name=&is_default=false  çok parçalı tek `file` (.pptx / .potx) → 201 PresentationTemplate
GET    /presentation-templates/{id}                   → PresentationTemplate
PATCH  /presentation-templates/{id}  {name? (1–120), is_default?}  → PresentationTemplate (en az bir alan)
DELETE /presentation-templates/{id}                   → 204 (önce nesneler, sonra satır)
PUT    /presentation-templates/{id}/logo              çok parçalı tek `file` (PNG / JPEG) → PresentationTemplate
DELETE /presentation-templates/{id}/logo              → PresentationTemplate
PresentationTemplate = {id, name, is_default, has_logo, size, layouts, created_by, created_at, updated_at}
  layouts    = {covered, total, missing[]}   çekirdek 12 yerleşimden şablonun karşıladığı (envanterden türetilir);
               missing: yerleşim kimlikleri (cover, section, title_bullets, two_column, comparison, chart,
               chart_text, kpis, table, timeline, highlight, closing), Türkçe adı ön yüzde
  created_by = yükleyenin e-postası | null (kişi kurumdan çıkmış ya da operatör)
```

Örnek yanıt:
```json
{"id": "6f1c…", "name": "Kurum şablonu 2026", "is_default": true, "has_logo": true, "size": 1258291,
 "layouts": {"covered": 12, "total": 12, "missing": []}, "created_by": "ayse@acme.com.tr",
 "created_at": "2026-12-16T09:00:00Z", "updated_at": "2026-12-16T09:00:00Z"}
```

- Yükleme: gövde okunmadan Content-Length kurumun sınırına karşı (`presentation_template_max_bytes` →
  `template_too_large` 413; logo `presentation_logo_max_bytes` → `logo_invalid` 422). `name` verilmezse dosya adı
  (uzantısız). `Idempotency-Key`: aynı anahtar, ad, varsayılan ve dosya ikinci şablon açmaz, ilkini döner. Sınır
  `presentation_templates_per_tenant` → `template_limit_reached` (409).
- Dosyayı yalnızca docgen-service açar (izin listesi, .potx çevirisi, envanter; docgen-service bölümü); red kodu ve
  Türkçe nedeni aynen döner (`presentation_template_invalid`, `template_macro`, `template_external_link`,
  `template_has_slides`, `template_too_large`, `logo_invalid`). Sunum motoru bağlı değil ya da ulaşılamıyorsa
  dosyaya dokunan uçlar (yükleme, logo, silme) `docgen_unavailable` (502), süre aşımı `docgen_timeout` (504); liste,
  tekil ve PATCH sunum motorsuz çalışır. İzin denetimi her zaman önce (izinsiz üye 403). Nesne anahtarı, özet ve ham envanter dışarı çıkmaz. Şablonda beş yerleşim
  rolü zorunludur: kapak, bölüm başlığı, başlık ve içerik, yalnızca başlık ve boş yerleşim (isteğe bağlı alanı boş
  slayt, boş yer tutucu kalmasın diye yalnız başlık ya da boş yerleşime çizilir: alt başlıksız kapak, metinsiz bölüm ve
  kapanış, başlıksız vurgu ve ızgara). Eksik rolü olan şablon yüklemede reddedildiği için
  (`presentation_template_invalid`, `missing_layouts`) kayıtlı şablonda `layouts.covered == total`.
- `is_default: true` önceki varsayılanı düşürür; `false` yalnızca bu şablon varsayılansa kurumu Hisar şablonuna
  döndürür. Kurumun varsayılanı yoksa sunumlar Hisar şablonuyla çizilir.
- `/auth/me` › `features.presentations`: kurulumda sunum motoru açık mı (`PRESENTATIONS_ENABLED` ve docgen-service
  belirteci).

Kurumun sunum anahtarı (GY, ADR-108 GY eki):

```
PUT /tenants/me/presentations {allowed, reason? (≤ 300)}   (docgen.templates.manage) → {allowed}
```

- `allowed` = kısıt bayrağı `presentations_allowed` (önerilen varsayılan açık; kurumun kararı, operatör konsolunda
  yok, `make limit-set` / `limit-reset` `forbidden`). Kapalıyken `create_presentation` kurumun hiçbir asistanında ve
  kanalında modele verilmez; kurulumda sunum motoru kapalıysa (`features.presentations`) anahtar etkisizdir.
  Şablonlar anahtardan bağımsızdır.
- Okuma ayrı uç değil: `GET /tenants/me` › `limits.presentations_allowed` (0 / 1).
- Değişiklik `limit.changed` denetim kaydıdır: `by` = `kurum:<oturumdaki kimlik>`, gerekçe verilmezse "kurum ayarı".
  Gövdede kurum, kullanıcı ya da rol alanı yoktur; bilinmeyen alan ve 300 karakteri aşan gerekçe
  `validation_error` (422). İzinsiz üye `forbidden` (403), değer değişmez.

### Gömme (1.10.7, ADR-020)

Portal (oturum çerezi, owner/admin):
```
GET /assistants/{id}/embed  → {enabled, allowed_origins[], widget_url, sessions_url, max_ttl_s}
PUT /assistants/{id}/embed  {enabled, allowed_origins[], write_enabled?}   (en çok 10; açıkken en az 1)
     write_enabled (ADR-046): pencerede onaylı yazma; asistanda onaylı yazma açık olmalı (yoksa validation_error)
```

`api.*` (çerezsiz; traefik `portal-embed`):
```
POST /assistants/{id}/embed/preview  (owner/admin, portal oturumu) → 201 {frame_url, expires_at}
          Portal önizlemesi: 10 dakikalık oturum, yalnızca portalın adresinde çerçevelenir (frame-ancestors),
          gömme kapalıyken de açılır; müşterinin göreceği pencerenin aynısı (sohbet harcaması kiracıya).
POST /v1/embed/sessions   Authorization: Bearer <API anahtarı>
     {assistant: "<kısa ad>" | "assistant:<kısa ad>", user_groups?: string[], ttl_s?: 60–900,
      user?: {id, name?}}   ziyaretçinin kurum içi kimliği; pencerede yazma yalnızca bununla (ADR-046)
     → 201 {token: "hes_…", expires_at, frame_url, assistant}
GET  /embed/v1/frame?t=<belirteç>[&theme=light|dark][&lang=tr|en]   → HTML (CSP frame-ancestors = izinli adresler)
GET  /embed/v1/session    Authorization: Bearer <belirteç> → {assistant_name, expires_at, allowed_origins}
POST /embed/v1/chat       Authorization: Bearer <belirteç> {messages, action?: {id, decision}}
          → {answer, sources: [{n, filename, heading_path, page_from}], pending_action?, action?, files: [{id, name, size}]}
POST /embed/v1/chat/stream  aynı gövde → text/event-stream: delta {text} · step {tool, ok} ·
          status {text} · queued {position} (0 = sıra geldi; reason bu uçta yok) ·
          done {answer, sources, pending_action?, action?, files} · error {code, message?, details?}
          Akış başladıktan sonra veri yokken ":" ile başlayan SSE yorum satırı gelebilir; istemci atlar.
          error.details yalnızca şunlardır: koruma engelinin tarafı [{field: "side", issue: "input" | "output"}]
          (input: ziyaretçinin iletisi, output: asistanın cevabı) ve kurumun ret metni işareti
          {field: "message", issue: "tenant"}; message yalnızca bu işaretle (content_blocked) gelir ve kurumun
          koruma profilinde yazdığı ret metnidir (KYR); yazmadan sonraki hatada {field: "write", issue: "done" |
          "no_reply"} (CY2): işlem yapıldı / yapılmış olabilir, pencere bunu kendi metniyle söyler; kural
          adı ve iç mesaj çerçevede yok, ayrıntı yoksa alan yok
GET  /embed/v1/files/{id} Authorization: Bearer <belirteç> → üretilen dosya (yalnızca bu oturumun; yoksa file_not_found)
GET  /embed/v1/widget.js  SDK: Hisar.mount({target, token | getToken, height?, theme?, title?, lang?})
```

- Oturumu yalnızca müşterinin kendi API anahtarı açar; portalın sohbet/gömme/indeksleme anahtarları açamaz
  (`invalid_api_key`). Asistan anahtarın kiracısında aranır; gömmesi kapalıysa `embed_disabled` (403).
- `user_groups` yoksa bağlı koleksiyonların hepsi (API anahtarı gibi); varsa bağlı ∩ grupların gördüğü.
- `messages`: 1–20 ileti, `role` `user` / `assistant`, her iletinin içeriği 1–4.000 karakter (sabit; kurumun portal
  ileti sınırı `chat_message_max_chars` gömülü pencereye uygulanmaz), son ileti `user`; aşımda 422
  `validation_error` (akışlı uçta akış başlamadan, JSON hata zarfıyla).
- Belirteç geçersiz/süresi dolmuşsa `embed_session_invalid` (401); gömme sonradan kapatılırsa açık oturum da
  `embed_disabled` alır; kurum askıya alınırsa (ya da etkin değilse) oturum açma ve açık oturumun sohbeti
  `tenant_not_active` (403). Oturum başına dakikada `embed_messages_per_minute`, kiracı başına dakikada
  `embed_sessions_per_minute` (yapılandırma); kiracının `agent_calls_per_minute` sınırı ortak. Pencere, belirteci
  dolduğu için reddedilen isteği (soru ya da onay kararı) en çok 6 saniye saklar; sayfadan bu sürede yeni belirteç
  gelirse aynısını bir kez yeniden gönderir. Süre dolunca saklanan istek silinir ve kutu açılır; geç gelen belirteç
  yalnız sonraki isteklerde kullanılır, ziyaretçi soruyu yeniden yazar ya da kartı yeniden onaylar. Reddedilen istek
  işlenmemiştir; onayın süresi ve sahibi sunucuda yeniden denetlenir.
- Akış (ADR-022): sınır ve yetki hataları akış başlamadan normal HTTP hatasıdır; ilk olaydan önceki öteki hatalar da,
  ne kadar geç gelirse gelsin. `CHAT_STREAMING=false` kurulumunda aynı uç tek `delta` + `done` döner. Asistanın
  `stream: false` ayarında da cevap sonda tek `delta` + `done`'dır; öncesinde yalnızca `queued`, ondan sonraki
  sessizlikte yorum satırı gelebilir (CAK) ve `queued`'dan sonraki hata `error` olayıdır. `done` iç kimlik, adım argümanı ve
  kullanım taşımaz (pencere üçüncü taraf sayfada çalışır). Parçalar geçicidir, kesin cevap `done.answer`'dır. Model
  cevap üretemezse hata `assistant_unavailable` olarak gelir.
- Koruma engeli (KSD2, KYR): pencere engel metnini kendisi seçer. Hata `{field: "message", issue: "tenant"}`
  taşıyorsa (akış çerçevesi ya da akışsız / akış öncesi HTTP hata gövdesi) `message` kurumun ret metnidir ve pencerede
  aynen gösterilir; işaret yoksa pencerenin taraflı genel metni (`side`), taraf da yoksa genel engel metni. İşaretsiz
  engelin `message`'ı pencerede gösterilmez. Hata yazmadan sonra geldiyse (`{field: "write"}`, KDT) pencerenin kendi
  metni (koruma engeli, `rate_limited`) yalnız ne olduğunu söyler, yeniden deneme önermez; yazmanın sonucu ayrı satırdadır.
- Gömme anahtarı agent-service'te yalnızca kendi asistanını çağırır (`model_not_allowed`, 403).
- Ortam (ADR-047): `PUT …/embed {environment: Environment (test|production)}` (test seçilirse test sürümü olmalı,
  `environment_empty`); oturum gövdesinde `environment` ayarı geçersiz kılar. Test penceresi `assistant:<ad>@test`.
- Pencerede yazma (ADR-046): `write_enabled` açık **ve** oturum `user` ile açıldıysa yazma aracı onaylıdır —
  `pending_action` pencerede onay kartı olur, karar aynı uca `action` ile gelir (onaylayan `embed:<user.id>`).
  Aksi hâlde yazma aracı modele verilmez. Kod çalıştırma asistanda açıksa pencerede de çalışır; üretilen dosya
  `files` ile döner. Pencerede dosya ekleme yok.
  `pending_action.outcome_unknown_before: true` (isteğe bağlı, yalnızca uyarı varken gönderilir): aynı işlemin önceki
  denemesine cevap gelmedi, işlem yapılmış olabilir; pencere kartta ziyaretçiyi uyarır.
- Grafik bloğu (`hisar-chart`, SM): pencere çizmez ve gizler (akışta yarım blok da görünmez); `answer` alanı bloğu
  olduğu gibi taşır.

### REST API bağlantısı (H11, ADR-051, owner/admin)

```
POST /mcp/api/preview {kind: openapi|manual, spec_text?, spec_url?, operations?[{method, path, name?, description,
                       params[{name, in: path|query, type, items?, required, description, example?}], body?,
                       body_required, kind?}]}
                                                → {title, version, servers[], warnings[], operations[{name, method,
                                                   path, description, kind: read|write|destructive, params[], has_body}]}
POST /mcp/api/connections {name, base_url, auth: none|bearer|api_key_header|api_key_query|basic, auth_name?, secret?,
                           source{…}, selected?[], kinds?{ad: sınıf}, context?}   [Idempotency-Key]
                                                → 201 McpConnection {kind: "api", status: pending}  (operatör onayı)
                                                  | 202 {provision_status: provisioning} (MCP ile aynı saga)
GET  /mcp/api/connections/{id}                  → {connection, auth, auth_name, source, spec_title, spec_version,
                                                   operations[]}   (sır yok); işlemde ayrıca parameters[{name, location,
                                                   type|null, items, required, description, example}], body_schema,
                                                   body_required, health{status, reason, latency_ms, checked_at, source}
POST /mcp/api/connections/{id}/operations {elle uç}   [Idempotency-Key]   → 201 {operation, renamed_from, rules[{id, name, effect,
                                                   outcome: moved|disabled|unmatched}], warnings[]}
PUT  /mcp/api/connections/{id}/operations/{ad} {elle uç, name yok}  → aynı biçim (200)
DELETE /mcp/api/connections/{id}/operations/{ad}  → {name, rules[]}
PUT  /mcp/api/connections/{id}/credentials {auth, auth_name?, secret?}  → McpConnection
POST /mcp/api/connections/{id}/try {name, arguments}  → {text, is_error}   yalnızca okuma işlemi; yanıt loglanmaz
```

- `spec_url` ve `base_url` `clean_url` kuralları (https, genel ad; geliştirmede `MCP_DEV_HOSTS`). Spec'teki sunucu
  adresi kullanılmaz (`servers` yalnızca öneri). `kinds` yalnızca daraltır; genişletme `api_spec_invalid`.
- Hata kodları: `api_spec_invalid` (422), `api_spec_fetch_failed` (422), `api_operation_limit_reached` (409),
  `api_call_invalid` (422), `api_bridge_disabled` (503, kurulumda kapalı), `api_bridge_unavailable` (502). API bağlantısının kimliği
  `PUT /mcp/connections/{id}/credentials` ile değişmez (`mcp_identity_mode_mismatch`, 409).
- **Köprü son sözü söyler (ARC, ADR-051 eki):** araç çağrısı yalnızca onaylı bağlantıda ve o an açık listedeki uçta
  çalışır (okuma `enabled_tools`, yazma `write_tools`); koşu sürerken kapatılan ya da silinen uç çalışmaz. `…/try`
  köprüde de yalnızca okuma ucunu kabul eder.
- Bağlantı onaylandıktan sonra araçlar, kurallar ve değerlendirme MCP bağlantısıyla aynı uçlardan. REST'te araç listesi
  geçitten değil kayıtlı uçlardan okunur.
- **Uçları sonradan değiştirme (ARC, ADR-051 eki; `connections.manage`).** `source.kind = manual` ve boş `operations`
  ile uçsuz bağlantı açılabilir. Yeni uç kapalı eklenir; açmak `PUT /mcp/connections/{id}/tools` (yazmada dört göz).
  **Bir ad, bir anlam:** yöntem, yol ya da sınıf (yazan uçta parametre ve gövde de) değişince uç yeni ad alır
  (`talep_ac` → `talep_ac_2`, `renamed_from`), iki listeden düşer ve kapalı başlar. Bırakılan ve silinen ad o bağlantıda
  bir daha verilmez; eklemede istenirse sunucu ekli ad verir. Eski ada bağlı `auto` kuralı kapanır, `deny` / `approve` /
  `second` yeni ada taşınır, `allow` taşınmaz; sonuç `rules`'ta ve denetim kaydında. Yalnız açıklama, örnek ya da okuma
  ucunda parametre / gövde değişince ad ve açıklık korunur. `kind` verilmezse ve yöntem aynıysa sınıf korunur.
- **Uç biçimi.** Yolda ve yol parametresinde `.` / `..` parçası (kodlanmışı dahil) reddedilir. `type: array` (`items`:
  string | integer | number) yalnızca sorguda; en çok 50 değer, fazlası kesilmez (`api_call_invalid`). `type: null`
  yalnızca düzenlemede: formun gösteremediği şema korunur. `example` skaler, ≤ 200 karakter; yalnızca
  `connections.manage` görür, modele ve araç şemasına girmez. Gövde şemasındaki `example` / `examples` / `default`
  atılır; girdi şemasının toplamı ≤ 20.000 bayt.
- **OpenAPI ucu okunduğu gibi kaydedilir (ARC).** Düzenlemede değişmemiş yol, açıklama ve girdi yukarıdaki elle uç
  sınırlarına takılmaz; parametre açıklaması 300 karakterle döner. Spec'te geçersiz yol (`/` ile başlamıyor, 300
  karakterden uzun, `.` / `..` parçası) atlanır ve `warnings`'e yazılır; belgenin kalanı alınır.

### MCP bağlantıları (1.10.8, ADR-021)

```
GET    /mcp/catalog                       → [{slug, name, vendor, category, hosting, data_leaves, connectable, auth, description, url, skills}]
GET    /mcp/tool-labels                   → {fields, technical, cards: {<katalog kartı | browser>: {tools: {<araç>: {done, act, arg?}}, fields}}}
                                             metinler {tr, en?} (ADR-023 eki); sohbet adımı ve onay kartındaki `catalog` anahtarı
GET    /mcp/connections                   → [{id, slug, name, catalog_slug, url, hosting, status (ConnectionStatus),
                                              review_note, enabled_tools, provision_status (ProvisionStatus),
                                              health{status, reason, latency_ms, checked_at, source} | null,
                                              operation_count | null, ...}]
POST   /mcp/connections {name, catalog_slug?, url?, auth: none|bearer|api_key|basic, secret?, context?,
                         identity_mode?: IdentityMode (tenant|user|mixed), oauth_client?: {client_id, client_secret?,
                         authorization_endpoint?, token_endpoint?, scopes[]}}  [Idempotency-Key]
                                          → 201 McpConnection | 202 McpConnection {provision_status: provisioning}
GET    /mcp/connections/{id}/tools        → {connection, tools: [{name, title, description, read_only, enabled}]}
PUT    /mcp/connections/{id}/tools {tools[], write_tools[]?}   → tools: yalnızca read_only (`mcp_write_tool_blocked`);
       write_tools (ADR-040): salt okunur olmayan, yıkıcı olmayan (`mcp_destructive_tool_blocked`); yoksa değişmez.
       İki liste birlikte ≤ 200. REST bağlantısında artık olmayan ad 409 `change_request_stale`
PUT    /mcp/connections/{id}/credentials {auth?, secret}  → kimlik bilgisini yenile (auth yalnızca özel bağlantıda;
       kartta karttan). Belirteç kırpılır; yanıtta ve denetim kaydında yok (mcp.credentials_updated)
PATCH  /mcp/connections/{id} {context}    → bağlantı bilgisi (≤ 1000; kartta context_required ise boş olamaz)
PUT    /mcp/connections/{id}/access {allowed_groups[]} → McpConnection (connections.manage; YT3 K9): kullanabilen
       gruplar, boş = herkes, en çok resource_groups_max; denetim connection.access. Grubu dışındaki kişinin sohbet /
       görev / sesli görüşme / alt asistan koşusunda bu bağlantının araçları ajana hiç verilmez; gömmede imzalı
       oturumun grubu; API anahtarı kanalında gruplu bağlantı kapalı. `my-links` kullanamadığı bağlantıyı listelemez;
       `oauth/start` ona 404 `not_found` döner, akış sürerken gruptan çıkılırsa geri dönüş tamamlanmaz (hesap
       bağlanmaz); kendi bağlı hesabını kaldırma (`DELETE …/oauth`) açık kalır
POST   /mcp/connections/{id}/check        → {connection, operations[{name, health}], skipped[{name, reason}], unfinished,
                                             measured}   "Şimdi denetle" (connections.manage; aşağıda)
DELETE /mcp/connections/{id}              → 204 (LiteLLM sunucusu hemen; takım izni iş akışıyla, M3)
POST   /mcp/oauth/start {connection_id? | connection_slug?, return_to?}  → {authorize_url}   (her rol, kendi adına)
GET    /mcp/oauth/callback?state&code|error → 303 return_to?hesap=baglandi | hesap=hata&kod=<hata kodu>
DELETE /mcp/connections/{id}/oauth        → 204 kendi bağlı hesabını kaldır (her rol)
GET    /mcp/my-links                      → [{connection_id, slug, name, identity_mode, linked_at|null}] (her rol)
POST   /mcp/connections/{id}/oauth/revoke-all → {count} herkesin bağlı hesabını kaldır (owner/admin)
```

- **Kullanıcı başına kimlik (ADR-072):** `identity_mode=user` kurum kimliği almaz (auth/secret yok sayılır); `mixed`
  kurum kimliğiyle okur, kullanıcı kimliğiyle yazar. OAuth istemcisi keşif + DCR'den ya da `oauth_client`'tan;
  vekil / sır anahtarı yoksa `mcp_oauth_unsupported`. Kullanıcı kipindeki bağlantı yöneticinin hesabını bağlamasını
  bekler (araç listesi onun hesabıyla). `GET /mcp/connections` kullanıcı / karma kipte `linked_users` (sayı) döner.
  Sohbet adımında `error: auth_required` + `link` (bağlantının kısa adı): kullanıcı hesabını bağlamadı.

- **Açılış saga'sı (DZ3 A3, ANAYASA §5):** bağlantı önce `provision_status: provisioning` ile yazılır, LiteLLM
  sunucusunu iş akışı kurar ve dener; istek sonucu 20 sn bekler. Bittiyse 201 ve bugünkü sonuç (`ready`; onay
  durumu ve deneme notu aşağıdaki gibi). Sürüyorsa **202**, gövde aynı biçim, `provision_status: provisioning`: ön
  yüz `GET /mcp/connections`'ı `ready` ya da `failed` olana kadar yoklar. Eşzamanlı başarısızlıkta bağlantı yazılmaz
  ve hata döner: `mcp_auth_failed` (kimlik reddedildi), `mcp_server_rejected` (geçit kaydı reddetti),
  `gateway_unavailable`; sonradan başarısız olan bağlantı listede `failed` kalır, silinir. Kurum kimliği sırrı
  saklanamıyorsa (kasa ya da yerel anahtar yok) `secret_store_unavailable` (503).
- **Bağlantı sağlığı (ARC).** `health.status`: `unknown` (henüz denenmedi) | `ok` | `slow` (`connection_slow_ms`'ten uzun) |
  `unreachable` | `auth_failed`. `reason` kısa kod: `rejected` (kimlik kabul edilmedi), `server_error`, `timeout`, `connect_failed`,
  `example_rejected` (sistem cevap verdi ama örnek değeri kabul etmedi; durum `unknown`). Ham yanıt ya da hata metni
  saklanmaz, dönmez, loglanmaz.
  - MCP: onaylı ve kurum kimlikli bağlantılar `connection_health_interval_min` aralığıyla geçidin araç listesinden
    yoklanır (0 = kapalı); araç çağrılmaz. Geçidin kendi hatasında, sonuç bildirmediğinde ya da süre dolduğunda kayıt
    değişmez (denetimde `measured: false`). Kişisel hesaplı bağlantı (`identity_mode=user`) yoklanmaz: "Şimdi denetle"
    basanın kendi hesabını kullanır; hesabı bağlı değilse ya da kabul edilmezse `mcp_user_auth_required` (409),
    kaydedilmez.
  - REST: durum uçlarda durur (`source`: `check` | `use`); bağlantınınki denenmiş uçların en kötüsüdür. Uçları okumayan
    yanıtlarda (araç seçimi, bağlam, kimlik …) `health` ve `operation_count` null: bilinmiyor. Asistanın gerçek çağrısı
    durumu günceller (aynı durum en çok dakikada bir yazılır).
  - Kurum kimliği yenilenince `auth_failed` durumu (REST'te uçların) `unknown` olur; ötekiler kalır.
  - REST denetimi yalnızca okuyan GET uçlarını, kayıtlı `example` değerleriyle dener; istekte değer verilmez. Zorunlu
    değerin örneği yoksa uç çağrılmaz (`skipped`: `example_missing` | `example_invalid`). En çok 4 eşzamanlı, uç başına
    `connection_check_timeout_s` (REST'te en çok 20 sn), toplam 25 sn; yetişmeyen ya da
    beklenmeyen hatayla ölçülemeyen uç eski durumunda kalır (`unfinished`).
  - Yalnızca onaylı ve kurulu bağlantı (`mcp_not_approved`, 409). Sınır dış çağrıdan önce sayılır: bağlantı başına
    dakikada bir, kurum başına `connection_checks_per_hour` (`rate_limited`, 429); sayaç okunamazsa denetim yapılmaz.
- **`Idempotency-Key`** (8–200 karakter, MCP ve REST API bağlantısı): aynı anahtar ve aynı istek (sır özetlenmez) yeni
  bağlantı açmaz, ilkinin güncel hâlini döner (201 / 202); farklı istek `idempotency_key_reused` (422), ilk istek
  sürüyorsa `idempotency_in_progress` (409). Başarısız istek anahtarı boşaltır. 24 saat. Uç eklemede de aynı: tekrar
  ikinci uç açmaz, ilk ucun güncel hâli döner (arada silindiyse ya da adı değiştiyse 404).
- Hepsi owner/admin. Adres https ve genel olmalı (`url_not_public`, `url_unresolvable`); karttaki
  sabit adres ve kimlik türü kullanılır. Belirteç yanıtta ve denetim kaydında yok.
- Katalogdaki kurum içi kart ulaşılabilirse yanıt hemen `status: approved` (ADR-021 eki). Özel adres, bulut kartı
  ya da ulaşılamayan sunucu `pending` kalır; onay operatör konsolunda (`/ops/mcp`, ya da `make mcp-approve id=…`).
  Onaysız bağlantının araçları okunmaz (`mcp_not_approved`).
  Kurum başına `mcp_connections_per_tenant` (`mcp_connection_limit_reached`).
- Asistan tanımında `mcp: string[]` (≤ 5, onaylı bağlantı kısa adları; değilse `validation_error`) ve
  `mcp_write: bool` (onaylı yazma, varsayılan false; `mcp` boşsa false).
- **Sistem başına yazma izni (ARC, ADR-040 eki):** `mcp_write_connections: string[] | null` — `mcp` içinden yazmaya açık
  sistemler (`mcp` dışı ad düşer). İstekte liste varsa `mcp_write` ondan türetilir (boş liste → `false`).
  - Alan yok ya da `null` "alan yok" demektir, "hepsi" değil: kayıtlı liste `mcp` ile kesişerek sürer; istek
    `mcp_write: false` ise liste boşalır, kendiliğinden yeniden dolmaz.
  - Listesi olmayan eski asistanda (`null`) `mcp_write` seçili bütün sistemler içindir. Yazması açıkken `mcp` seçimi
    değişirse sunucu açık listeye geçer: eskiler açık, eklenen sistem kapalı.
  - Yazması kapanan sistemin araçları `api_auto_tools`'tan düşer; liste boşalırsa `api_write` `approve` olur. Listede
    yazması kapalı sistemin aracı `validation_error` (422). `write_tools_gone` ve `auto_tool_stale` uyarıları da
    yalnızca yazması açık sistemlere bakar.
  - Şablon ve pazaryeri paketi alanı taşımaz (`template_invalid` / paket doğrulaması); şablon güncellemesi korur, sürüm
    geri yükleme saklı değeri aynen getirir.
- `basic` kimlikte `secret` = `kullanıcı:anahtar` (Atlassian Cloud: e-posta + API anahtarı); LiteLLM base64'ler.

### Kurum talimatı ve adım alanları (H1, docs/19)

- `GET /tenants/me/agent-settings` → `{instructions, changed_by, changed_at}` (herkes);
  `PUT /tenants/me/agent-settings {instructions}` (owner/admin, ≤ 4000) — kurumun bütün asistanlarına.
- `GET /tenants/me/wait-phrases` → `[{kind, default_status, default_phrases, status, phrases, updated_at}]` (herkes;
  bekleme ifadeleri, göç 0096: araç türlerinde yazı modu durum satırı + sesli ara cümleler, `waiting` / `silence` /
  `farewell` yalnızca ses); `PUT /tenants/me/wait-phrases/{kind} {status?, phrases?}` (owner/admin; boş alan merkezi
  varsayılanı kullanır, ikisi de boşsa sıfırlanır; durum ≤ 80, 1–10 cümle, her biri ≤ 120);
  `DELETE /tenants/me/wait-phrases/{kind}` → varsayılana döner.
- Sohbet adımı (`steps[]`, SSE `step`): `count` (araç sonucunda tanınan kayıt sayısı), `empty` (boş sonuç);
  bağlı sistem adımında `arguments` girdinin tamamı (portal ve API; gömülü pencerede boş).
- agent-service yanıtında `metadata.context.harness`: çalışan platform kuralları sürümü.
- Adımda `dry_run` (kuru çalıştırma: yazma dış sisteme gitmedi — önizleme, değerlendirme). Gömülü pencere `done`
  olayında yalnızca önizlemede `dry_run: [araç]`. Önizleme oturumu agent-service'e `metadata.hisar_channel =
  "preview"` gönderir (ADR-044).
- Onay kararı (ADR-044): karar aynı çalıştırmayı sürdürür; durum yoksa `mcp_action_expired` 410.

### Araç kataloğu ve webhook ayarı (H8, ADR-048)

- Araç kataloğu: bağlantı onayı, `PUT /mcp/connections/{id}/tools` ve `GET …/tools` (araç penceresi) kataloğu
  sunucudan yeniler; ayrıca saatte bir süresi dolanlar (`mcp_catalog_refresh_h`). Bağlantı başına en çok 200 araç;
  asistan başına `mcp_per_assistant` bağlantı (`validation_error`). Bağlantı bilgisi değişince araçlar yeniden gömülür.
- Sohbet adımında `search_tools` (`arguments: {sorgu}`, `count`: açılan araç sayısı).
- Sohbet adımında `current_time` (`arguments: {}`, argümansız; KSD2 K4): asistan saate baktı. Araç her asistan
  çalıştırmasında bulunur ve onaysızdır; sonucu (kurumun saati) adımda yer almaz. Gömülü pencerede canlı adım
  metniyle görünür.

**Kurum araç kuralları (ADR-049, owner/admin)**

```
GET    /mcp/rules                                → [{id, position, name, connection, tool, conditions[{field, op, value}], effect, message, assistants[], channels[], enabled, approvers[]}]
         effect: allow | approve | deny | auto | second (KK-B: ikinci kişi onaylar; yalnızca yazma aracında, kurumda en az iki
         yönetici; approvers[] kullanıcı kimlikleri, owner/admin olmalı, boş = isteyen dışındaki herhangi biri)
POST   /mcp/rules {name, connection, tool, conditions, effect, message?, assistants?, channels?, enabled?} → 201 {…, warnings[]}
PUT    /mcp/rules/{id}                           → {…, warnings[]}   sıra korunur
DELETE /mcp/rules/{id}                           → 204
PUT    /mcp/rules/order {ids[]}                  → sıralı liste (bütün kurallar bir kez)
POST   /mcp/rules/test {connection, tool, arguments, assistant?, channel?, draft?, draft_id?}
                                                 → {effect: allow|approve|deny|auto|null, rule_id, rule_name, message}
```

`effect: auto` ("Görevde kendisi yapsın", OT O3, ADR-049 eki): yalnızca tek bir onaylı yazma aracında; kanal
kendiliğinden `task` olur (başka kanal `tool_rule_invalid`). Değerlendirmede `deny` / `approve` her zaman önce.

- `tool`: katalogdaki araç ya da `*`. `effect: approve` yalnızca onaylı yazma için açılmış araçta. `op`: `eq`, `neq`,
  `contains`, `not_contains`, `starts_with`, `in` / `not_in` (liste ya da virgülle), `lte` / `gte` (sayı), `exists`,
  `missing`, `matches` (güvenli düzenli ifade). Hatalı kural `tool_rule_invalid` (422), sınır `tool_rules_per_tenant`
  `tool_rule_limit_reached` (409). `warnings`: koşul alanı aracın girdi şemasında yok (engel değil).
- `test`: kaydetmeden dener; `draft` verilirse düzenlenen kural `draft_id`'nin sırasında (yeni kuralsa sonda) yer alır.
- `GET /mcp/connections/{id}/tools` araç başına `input_schema` döner (kural düzenleyicisinde alan önerisi).

**Bağımlılık uyarıları (ADR-049; asistan başına `görür` kademesi, kurum geneli owner/admin)**

```
GET /assistants/{id}/dependencies   (görür; kullanamayana 404, kullanana 403) → [{kind, severity: warning|info, target: draft|production|test|eval, subject, message, version?, case?}]
GET /assistants/dependency-issues                → sorunlu asistanlar [{assistant_id, slug, name, warnings, infos}]
GET /assistants/dependency-impact?connection=|skill=  → bunu kullanan asistanlar [{id, slug, name}] (silmeden önce)
```

`kind`: `connection_missing`, `connection_unapproved`, `write_tools_gone`, `auto_tool_stale`, `skill_missing`,
`delegate_missing`, `delegate_unpublished`, `delegate_cycle`, `eval_tool_missing`, `eval_schema_changed`.

```
GET    /tenants/me/webhooks                      (owner/admin) → [{id, url, events, status, failures, last_status, last_error, last_at, created_at}]
POST   /tenants/me/webhooks {url, events[]}      → 201 {…, secret}   imza sırrı yalnızca burada
DELETE /tenants/me/webhooks/{id}                 → 204
POST   /tenants/me/webhooks/{id}/rotate          → {secret}
POST   /tenants/me/webhooks/{id}/activate        → askıdan çıkar (hata sayacı sıfırlanır)
POST   /tenants/me/webhooks/{id}/test            → 202 teslim kaydı (deneme kuralı: Çalıştırmalar › Webhook)
GET    /tenants/me/webhooks/{id}/deliveries      → son 20 teslim [{id, event, status, attempts, last_error, created_at, delivered_at}]
```

- Adres tek SSRF denetiminden geçer (bağlantı adresleriyle aynı kural, DZ4 adım 3): https ve genel ad; iç / özel
  IP ve kurum içi ad son ekleri (`.local`, `.localhost`, `.internal`, `.lan`, `.home`, `.intranet`, `.corp`, `.test`,
  `.invalid`, `.example`, `.arpa`) `url_not_public` (422); biçim hatası (kullanıcı bilgisi, parça, 500 karakterden
  uzun, https değil) `validation_error` (422). Sorgu ve port serbest. Asıl koruma çıkış vekilinde. Geliştirme ana
  makinesi (`MCP_DEV_HOSTS`) http olabilir. Sınır `webhooks_per_tenant` (`webhook_limit_reached`); askıdaki adrese
  deneme `webhook_suspended`.
- Olaylar, gövdeleri, en az bir kez teslim ve deneme kuralı: Çalıştırmalar › **Webhook** (dış istemcinin bölümü, tek
  kaynak). Görüşme sonucu olayını harness tüketir (voice'un iç olayı `voice.call_outcome_recorded`, B4).

```
GET  /tenants/me/tool-limits               (studio.assistants.manage) → [{key, value, default, min, max, editable,
                                                                          set_by: tenant|operator|null}]
PUT  /tenants/me/tool-limits/{key} {value, reason? (≤ 300)}   (harness.tasks.limits; varsayılan owner) → 204
POST /tenants/me/tool-limits/{key}/reset {reason? (≤ 300)}    (harness.tasks.limits; varsayılan owner) → 204
```

- Kurumun araç sınırları (DYS, ADR-076 eki): `key` `agent_tool_calls_per_run` (bir cevapta toplam) ya da
  `agent_calls_per_tool` (aynı araç). `min` / `max` kurumun aralığıdır; operatör dışına çıkabilir (0 = sınırsız). Aralık dışı değer ve aynı aracın sınırını toplamın
  üstüne çıkaran yazma ya da varsayılana dönüş `limit_invalid_value` (400); iki sınırdan biri 0 ise sıra aranmaz.
  Operatörün koyduğu değerin sıfırlanması ve başka kısıt anahtarı 403, bilinmeyen anahtar 404. Değişiklik "kurum:" izli
  `limit.changed` olarak `audit_log`'da, sonraki mesajda geçerli. Sınırın kapsamı: docs/07 › Alt görev.

```
GET /tenants/me/web-search                (asistan gören herkes) → {allowed, editable, set_by: tenant|operator|null, monthly_limit}
PUT /tenants/me/web-search {allowed, reason?}   (harness.tasks.limits; varsayılan owner) → aynı gövde
```

- Kurumun web araması ayarı (WA, ADR-107): `allowed` = kısıt bayrağı `web_search_allowed` (varsayılan kapalı; kurumun
  kararı, operatör değiştiremez). Görev ayarlarıyla aynı mekanizma: değişiklik "kurum:" izli `limit.changed` olarak
  `audit_log`'da, gerekçe isteğe bağlı. `monthly_limit` = `web_searches_per_month` (operatörün; 0 = sınırsız).
  Kurulumda açık olup olmadığı `/auth/me` › `features.web_search`. Yeni hata kodu yok (izinsiz değişiklik `forbidden`).

```
GET /settings/run-detail                                          (analytics.run_detail.settings; varsayılan owner)
  → {allowed, retention_days, retention_min, retention_max}
PUT /settings/run-detail {allowed, retention_days, reason?}       (aynı izin) → aynı gövde
```

- Kurumun koşu ayrıntısı ayarı (KAY, ADR-112): `allowed` = `run_detail_allowed` (varsayılan kapalı), `retention_days` =
  `run_detail_retention_days` (7–90 gün, varsayılan 30). İkisi de kurumun kararı, operatör değiştiremez. Değişen her
  değer "kurum:" izli `limit.changed` olarak `audit_log`'da; sonraki koşulardan geçerli. Kapatınca yeni kayıt yok, var
  olanlar süresinde silinir.
- Kurulum anahtarı `RUN_DETAIL_ENABLED` (varsayılan kapalı; `/auth/me` › `features.run_detail`) kapalıyken açma isteği
  `run_detail_disabled` (409); kapatmak ve süreyi değiştirmek serbest.
- Bu izin koşunun içeriğini göstermez: içerik `analytics.run_detail.view` ister (o da `analytics.view`'u kapsar).
- `GET /tenants/me` › `run_detail`: kurulum ve kurum birlikte açık mı (sohbette çalışana bilgi notu; herkes görür).

### Asistan arşivi (AR, ADR-074)

```
GET    /assistants/{id}/archive-impact  (düzenler) → {busy_runs, tasks, delegated_by[], embed_enabled, api_calls_30d}
POST   /assistants/{id}/archive {cancel_runs?} (düzenler) → 204   süren iş varsa 409 assistant_busy (cancel_runs ile iptal edilir)
POST   /assistants/{id}/unarchive       (düzenler) → 204
DELETE /assistants/{id}  (studio.assistants.delete ya da siler kademesi) → 204  yalnızca arşivden
                                                       (assistant_not_archived); kullanılıyorsa
                                                       409 assistant_delete_blocked {details: [{field, issue}]};
                                                       kademeyle + dört göz açık → 202 {request} (resource_delete)
```

`AssistantOut.archived_at`. Arşivdeki asistanla sohbet / API / gömme / alt asistan / görev: 409 `assistant_archived`.

### Otonom görevler (OT O1, ADR-073; owner/admin)

```
GET    /tasks                          → [{id, name, assistant_id, instructions, cron, owner_subject, notify, enabled,
                                           paused_reason, last_run_id, last_run_at, last_run_status, created_at}]
                                         (last_run_status: queued | running | requires_action | completed | failed;
                                          last_error_code, failure_streak — son açılıştan beri üst üste hata,
                                          failures_to_pause, auto_paused — kendiliğinden durdu)
POST   /tasks {name, assistant_id, instructions, cron, notify}  → 201 (zamanlama DBOS'ta; kurulamazsa satır yazılmaz)
GET    /tasks/{id} · PUT /tasks/{id} · DELETE /tasks/{id} → 204
POST   /tasks/{id}/pause · /tasks/{id}/resume → görev
POST   /tasks/{id}/run                 → 202 (DBOS zamanlamasını hemen tetikler; aynı denetimler)
GET    /tasks/{id}/runs/{run_id}/transcript → {status, steps: [TaskStepOut], answer, files: [ChatFileOut],
                                          error_code, sources: [ChatSourceOut] (cevaptaki [n] atıfları)};
                                          TaskStepOut = ChatStepOut + running (süren alt görev; onay bekleyen
                                          `pending` değil) + auto (kademe 3 onaysız yazma), iç içe steps aynı tiple;
                                          yalnızca görevin sahibi (GK)
POST   /tasks/stop-all                 → {count}
GET    /tasks/{id}/runs?limit=20       → [{id, status, created_at, duration_ms, answer, error_code, steps}]
```

**OT O2 (ADR-073 eki):** herkes kendi adına görev açar (`tasks_per_user`); üye yalnızca kendi görevlerini görür
(başkasınınki 404), owner/admin hepsini görür, durdurur ve siler; görevi yalnızca sahibi düzenler (403).

```
TaskIn  += level: 0 | 1 | 2              (0 salt okunur · 1 öneri, yazma kuru · 2 her yazma sahibinin onayıyla)
TaskOut += level, trigger: none | signed | secret_url, mine (isteyenin kendi görevi)
TaskRunOut += proposed: [{tool, arguments}]   (kademe 1: kuru çalışan yazma işlemleri)
POST   /tasks/{id}/apply               → 202 (kademe 1 önerilerini bu kez onaylı — kademe 2 — çalıştır; yalnızca görünür görev)
POST   /tasks/{id}/trigger {mode: signed | secret_url | none} → {mode, url?, secret?}
                                         (sahibi ya da yönetici; secret_url yalnızca owner/admin; sır / adres yalnızca bu yanıtta)
GET    /tasks/approvals                → [{run_id, task_id, task_name, action_id, connection, tool, arguments, expires_at, since,
                                         four_eyes, outcome_unknown_before}]
                                         (isteyenin kendi görevlerinin onay bekleyen işlemleri)
POST   /tasks/approvals/{run_id}/{action_id} {decision: approve | reject} → 202
                                         (portal sahibine yeni görev anahtarı basar; koşu `/v1/runs/{id}/actions` ile arka planda sürer)
```

**OT O4 (ADR-076):** kademe 4 — onaylı yazma listesinin tamamı onaysız.

```
POST   /tasks/{id}/autonomy {note?, level: 3|4}   kademe 4 yalnızca kademe 3'ten; onaylayan başka bir owner
GET    /tasks/{id}/autonomy → {target_level: 3|4, checks: [... , history, org], passed, pending_request_id}
GET    /tasks/settings → {full_autonomy, platform_allows, lowered}   PUT {full_autonomy} (yalnızca owner; kapatınca 4 → 3)
POST   /tasks/full-autonomy/stop → {count}         (owner / admin; kademe 4 görevler 3'e iner)
GET    /tasks/weekly → {auto_writes, failed, lowered}   (son 7 gün; yönetici kurum, üye kendi)
GET    /tasks/limits → {limits: [{key, group: level3|level4|guard|platform, value, default, min, max, editable,
                                   set_by: tenant|operator|null}], autonomous_tasks}   (herkes okur)
PUT    /tasks/limits/{key} {value, reason?} → 204     POST /tasks/limits/{key}/reset {reason?} → 204
       (yalnızca owner; platform aralığı dışı limit_invalid_value; operatör anahtarı ya da operatörün koyduğu değerin
        sıfırlanması 403; bilinmeyen anahtar 404)
GET    /tasks/{id}/memory → [{key, note, updated_at}]    DELETE /tasks/{id}/memory/{key} → 204
TaskApproval kararı: POST /tasks/approvals/{run}/{action} {decision: approve|reject|edit|respond, args?, message?}
Sohbet / gömme onay kartı: action {id, decision: approve|reject|edit|respond, args?, message?}
```

Karar türleri (bütün kanallar, `domain/decision.py`): `edit` argümanları değiştirip onaylar (nesne, ≤ 16 KB; kurum kuralı
yeniden değerlendirilir), `respond` işlem yapmadan modele not düşer (1–500 karakter); biçim dışı `validation_error`.

**OT O3 (ADR-075):** kademe 3 — kurala uyan yazma onaysız.

```
TaskOut += level 0–3, lowered_reason (kademe 3'ten kendiliğinden inişin nedeni)
TaskRunOut += auto: [adım]                     (görevin kendisi yaptığı yazmalar)
GET    /tasks/{id}/autonomy            → {checks: [{key: rules|eval|cases|identity, ok, detail}], passed,
                                          pending_request_id}   (bekleyen istek: isteyen /change-requests/{id}/withdraw)
POST   /tasks/{id}/autonomy {note?}    → 202 {change_request} (yalnızca sahibi; kapı tutmalı; kurumda başka yönetici)
                                         onay: /change-requests/{id}/approve (başka yönetici) → görev kademe 3
```

**Sonucu e-postayla gönder (TB3):** `TaskIn` / `TaskOut` `email_result` (varsayılan `false`). Kurumda
`task_result_email` = 0 iken açılamaz (`task_result_email_disabled`). Açıksa tamamlanan koşunun cevabı, kurumun koruma
kurallarıyla (desen paketi + kurum kuralları, MASKE kipi) maskelenmiş olarak sahibine gider — "tamamlandı" bildiriminin
yerine; ek yok, görev sayfasına bağlantı var; 8000 karakterden uzunsa kısaltılır. Kurum ya da görev sonradan
kapatırsa ya da desen paketi yoksa metin gitmez (görevin bildirim tercihi "her zaman"sa yalnızca bağlantı).

Formdan (`POST` / `PUT /tasks`) kademe 3 seçilemez (`task_autonomy_request`); kademe 3'teki görevde düzenleme kademeyi
korur. Kapı tutmuyorsa istek `task_autonomy_gate`; tek yöneticide `four_eyes_needs_two_admins`; onayda hâl değiştiyse
`change_request_stale`.

Dış sistemin tetiği (API ana makinesi, oturumsuz, CSRF dışı):

```
POST /v1/tasks/{tenant_id}/{task_id}/trigger           X-Hisar-Signature: t=<unix>,v1=<HMAC-SHA256(t + "." + gövde)>
POST /v1/tasks/{tenant_id}/{task_id}/trigger/{token}   (gizli adres; imza yok)
     Idempotency-Key: <isteğe bağlı, 8–200 karakter>   gövde: JSON ≤ 16 KB   → 202 {event_id}
```

İmza giden webhook'la aynı biçim (5 dk tolerans). Doğrulanamayan her istek aynı 401 `task_trigger_rejected` (görevin
varlığı / tetik türü sızmaz); durmuş görev 409 `task_paused`; saatlik sınır 429 (`task_triggers_per_hour`); büyük
gövde 413; JSON değil 422. Aynı `Idempotency-Key` ilk olayı döner, ikinci koşu açılmaz; anahtar diğer
`Idempotency-Key` uçlarıyla aynı kuralla doğrulanır (8–200 karakter, kısa ya da uzun anahtar 422 `validation_error`,
2026-11-23 — önceden doğrulanmadan 200 karaktere kesiliyordu). Gövde talimatın sonuna
"Olay verisi" bloğu olarak (veri, talimat değil) eklenir.

### Sandbox ağ izin listesi (ADR-053)

```
GET    /tenants/me/sandbox-domains               (owner/admin) → [{id, domain, note, created_by, created_at, kind}]
POST   /tenants/me/sandbox-domains {domain, note?, kind?} → 201  (biçim normalleştirilir: küçük harf, IDNA, şema / yol atılır)
POST   /tenants/me/sandbox-domains/bulk {domains: [...], note?, kind?} → 200 {added: [...], skipped: [{domain, reason}]}  (IE)
DELETE /tenants/me/sandbox-domains/{id}          → 204
GET    /tenants/me/sandbox-internet              (owner/admin) → {mode: allowlist | open}  (IE, ADR-081)
PUT    /tenants/me/sandbox-internet {mode}       → {mode}
```

- Kip (IE, ADR-081): `allowlist` (varsayılan) yalnızca `kind: allow` (`DomainKind`) alan adlarına; `open` `kind: block` olanlar
  dışında her genel siteye. Her kipte yalnızca HTTPS, iç / özel adrese çözülen ad reddedilir. `kind` varsayılan
  `allow`; aynı ad iki listede olabilir, tekillik ve sınır tür başına. Kip değişikliği denetime yazılır, bir sonraki
  çalıştırmadan geçerli; geçersiz kip ya da tür `validation_error` (422).

- Alan adı ya da alt alan jokeri (`*.firma.com.tr`, kendisini kapsamaz); IP, port, yol, iç adlar `sandbox_domain_invalid`
  (422). Aynısı `sandbox_domain_exists` (409); sınır `sandbox_domains_per_tenant` (`sandbox_domain_limit_reached`).
- Toplu ekleme (IE): en çok 500 girdi; `reason` `invalid` (biçim) | `exists` (listede var) | `duplicate` (girdide
  yinelenen). Eklenecekler sınırı aşarsa hiçbiri eklenmez: `sandbox_domain_limit_reached`, `details` `limit`, `current`,
  `adding`. Her eklenen tek tek denetime yazılır.
- Asistan tanımında `code_network` (yalnızca `code_exec` açıkken saklanır). İkisi birden: kod çalıştırma yalnızca bu
  alanlara HTTPS ile çıkar. Değişiklik sonraki çalıştırmadan geçerli. Ekleme / silme denetime yazılır.
  Değerlendirmede (kayıt dahil, DAK) ve önizlemede (KGD) kod ağa çıkmaz; kayıtta tarayıcı araçları da verilmez.
- Asistan tanımında `browser` (TA, ADR-078; kapalıyken sözlükte yok): web tarayıcısı aynı listeyle; liste boşsa
  tarayıcı araçları verilmez. Platform açıklığı `/auth/me` › `features.browser` (`BROWSER_ENABLED` ve sandbox).
- `/auth/me` › `features.web_search` (WA, ADR-107): kurulumda web araması açık mı (`WEB_SEARCH_ENABLED`); eski
  istemci alanı yok sayar. Kurumun ayrıca açması gerekir (`web_search_allowed`, kurum sahibi).
  `browser_read_only` (kapalıyken sözlükte yok): yazan araçlar verilmez.
  Tarayıcının yazan araçları (tıklama, yazma, form) onay kartında `connection: "browser"`, `tool: browser_…`.
- Asistan tanımında `voice` (SES S6, ADR-089; kapalıyken sözlükte yok): `{voice (hazır ses ya da kurum sesinin
  UUID'si), greeting (≤ 300), interruptions, silence_s (5–120), max_minutes (1–30), handoff (≤ 300),
  reasoning_effort (RE; boş → gönderilmez, yukarıda Düşünme seviyesi)}`. Sesli görüşmede
  koşu `voice` kanalındadır (voice-agent portal anahtarıyla `metadata.hisar_channel = "voice"`; başka anahtar işaretle
  kanal değiştiremez): yazma araçları verilmez, tarayıcı yok, istemde konuşma dili ipucu. Araç kuralı ve koşu
  kanallarına `voice` (göç 0090).
- Asistan sohbetinde portal-api `metadata.hisar_workspace = <konuşma kimliği>` gönderir (kalıcı çalışma alanı; yalnızca
  portal sohbet anahtarından kabul edilir). Kişisel projenin genel sohbetinde ayrıca `metadata.hisar_project =
  {instructions, shared}` (KPA, PPY; `shared` her zaman açıkça, ayrıntı › Kişisel projeler; yalnızca portal sohbet
  anahtarı ve genel hedef, aksi yok sayılır).

### Ajan pazaryeri (MP adım 3, owner/admin; kapalı altyapı)

```
GET    /marketplace/packages                     → [{slug, publisher, kind, version, name, description, category,
                                                     release_note, config_schema, published_at}]  (son sürüm)
GET    /marketplace/packages/{package}           → aynı kart
GET    /marketplace/installations                → [{id, slug, assistant_id, package, version, config, status,
                                                     installed_by, created_at, updated_at, allowed_groups}]
POST   /marketplace/installations {package, slug, config} → 201
GET    /marketplace/installations/{slug}
PUT    /marketplace/installations/{slug}/config {config}
POST   /marketplace/installations/{slug}/upgrade {config?}   → paketin son sürümüne
PUT    /marketplace/installations/{slug}/access {allowed_groups[]} → kurulum (marketplace.manage; YT3 K9): boş =
                                                 herkes; denetim installation.access. Gruplu kurulu ajan Agent
                                                 Protocol kataloğunda yok, grubu dışındakine ve API anahtarına 404
DELETE /marketplace/installations/{slug}         → 204
```

- Bu aşamada kapalı: kurumda `marketplace_enabled` = 0 ise katalog `[]`, diğer uçlar `not_found` (404). Görünen
  paket: `public` herkese; `private` / `internal` yalnızca kitlesindeki kuruma. Görünmeyen paket de 404 (varlık
  sızdırılmaz).
- Hiçbir uç mühürlü içeriği döndürmez; yalnızca kart, şema ve kurumun kendi değerleri.
- `slug` kurumda tekil kısa ad (`[a-z0-9][a-z0-9-]{1,62}`, `installation_exists` 409); çağrı kimliği
  `assistant_id` = `agent:<slug>` (sohbet, `/v1/runs`, Agent Protocol; MP adım 4). Sınır `installations_per_tenant`
  (`installation_limit_reached` 429).
- Değerler kurulu sürümün şemasıyla harness'in doğrulayıcısından geçer (`config_invalid`, `details` yalnızca alan
  adları). Yükseltmede mevcut ya da verilen değerler yeni şemaya uymuyorsa `config_invalid` döner ve kurulum eski
  sürümde kalır.

### Onaylı yazma (ADR-040)

- Asistan sohbetinde (`POST /assistants/{id}/chat[/stream]`, `message` + `conversation_id` ile) yanıt
  `pending_action: {id, connection, tool, arguments, expires_at, via[]}` taşıyabilir; adımda `pending: true`.
  `via`: öneriyi alt asistan yaptıysa zincir (üstten alta kısa adlar, ADR-054); karar yine bu sohbetten verilir,
  önce alt sonra üst çalıştırma sürer. Alt adımlar `steps[].steps[]` (iki seviye).
  İsteğe bağlı `outcome_unknown_before: true`: aynı işlemin önceki denemesine cevap gelmedi, işlem yapılmış olabilir;
  uyarı yoksa alan hiç yoktur. Yeniden açılan konuşmadaki kartta da durur (CY2).
- Karar: aynı uca `{message, conversation_id, action: {id, decision: approve|reject}}`. Yanıtta
  `action: {id, status: approved|rejected|failed}`. Kayıtlı konuşma şart (yoksa 422); yalnızca asistan sohbeti.
- Hatalar: `mcp_action_not_found` 404 (başka kullanıcı / asistan / yok), `mcp_action_expired` 410,
  `mcp_action_decided` 409.
- Konuşma ayrıntısında (`GET /conversations/{id}`) cevap iletisinde `pending_action` / `action`.
- agent-service: `metadata.hisar_action` yalnızca portal sohbet anahtarından okunur; yazma araçları API,
  gömme, değerlendirme ve taslakta modele verilmez. Düz model çağrısında `tools[].type` yalnızca `function`.

### Kullanım, servis durumu, etkinlik (1.10.2, ADR-018)

```
GET /usage?start=YYYY-MM-DD&end=YYYY-MM-DD   (owner/admin) → {start, end, totals, previous, daily[{day, metrics,
                                              by_model, by_key}], by_model[], by_key[], by_assistant[{…, ref: slug}]}
                                              (asistanlarda yerleşik genel ve doküman asistanı da)
GET /usage/assistants/{slug}?start&end        (owner/admin) → asistan görünümü: AssistantInsights + builtin,
                                              satisfaction_daily[{day, up, down}], health_daily[{day, runs, errors,
                                              not_found, p95_ms}]; yerleşiklerde evals ve soru konuları boş
GET /usage/assistant-health?start&end         (owner/admin) → {start, end, retention_days, assistants[{slug, name,
                                              runs, answered, not_found, errors, avg_ms, p95_ms, errors_by_category,
                                              liked, disliked}],   (👍/👎: genel → general-assistant, koleksiyon → document-assistant)
                                              guard_blocks[{rule, count}], connections[{connection, calls, failed,
                                              failures_by_reason}], recent_errors[{started_at, assistant_slug,
                                              assistant_name, error_code, error_category, guard_rule, request_id,
                                              run_id}],
                                              daily[{slug, day, runs, errors, not_found, p95_ms}], pending_candidates}
GET /usage/patterns?start&end&assistant       (owner/admin) → Analitik genel bakış desenleri: {start, end,
                                              activity[{dow 1–7, hour 0–23, runs}] (Europe/Istanbul),
                                              channels[{day, channel, runs}], topics_enabled, topics[{assistant_slug,
                                              assistant_name, label (maskeli temsilci soru), questions, people,
                                              not_found}] (konular açıksa, en çok sorulan önce, en çok 30),
                                              events[{day, kind: publish, label, ref}] (dönemde yayınlanan asistan)}
GET /usage/runs?start&end&assistant&channel&finish&before
                                              (owner/admin) → koşu izi (ADR-050), en yeni önce, 50'lik sayfa:
                                              [{id, assistant_slug, assistant_name, channel, started_at, duration_ms,
                                              outcome, finish, error_code, error_category, guard_rule, request_id,
                                              prompt_tokens, completion_tokens, model_role, turns, retries,
                                              fallback_used, tool_calls[{tool, ok, error?}]}]; `channel` koşunun
                                              yedi kanalından biri (harness `Channel`), başkası 422
GET /usage/end-users?start&end                (owner/admin) → son kullanıcı kırılımı (H20 adım 8d), en çok token önce,
                                              en çok 200: [{end_user, runs, prompt_tokens, completion_tokens, errors,
                                              last_at}]  (API koşuları; kimlik `metadata.user_id` / `user`)
GET /usage/users?start&end                    (owner/admin) → portal üyesi başına kullanım (KK; sohbet, önizleme,
                                              görev), en çok token önce, en çok 500: {start, end, members (üye
                                              sayısı; benimseme), monthly_tokens, warn_pct, users[{user_id, email, role, runs, prompt_tokens,
                                              completion_tokens, tokens, spend, errors, assistants, last_at,
                                              month_tokens}]}. `spend` yaklaşık: dönemin sohbet modeli token fiyatı
                                              (gömme hariç, kurum fiyatı) × kişinin tokenı. `month_tokens` bu takvim
                                              ayı (Europe/Istanbul). Üyelerde olmayan kimlikte `email` boş
GET /usage/value?start&end                    (owner/admin) → değer raporu (KK-C): {start, end, default_minutes,
                                              totals, previous: {hours, done, writes, rejected, auto_writes, task_runs,
                                              liked, disliked}, assistants[{slug, name, assistant_id?, done, task_runs,
                                              people, writes, rejected, liked, disliked, minutes, custom, hours}]}.
                                              done: cevaplanan koşu (onaya duran ilk yarı, değerlendirme, önizleme
                                              hariç); writes: karar verilmiş çalışan yazma; hours = done × minutes / 60
                                              (tahmini; minutes asistanın değeri ya da `value_minutes_per_run`)
PUT /usage/value/{assistant_id} {minutes}     (owner/admin) → 204; 0–600, null = önerilen varsayılana dön; denetimde
GET /usage/me                                 (herkes) → {month_tokens, monthly_tokens, warn_pct}: kişinin kendi ayı
GET /usage/limits                             (owner/admin) → [{key, group: user_budget, value, default, min, max,
                                              editable, set_by}]  (`user_monthly_tokens`, `user_budget_warn_pct`)
PUT /usage/limits/{key}  {value, reason?}     (owner) → 204; platform aralığında (BOUNDS), denetimde `kurum:` önekiyle
POST /usage/limits/{key}/reset  {reason?}     (owner) → 204; yalnızca kurumun koyduğu değer
GET /usage/runs/{id}                          (owner/admin) → + timeline[{k: model|tool|retry|fallback|route|approval|
                                              limit, ms, tokens, tools, problem, reason, tool, ok, error, count, pending,
                                              search, phase, id, steps[{id, tool, ok, error, ms, count, pending,
                                              steps}], language, file_count, file_types[], file_bytes, action_id,
                                              decision: approve|reject|edit|respond, approver{id, email}, dropped}]
                                              (route: yönlendirici kararı; phase=guard koruma; steps: alt görevin iç
                                              adımları; approval: karar ve veren üye; limit: `tool` için yapılmayan
                                              çağrı sayısı `count`; dropped: son olayda, tavanı aşınca düşen olay),
                                              started_by{id, email} (yalnızca portal, deneme, değerlendirme ve görev
                                              koşusunda; üye çıkarıldıysa null; API, gömme ve ses koşusunda hep null),
                                              context_tokens, history_dropped, api_run_id   (içerik yok)
GET /usage/runs/{id}/detail                   (analytics.run_detail.view; varsayılan owner) → {state: written|pending|
                                              failed|off|expired|out_of_scope, steps[{id, inputs[{name, text, state}],
                                              titles[{text, state}], files[{text, state}], output{text, state},
                                              message{text, state}}], truncated, created_at}   (maskeli içerik; aşağıda)
GET /status                                   → [{name: gateway|search|agent|ingest, ok, queue?}]
GET /activity                                 (owner/admin) → [{action, at}]   (son 12; auth.* ve tenant.* hariç)
```

- **Kaynak:** LiteLLM `/team/daily/activity?team_ids=<kurumun takımı>` ve `/tag/daily/activity?tags=<kurumun
  etiketleri>` (ücretsiz uçlar). Varsayılan son 30 gün, en çok 400 gün; `previous` aynı uzunlukta bir önceki
  dönem (değişim rozeti).
- **Fiyat (ADR-030):** `spend` alanları **kurum fiyatıyla** (liste × kurum çarpanı), para birimi `/auth/me`
  `currency`. `monthly_budget` (null = sınırsız) ve `month_spend` (bu takvim ayı) aynı birimde. Anahtar
  `max_budget` ve `spend` de kurum fiyatıyla girilir ve görünür; LiteLLM'e çarpana bölünerek yazılır.
- **Koşu ayrıntısı (KAY, ADR-112):** `steps` çizelgedeki olay ve iç adımla `id` üzerinden eşleşir; yazılmayan alan
  null, içeriği yazılmayan adım listede yok (mühürlü ajanda `steps` boş). Metnin `state`'i: `full` bütün, `cut`
  kısaltıldı, `dropped` güvenle kısaltılamadı (`text` boş). `truncated`: koşunun toplam sınırına sığmayan metinler
  yazılmadı. Üst `state` `written` değilse `steps` boş: `pending` koşu yeni bitti, `failed` yazılamadı ya da 60
  saniyede yazılmadı (sırada olabilir), `off` koşu başlarken kayıt kapalıydı, `expired` saklama süresi doldu,
  `out_of_scope` bu kanalda tutulmaz. Her istek aynı işlemde `run.detail_viewed` denetim satırı yazar (koşu
  kimliği ve bakan); satır yazılamazsa içerik dönmez. `analytics.view` tek başına yetmez (403); olmayan ya da başka kurumun koşusu 404. Yanıt önbelleğe alınmaz.
- **Model adları:** yalnızca güncel adlar (`hisar-…`, ADR-026). ADR-026 öncesi kayıtlardaki rol adları
  (`strong`, `judge`…) rolün bugünkü adına birleşir; model grubu olmayan çağrılar (MCP aracı, başarısız istek) ve
  artık olmayan adlar boş adlı tek satırdır (portalde "Diğer").
- **Ham yanıt aktarılmaz:** model kırılımı yalnızca API adlarıyla (`model_groups`: `hisar-…`, models.toml) — iç model
  adı (`models` kırılımı) okunmaz (ANAYASA §7.5). Anahtar kırılımı yalnızca kurumun takımının anahtarları; portal
  sohbet anahtarları "Portal sohbeti" tek satırında. Asistan kırılımı agent-service'in her model çağrısına
  koyduğu kiracıya özgü etiketten: `t:<tenant_id>:assistant:<slug>` — portal yalnızca kendi etiketlerini sorgular.
- `/status` yalnızca çalışıyor/çalışmıyor ve işleme kuyruğu uzunluğu döner (hata metni, adres yok).
- `/activity` yalnızca eylem adı ve zaman; kim/ne ayrıntısı dönmez.

### Operatör konsolu — ops-api (ADR-029)

Ayrı süreç ve ana makine (`OPS_HOST`); `/api` öneki Traefik'te kalkar. Oturum `hisar_ops_session` (SameSite=Strict; üretimde
`__Host-` önekli, giriş çerezi de),
değişiklikler `X-Hisar-CSRF` ister. Müşteri portal-api'sinde bu yollar yoktur.

```
GET  /auth/login?next=/yonetim/…        → 302 hisar-ops realm'i (prompt=login: parola + OTP)
GET  /auth/callback                      → 302 konsol; hata → /yonetim/giris?hata=<kod>
POST /auth/logout                        → {logout_url}
GET  /ops/me                             → {email, currency, roles[]}   (platform-operator | catalog-editor)
GET  /ops/applications                   → [kurum] (pending_approval + yarıda kalan provisioning)
POST /ops/applications/{slug}/approve    → kurum (provisioning ise kurulumu sürdürür)
POST /ops/applications/{slug}/reject     {reason} → 204
GET  /ops/tenants?status=                → [kurum]   GET /ops/tenants/{slug} → {tenant, daily[], by_model[]}
POST /ops/tenants/{slug}/suspend         {reason} → {keys_changed}   POST …/reactivate → {keys_changed}
PUT  /ops/tenants/{slug}/billing         {price_factor (0–10], monthly_budget|null} → kurum (ADR-030)
GET  /ops/mcp                            → [bekleyen bağlantı]   POST /ops/mcp/{id}/review {approve, reason?} → 204
GET  /ops/prices                         → {currency, models: [{model, kind, aliases[], price_in, price_out,
                                            initial_in, initial_out, last_change|null}]}   (ADR-030 eki)
GET  /ops/prices/{model}/history         → [{model, price_in, price_out, currency, changed_by, reason, changed_at}]
PUT  /ops/prices/{model}                 {price_in, price_out (0–1.000.000, 1M token), reason (3–300)} → model
GET  /ops/models                         → {backend, share_total, models: [{model, key, kind, state, customer, roles[],
                                            aliases[], gpu_share|null, context|null, replacement|null,
                                            retired_on|null}]}   (salt okunur, ADR-026 eki)
GET  /ops/guard/model                    → {model|null, name|null, choices: [{key, name}],
                                            changes: [{model|null, changed_at, changed_by}], health}   (KS)
PUT  /ops/guard/model                    {model: <models.toml anahtarı> | null} → aynı biçim   (KS)
GET  /ops/tools                          → [{key, name, description, url}]   (yapılandırmadaki bileşen bağlantıları)
GET  /ops/sso                            → [{tenant_slug, tenant_name, protocol, provider, domain, status, live,
                                            enabled, submitted_by, submitted_at, updated_at}]   (ADR-034)
GET  /ops/tenants/{slug}/sso             → {status, config|null, dns_name, dns_value}   (sır yok)
POST /ops/tenants/{slug}/sso/approve     {note?} → 204 (sağlayıcı kurumun realm'inde, YT1; sır silinir)
POST /ops/tenants/{slug}/sso/reject      {reason} → 204   POST …/sso/remove {reason} → 204 (Keycloak'tan kaldırır)
GET  /ops/templates                      → [{slug, name, category, source: builtin|console, status, latest_version,
                                             audience, audience_tenants, tenants, assistants, updated_at}]
GET  /ops/templates/{slug}               → şablon (aşağıda)
POST /ops/templates/draft                {yaml} | {document} → şablon   (katalog biçimi, YAML ya da formdan sözlük; kısa ad
                                         içinden, yoksa oluşur)
POST /ops/templates/{slug}/publish       {audience: all|selected, tenants: [kısa ad]} → şablon   (yeni sürüm)
PUT  /ops/templates/{slug}/audience      {audience, tenants} → şablon   (sürüm açılmaz)
POST /ops/templates/{slug}/withdraw      {reason (3–500)} → şablon
GET  /ops/voice/lexicon                  → [merkezi sözlük kaydı]   (ADR-088 ek)
POST /ops/voice/lexicon                  {term, reading, case_sensitive?, stem?, domain?} → 201 kayıt
PUT  /ops/voice/lexicon/{id}             {term, reading, case_sensitive, stem, domain} → kayıt
DELETE /ops/voice/lexicon/{id}           → 204
GET  /ops/wait-phrases                   → [{kind, status, phrases, updated_by, updated_at}]   (merkezi bekleme ifadeleri)
PUT  /ops/wait-phrases/{kind}            {status (araç türünde zorunlu), phrases (1–10)} → ifade
```

Bu bölümde yalnızca `/ops/me`, `/ops/templates*`, `/ops/voice/lexicon*` ve `/ops/wait-phrases*` katalog editörüne (`catalog-editor`) açıktır; geri kalanı
`platform-operator` ister (`operator_role_required`). Şablon (SK, ADR-080) = `{slug, status, audience,
audience_tenants: [kısa ad], latest_version, created_by, updated_at, draft, draft_yaml, card: katalog kartı | null, problem,
unpublished_changes, versions: [{version, published_by, published_at}], events: [{action, actor, at, version,
audience, tenants (sayı), reason}]}`. Taslak ve yayım yerleşik şablonlarla aynı kurallardan geçer (`template_invalid`);
`verified` ve `evaluation` yalnızca dosya kataloğunda. Yerleşik kısa ad alınamaz (`template_slug_taken`); değişmeyen
taslak yeniden yayımlanmaz (`template_unchanged`); hedef ve geri çekme yalnızca yayındakinde
(`template_not_published`); seçili hedefte en az bir, var olan kurum (`template_audience_invalid`). `template_invalid` ve
`template_audience_invalid` nedeni `details: [{field: "reason", issue}]` ile döner (konsol iletiye ekler). Kullanım
(`tenants`, `assistants`) yalnızca sayı.

Merkezi sözlük kaydı (ADR-088 ek) = `{id, term, reading, case_sensitive (varsayılan true), stem, domain: abbreviation |
organization | finance | law | unit | technology | word, updated_by, updated_at}`. Bütün kurumlarda seslendirmede geçerli
(en geç bir dakikada), kurum görmez; kurumun aynı yazılıştaki kaydı ezer. Aynı yazılış (harf duyarsız) bir kez —
yalnızca ikisi de harf duyarlı ve harfleri farklıysa iki kayıt (`central_term_exists`); en çok 3000 kayıt
(`lexicon_limit_reached`). Her yazma işlem kaydına (`ops:<e-posta>`).

Modeller (`/ops/models`) `models.toml`'dan okunur, konsoldan yazılmaz: önce açık modeller, sonra beklemedeki
(`standby`) ve emekli (`retired`) olanlar. `roles` ve `aliases` yalnızca açık modelde dolu; `share_total` yalnızca açık
modellerin GPU payı toplamıdır (vLLM; ollama'da 0). `gpu_share` ollama'da ve emekli modelde, `context` ses ve emekli
modelde `null`; `replacement` emekli müşteri modelinde yerine geçen ad.

Koruma modeli (`/ops/guard/model`, KS; ANAYASA §7.5 istisnası: operatör kayıtlı modeli anahtarıyla seçer): yalnızca
platform-operator. `choices` açık müşteri sohbet modelleridir; başka anahtar `guard_model_not_available` (422).
`null` anlamsal denetimi kapatır (kural katmanı sürer, yargıç denetimleri "denetlenmedi" sayılır). Seçim platform
geneli, `guard_model_changes`'e operatörün kimliğiyle (`ops:<e-posta>`) eklenir (yalnızca ekleme, `hisar_ops`);
`changes` son 20 değişiklik, yeniden eskiye. guard-service yeni seçimi en geç 30 sn içinde kullanır. Seçili model
sonradan kapanırsa `model` / `name` `null` döner ve yargıç çağrılmaz. `health` servis ve yargıç sağlığıdır
(`{reachable, judge_healthy, judge_error_at|null, judge_error_reason|null}`; guard-service durum ucu, ops-api'nin kendi
belirteciyle); kartta uyarı portal Koruma sayfasındakiyle aynı.

Fiyat yalnızca kurum modellerinde (`customer = true`; takma ad ayrı fiyatlanmaz → 404). PUT önce geçmişe ekler, sonra
LiteLLM'e yazar; geçide yazılamazsa `gateway_unavailable` (kayıt durur, sonraki eşitleme uygular).

Kurum = `{tenant_id, slug, name, status, requester_domain, created_at, users, collections, documents, assistants,
last_activity, usage: metrics(30 gün, liste fiyatı), price_factor, monthly_budget, customer_spend}` — yalnızca sayılar; içerik ve kullanıcı e-postası yok. Gerekçe 3–500
karakter, denetim kaydına (`detail.by = ops:<e-posta>`).

| Kod | HTTP | Ne zaman |
|---|---|---|
| `operator_required` | 403 | Token'da konsol rolü (`platform-operator` ya da `catalog-editor`) yok (müşteri hesabı) |
| `operator_role_required` | 403 | Operatörün rolü bu uca yetmiyor (katalog editörü kurum, kısıt, fiyat uçlarına giremez; SK) |
| `mfa_required` | 403 | Token'da ikinci etken (`amr: otp`) yok — TOTP kurulum girişi ya da SSO çerezi |
| `tenant_not_found` | 404 | Kısa ad yok |
| `provisioning_in_progress` | 409 | Başka bir onay sürüyor (tek kilit) |
| `invalid_tenant_status` | 409 | Durum geçişe uygun değil |
| `sso_not_submitted` | 409 | Onay bekleyen SSO isteği yok |
| `sso_changed` | 409 | Kurum isteği inceleme sırasında değiştirdi (Keycloak'a uygulanan eski hâl; yeniden onay) |
| `sso_metadata_unreadable` | 422 | Keycloak meta veri adresini okuyamadı |
| `central_term_exists` | 409 | Merkezi sözlükte aynı yazılış var (harf duyarsız; ikisi de harf duyarlıysa harfleri farklı olabilir) |
| `phone_number_taken` | 409 | Telefon numarası başka bir kuruma atanmış (kapalı olsa da; TEL, ADR-106) |

### portal-api hata kodları

| Kod | HTTP | Ne zaman |
|---|---|---|
| `not_authenticated` | 401 | Oturum yok veya süresi dolmuş |
| `invalid_org_token` | 401 | İç uç: kurum belirteci geçersiz (imza, realm, hedef kitle, süre; SG F2) — portal kullanıcısı görmez |
| `csrf_required` | 403 | GET dışı istekte `X-Hisar-CSRF` yok |
| `no_tenant` | 403 | Kiracısı olmayan oturum kiracı ucuna geldi |
| `tenant_not_active` | 403 | Kiracı `active` değil (onay bekliyor, askıda); API anahtarlı çağrıda anahtarın kiracısı |
| `forbidden` | 403 | Rol yetersiz (kendi kiracısında); `/v1/runs` portal / gömme anahtarıyla çağrıldı; `/v1/audio/calls/…/outcome(s)` kurum API anahtarı dışında bir anahtarla çağrıldı; `/v1/guard/check`, `/v1/moderations` kurum API anahtarı dışında bir anahtarla çağrıldı |
| `not_found` | 404 | Kaynak yok **veya başka kiracının** |
| `invalid_login_state` | 400 | callback `state`/`nonce` eşleşmiyor veya süresi geçmiş |
| `user_in_other_tenant` | 409 | Davet edilen kişi başka bir kiracının üyesi (ADR-015) |
| `last_owner` | 409 | Son owner düşürülemez / silinemez |
| `email_not_verified` | 403 | Doğrulanmamış e-postayla başvuru |
| `already_member` | 409 | Kiracısı olan kullanıcı başvuru yapıyor |
| `signup_pending` | 409 | Bekleyen başvurusu var |
| `slug_taken` | 409 | Kısa ad kullanımda |
| `user_exists` | 409 | E-posta bu kiracıda kayıtlı |
| `idempotency_key_reused` | 422 | Aynı anahtar, farklı istek gövdesi |
| `idempotency_in_progress` | 409 | Aynı `Idempotency-Key` ile ilk istek sürüyor |
| `key_name_taken` | 409 | Bu kiracıda aynı adlı anahtar var |
| `key_limit_reached` | 409 | Kiracının toplam anahtar sınırı (`keys_per_tenant`) dolu |
| `guardrail_rule_limit_reached` | 409 | Kurumun koruma kuralı sınırı dolu |
| `guard_profile_not_found` | 404 | Koruma profili yok ya da başka kurumun (KS) |
| `guard_profile_name_taken` | 409 | Kurumda aynı adlı koruma profili var (büyük / küçük harf duyarsız) |
| `guard_profile_limit_reached` | 409 | Kurumun koruma profili sınırı (`guard_profiles_per_tenant`) dolu |
| `guard_default_profile_locked` | 409 | Varsayılan koruma profili silinemez |
| `guard_topic_limit_reached` | 409 | Profilin (ya da tabanın) yasak konu sınırı (`guard_topics_per_profile`) dolu |
| `guard_profile_in_use` | 409 | Koruma profilini bir asistanın taslak ya da yayındaki tanımı kullanıyor (`details`: `assistants` sayısı) |
| `guard_text_too_long` | 422 | Denetlenecek metin sınırı (`guard_check_max_chars`) aşıldı |
| `presentation_template_not_found` | 404 | Sunum şablonu yok ya da başka kurumun (SM; studio katalog şablonunun `template_not_found`'undan ayrı) |
| `presentation_template_invalid` | 422 | Sunum şablonu açılamıyor ya da kullanılamıyor: bozuk / parolalı dosya, desteklenmeyen içerik, eksik yerleşim (kapak, bölüm başlığı, başlık ve içerik, yalnızca başlık, boş), saklanan dosya kayıtla uyuşmuyor (SM; Türkçe neden ve eksik yerleşim adları iletide; `details`: `[{"field": "reason", "issue": "<neden kodu>"}]`, kod `corrupt`, `encrypted`, `not_presentation`, `unsupported`, `missing_layouts`) |
| `template_macro` | 422 | Sunum şablonunda makro var (.pptm / .potm türü ya da `vbaProject`; SM) |
| `template_external_link` | 422 | Sunum şablonunda dış bağlantı, OLE / gömülü nesne ya da ActiveX var (SM) |
| `template_has_slides` | 422 | Sunum şablonu (.pptx) slayt içeriyor; yalnızca yerleşimleri olan şablon kabul edilir (SM) |
| `template_too_large` | 413 | Sunum şablonu dosyası (`presentation_template_max_bytes`) ya da açılmış paketi (`presentation_template_unpacked_max_bytes`) sınırı aşıyor (SM) |
| `template_limit_reached` | 409 | Kurumun sunum şablonu sınırı (`presentation_templates_per_tenant`) dolu (SM) |
| `logo_invalid` | 422 | Logo PNG ya da JPEG değil, bozuk ya da sınırı (`presentation_logo_max_bytes`) aşıyor (SM) |
| `docgen_unavailable` | 502 | Sunum motoruna (docgen-service) ulaşılamadı ya da yanıtı kullanılamadı (SM) |
| `docgen_timeout` | 504 | Sunum motoru süre sınırında (`presentation_render_timeout_s`; sıra beklemesi dahil) yanıt veremedi (SM) |
| `guard_semantic_required` | 409 | Asistanda anlamsal denetim kapatılmak isteniyor ama kurum tabanı anlamsal kategori zorluyor (`details`: kategoriler) |
| `guard_service_unavailable` | 503 | Koruma Servisi'ne ulaşılamadı: portal Dene (`POST /guardrails/check`); proje talimatı kaydında ayrıca yargıç denetleyemediyse (`POST /projects`, `PATCH /projects/{id}`; KPA) |
| `guard_model_not_available` | 422 | Ops: koruma modeli olarak açık bir müşteri sohbet modeli seçilmedi (`PUT /ops/guard/model`) |
| `url_not_public` | 422 | Dış adres (MCP / REST / OAuth bağlantısı, webhook) genel değil: iç / özel IP, kurum içi ad ya da iç adrese çözülüyor |
| `url_unresolvable` | 422 | Dış adresin (bağlantı) alan adı çözülemedi |
| `mcp_not_connectable` | 409 | Katalog kartı henüz bağlanamıyor (OAuth, yakında) |
| `mcp_connection_exists` | 409 | Kurumda aynı kısa adlı bağlantı var |
| `mcp_connection_limit_reached` | 409 | Kurumun MCP bağlantı sınırı dolu |
| `mcp_write_tool_blocked` | 422 | Salt okunur olmayan araç okuma listesinde açılmak istendi (ANAYASA §7.8) |
| `mcp_auth_failed` | 502 | Bağlı sistem kimlik bilgisini reddetti (401/403); kimlik bilgisini güncelle |
| `mcp_server_rejected` | 502 | Model geçidi MCP sunucu kaydını reddetti (bağlantı açılmadı; DZ3 A3) |
| `secret_store_unavailable` | 503 | Bağlantı sırrı bu kurulumda saklanamıyor (kasa ya da yerel anahtar yok; DZ3 A3) |
| `mcp_user_auth_required` | 409 | Kullanıcı kipindeki bağlantı (ADR-072): kullanıcı kendi hesabını henüz bağlamadı ya da bağlantısı iptal edildi |
| `mcp_identity_mode_mismatch` | 409 | İşlem bağlantının kimlik kipine uymuyor: REST API bağlantısının ya da kullanıcı kipindeki bağlantının kurum kimliği değiştirilmek, kurum kimlikli bağlantıya kişisel hesap bağlanmak istendi |
| `mcp_oauth_unsupported` | 422 | Bağlı sistem kullanıcı başına girişi (OAuth) duyurmuyor; istemci bilgisini elle gir ya da kurum hesabıyla bağla |
| `mcp_oauth_registration_failed` | 422 | Sistem otomatik istemci kaydını (DCR) kabul etmedi; OAuth istemci kimliğini ve sırrını elle gir |
| `mcp_oauth_exchange_failed` | 502 | Bağlı sistem girişi tamamlamadı (kod değişimi reddedildi); yeniden dene |
| `mcp_oauth_state_invalid` | 400 | Hesap bağlama isteğinin süresi doldu, başka kullanıcıya ait ya da zaten kullanıldı; yeniden bağla |
| `mcp_oauth_denied` | 400 | Kullanıcı bağlı sistemde girişi onaylamadı |
| `task_schedule_invalid` | 422 | Görev zamanlaması geçersiz ya da saatte birden sık (OT O1; 5 alanlı cron, dakika tek sayı) |
| `task_limit_reached` | 409 | Kurumun görev sınırı (`tasks_per_tenant`) dolu |
| `tasks_disabled` | 409 | Otonom görevler bu kurumda kapalı (`tasks_per_tenant` = 0) |
| `project_not_found` | 404 | Kişisel proje yok, sana açık değil (kurum yöneticisi dahil) ya da başka kurumun (KPA, PPY) |
| `project_conflict` | 409 | Proje, paylaşımı ya da hazır prompt sen açtıktan sonra değişti; yenileyip yeniden dene (PPY) |
| `project_sharing_disabled` | 403 | Proje paylaşımı bu kurumda kapalı (`project_shares_max` = 0; paylaşımlar silinmez, PPY) |
| `project_limit_reached` | 409 | Kişinin proje sınırı (`projects_per_user`) dolu (KPA) |
| `projects_disabled` | 403 | Projeler bu kurumda kapalı (`projects_per_user` = 0; veri silinmez, KPA) |
| `project_prompt_not_found` | 404 | Hazır prompt bu projede yok (PPY) |
| `project_prompt_limit_reached` | 409 | Projenin hazır prompt sınırı (`project_prompts_max`; 0 = eklenemez) dolu (PPY) |
| `task_paused` | 409 | Görev durdurulmuş; "Şimdi çalıştır" için önce başlatılmalı |
| `task_assistant_unpublished` | 409 | Görev yalnızca yayındaki asistanla çalışır |
| `task_autonomy_gate` | 409 | Kademe 3 isteği: kapının bir şartı tutmuyor (kural, ölçüm, araç sorusu ya da kullanıcı kimliği; ayrıntı mesajda) |
| `task_result_email_disabled` | 409 | Görev sonucunu e-postayla gönderme kurumda kapalı (`task_result_email` = 0; Görev ayarları, kurum sahibi açar; TB3) |
| `run_detail_disabled` | 409 | Koşu ayrıntısı kaydı bu kurulumda kapalı (`RUN_DETAIL_ENABLED`); kurum açamaz (KAY) |
| `task_autonomy_request` | 409 | Kademe 3 (kurala uyan yazma onaysız) formdan seçilmez; yalnızca dört gözlü istekle açılır (OT O3) |
| `task_trigger_rejected` | 401 | Görev olay tetiği reddedildi (imza yok / geçersiz / eski, gizli adres yanlış ya da tetik kapalı; ayrım dışarı söylenmez, OT O2) |
| `assistant_archived` | 409 | Asistan arşivde (AR): hiçbir kanalda çalışmaz; konuşmaları okunur |
| `assistant_busy` | 409 | Asistanın kuyrukta / süren / onay bekleyen koşusu var; bitmesini bekle ya da `cancel_runs` ile arşivle |
| `assistant_not_archived` | 409 | Kalıcı silme yalnızca arşivdeki asistanda |
| `assistant_delete_blocked` | 409 | Asistan hâlâ kullanılıyor (süren koşu, görev ya da onu alt asistan olarak kullanan asistan; `details`) |
| `mcp_destructive_tool_blocked` | 422 | Yıkıcı (destructiveHint) araç onaylı yazmada açılmak istendi ya da REST API bağlantısında yıkıcı işlem çağrıldı (ADR-040) |
| `mcp_action_not_found` | 404 | Onay bekleyen işlem yok ya da başka kullanıcının / asistanın (ADR-040) |
| `mcp_action_expired` | 410 | Onay süresi (`mcp_action_ttl_s`) doldu ya da araç öneriden sonra değişti / kapandı; asistandan yeniden istenir |
| `mcp_action_decided` | 409 | İşlem için zaten karar verildi |
| `mcp_not_approved` | 409 | Bağlantı henüz onaylanmadı |
| `mcp_unreachable` | 502 | MCP sunucusuna (vekil üzerinden) ulaşılamadı |
| `mcp_already_reviewed` | 409 | Operatör: bağlantı zaten değerlendirilmiş |
| `sso_public_domain` | 422 | Herkese açık e-posta alanı (gmail.com …) kurum alanı olamaz |
| `sso_url_not_public` | 422 | Meta veri adresi https/genel değil ya da iç adrese çözülüyor |
| `sso_domain_taken` | 409 | Alan adı başka kurumda kayıtlı |
| `sso_dns_not_found` | 409 | `_hisar-sso.<alan>` TXT kaydı bulunamadı |
| `sso_domain_unverified` | 409 | Alan adı doğrulanmadan onaya gönderildi |
| `sso_already_submitted` | 409 | İstek zaten operatör onayında |
| `sso_not_configured` | 404 | SSO taslağı yok |
| `sso_not_live` | 409 | Etkin olmayan bağlantı açılıp kapatılmak istendi |
| `sso_live` | 409 | Etkin bağlantı kurumdan silinemez (kapat ya da operatörden kaldırma iste) |
| `payload_too_large` | 413 | İstek gövdesi sınırı aşıldı: akışlı uçta `stream_max_body_bytes`, tarayıcı MCP ucunda gövde sınırı, `/v1/runs` ek dosyasında `api_run_file_max_bytes`, agent-service'te gövde 10 MiB (`max_body_bytes`; resimli istek dahil, GR) |
| `webhook_limit_reached` | 409 | Kurumun webhook adresi sınırı doldu (ADR-048) |
| `webhook_suspended` | 409 | Askıdaki adrese deneme gönderilemez; önce etkinleştir |
| `embed_disabled` | 403 | Asistanın gömmesi kapalı (oturum açarken ya da açık oturumda) |
| `embed_session_invalid` | 401 | Gömme belirteci yok, biçimsiz ya da süresi dolmuş |
| `model_not_allowed` | 403 | Gömme anahtarı başka model/asistan çağırdı (agent-service) |
| `model_retired` | 410 | Düz model adı emekli bir kurum modelinin (`customer = true`) adı; yerine geçen model `details[0].issue`'da (agent-service `/v1/chat/completions`, akışlı ve akışsız; geçide gitmez; ADR-099 ek 1). İç modelin (`customer = false`) emekli adı bugünkü yoldan geçidin yanıtını alır |
| `model_disabled` | 503 | Düz model adı beklemedeki (kapalı) bir kurum modelinin adı (agent-service `/v1/chat/completions`, akışlı ve akışsız; geçide gitmez; ADR-099 ek 1). İç modelin (`customer = false`) kapalı adı bugünkü yoldan geçidin yanıtını alır |
| `content_blocked` | 400 | İleti kurumun koruma kuralına takıldı (sohbet uçları; agent-service'ten); kurumun ret metni varsa `message` odur ve `details` `{field: "message", issue: "tenant"}` taşır (KYR, agent-service › Hata biçimi) |
| `user_limit_reached` | 409 | Kiracının kullanıcı sınırı (`users_per_tenant`) dolu |
| `role_permission_limit` | 409 | Kurum rolündeki izin sayısı `role_permissions_max`'ı aşıyor (YT2) |
| `system_role_locked` | 409 | Sistem rolü (`rol:owner`, `rol:admin`, `rol:member`) değiştirilemez, silinemez, gruba / kişiye bu yoldan verilemez (YT2 K4) |
| `permission_not_held` | 403 | Kişinin kendi etkin izinlerinde olmayan izni role koyma ya da o izni taşıyan rolü / grubu verme, alma (YT2 K4; `details[].issue` = izin) |
| `self_access_change` | 403 | Kişi kendi rolünü ya da grup üyeliğini değiştiremez (YT2 K4) |
| `role_exists` | 409 | Kurum realm'inde aynı anahtarlı rol var (YT2) |
| `group_exists` | 409 | Kurum realm'inde aynı adlı grup var (YT2) |
| `group_not_found` | 404 | Grup kurum realm'inde yok (YT2) |
| `role_limit_reached` | 409 | Kurumun rol sınırı (`tenant_roles_max`) dolu (YT2 K6) |
| `group_limit_reached` | 409 | Kurumun grup sınırı (`tenant_groups_max`) dolu (YT2 K6) |
| `role_in_use` | 409 | Silinmek istenen rol kişilerde / gruplarda; onayla (`force=true`) silinir (`details`: `users`, `groups` sayıları; YT2 K8) |
| `group_in_use` | 409 | Silinmek istenen grubun ağacında üye, rol, alt grup ya da kaynak kullanımı var; onayla (`force=true`) silinir, kayıtlardaki yollar temizlenir (`details`: `members`, `roles`, `subgroups`, `assistants`, `collections` sayıları; YT2 K8, YT3) |
| `group_sole_access` | 409 | Grup (ya da alt grubu) bazı asistan / koleksiyonların tek kullanır grubu; silinirse kaynak herkese açılırdı, `force` ile de silinmez — önce kaynağın erişimi değiştirilir (`details`: `assistants`, `collections` sayıları; YT3) |
| `group_too_deep` | 422 | Yeni grubun yolu `group_depth_max` düzeyi aşıyor (YT3 K4, K11) |
| `collection_name_taken` | 409 | Kiracıda aynı adlı koleksiyon var |
| `collection_limit_reached` | 409 | `collections_per_tenant` dolu |
| `collection_archived` | 409 | Koleksiyon arşivde: arama, sohbet ve yükleme yok; önce arşivden çıkar (YT3) |
| `collection_busy` | 409 | Koleksiyonda alımı süren doküman var; arşivlenmez (`details`: `busy_documents`) |
| `collection_not_archived` | 409 | Kalıcı silme yalnızca arşivdeki koleksiyonda |
| `collection_delete_blocked` | 409 | Alımı süren doküman varken koleksiyon kalıcı silinmez (`details`: `busy_documents`) |
| `document_in_trash` | 409 | Aynı adlı doküman Silinenler'de; geri al ya da kalıcı sil |
| `assistant_limit_reached` | 409 | `assistants_per_tenant` dolu |
| `tool_limit_reached` | 409 | Asistanda `tools_per_assistant`'tan fazla araç |
| `assistant_not_published` | 409 | Hiç yayınlanmamış asistanla sohbet ya da gömmeyi açma (ADR-043) |
| `nothing_to_publish` | 409 | Taslak yayındaki sürümle aynı |
| `publish_rule_failed` | 409 | Taslak kurumun yayın kuralını geçmedi (`details[].field` = kural) |
| `skill_slug_taken` | 409 | Kurumda ya da platformda aynı kısa adlı skill var |
| `skill_limit_reached` | 409 | `skills_per_tenant` dolu |
| `skill_too_large` | 413 | Skill ek dosyaları sayı ya da toplam boyut sınırını aşıyor |
| `skill_not_found` | 404 | Kurum skill'i yok (ya da başka kiracının) |
| `file_not_found` | 404 | Üretilen dosya yok, süresi doldu ya da çağıranın değil (ADR-042; `/v1/runs`: dosya bu çalıştırmanın değil) |
| `eval_case_limit_reached` | 422 | Değerlendirme setinde `eval_cases_per_assistant`'tan fazla soru |
| `eval_set_empty` | 422 | Değerlendirme seti boşken koşu başlatıldı |
| `eval_run_active` | 409 | Asistan için kuyrukta ya da çalışan bir değerlendirme var |
| `eval_run_limit_reached` | 429 | Kiracının son 24 saatteki koşu sınırı (`eval_runs_per_day`) doldu |
| `eval_same_settings` | 422 | Yan yana karşılaştırmada iki taraf aynı ayarda; skill içeriği ayar sayılmaz (IAK) |
| `eval_role_insufficient` | 403 | Yan yana karşılaştırmayı başlatanın rolü arka planda asistanı denemeye yetmiyor (IAK) |
| `eval_run_not_done` | 409 | Karşılaştırılan koşulardan biri bitmedi (IAK) |
| `eval_compare_same_run` | 422 | Karşılaştırmada iki koşu da aynı (IAK) |
| `eval_no_documents` | 422 | Soru önerisi: asistana bağlı koleksiyonda hazır doküman yok |
| `eval_no_text` | 422 | Soru önerisi: hazır doküman var ama bütün parçaları çok kısa (< 40 karakter; SOS) |
| `eval_candidate_closed` | 409 | Değerlendirme adayı zaten sete eklendi ya da yoksayıldı (ADR-036) |
| `eval_case_duplicate` | 409 | Adayın sorusu değerlendirme setinde zaten var (ADR-036) |
| `general_assistant_disabled` | 403 | Genel asistan kurumda kapalı (ADR-037) |
| `general_attachments_disabled` | 403 | Genel sohbette dosya ekleme kurumda kapalıyken `attachment_ids` gönderildi (GY; karar ek aranmadan) |
| `general_setup_done` | 409 | Kurumun ilk kurulumu zaten tamamlanmış; gönderilen ad ve metin yazılmadı (IKK) |
| `tenant_logo_invalid` | 422 | Kurum logosu okunamadı (PNG / JPEG / WebP değil, bozuk, çok büyük boyutlu) ya da 64 KB'ye sığmadı (IKK) |
| `avatar_invalid` | 422 | Avatar: bilinmeyen hazır avatar ya da görsel kurala uymuyor (PNG / JPEG / WebP, ≥ 256×256, kareye yakın; ADR-039) |
| `avatar_too_large` | 413 | Avatar görseli 1 MB'tan büyük (ADR-039) |
| `attachment_budget_full` | 409 | Konuşmanın eklerinin toplam metni `chat_attachment_chars`'ı aşıyor; yeni sohbette ekle (ADR-038) |
| `eval_suggestion_failed` | 502 | Soru önerisi: model okunabilir öneri üretmedi (iki deneme) |
| `unsupported_eval_file` | 415 | Değerlendirme seti dosyası Excel (.xlsx) ya da CSV değil / okunamadı |
| `template_not_found` | 404 | Katalogda olmayan şablon |
| `template_export_invalid` | 422 | Asistan katalog şablonu kurallarından geçmiyor (kısa ad biçimi, tanım; SD) |
| `template_update_none` | 404 | Asistanın şablonunun yeni sürümü yok (ya da o sürüm kapatıldı, SK; ya da şablon gizli, `listed: false`, SOS) |
| `template_update_stale` | 409 | Uygulanmak istenen sürüm güncel değil; şablonun daha yeni sürümü var (SK) |
| `template_slug_taken` | 409 | Kısa ad yerleşik (dosya) katalogda var (SK) |
| `template_unchanged` | 409 | Taslak yayındaki sürümle aynı (SK) |
| `template_not_published` | 409 | Hedef / geri çekme yalnızca yayındaki şablonda (SK) |
| `template_audience_invalid` | 422 | Hedef geçersiz: seçili hedefte kurum yok ya da bilinmeyen kurum, herkese yayımda kurum listesi (SK) |
| `template_invalid` | 422 | Şablon katalog kurallarından geçmiyor (kısa ad, tanım, skill, araç tavanı, doğrulanmış için değerlendirme; SK) |
| `collection_not_found` | 404 | Asistana ya da genel sohbete bağlanacak koleksiyon kiracıda yok |
| `document_limit_reached` | 409 | Koleksiyonda `documents_per_collection` dolu |
| `document_too_large` | 413 | Dosya `document_max_bytes`'ı aşıyor |
| `audio_too_large` | 413 | Ses API'si: dosya `stt_file_max_bytes`'ı aşıyor (ADR-088) |
| `text_too_long` | 413 | Ses API'si: seslendirme metni `tts_input_chars`'ı aşıyor; metni parçalara böl (ADR-088) |
| `unknown_voice` | 422 | Ses API'si: ses katalogda yok (`GET /v1/audio/voices`; ADR-088) |
| `speech_disabled` | 503 | Ses API'si: bu kurulumda `stt` / `tts` rolü, ses modelinin kayıt defteri ya da ses kayıtlarının nesne deposu tanımlı değil (yerel geliştirme; ADR-088) |
| `speech_unavailable` | 502 | Akışlı ses modeline (vLLM-Omni) ulaşılamadı; biraz sonra tekrar |
| `streaming_unavailable` | 409 | Ses API'si: `stream: true` istendi ama bu kurulumda akışlı TTS yok (TTS modeli vLLM-Omni değil; yerel); akışsız iste (ADR-089 ek 4) |
| `lexicon_entry_exists` | 409 | Ses sözlüğü: aynı tür ve yazılış zaten var (büyük / küçük harf fark etmez; SES S3) |
| `lexicon_limit_reached` | 409 | Ses sözlüğü: `voice_lexicon_entries_per_tenant` dolu (SES S3) |
| `voice_exists` | 409 | Ses kütüphanesi: kurumda aynı adlı ses var (SES S4a) |
| `voice_limit_reached` | 409 | Ses kütüphanesi: `voice_profiles_per_tenant` dolu (geri çekilen sayılmaz) |
| `invalid_voice_state` | 409 | Ses kütüphanesi: işlem sesin durumuna uygun değil ya da durum bu arada değişti (ör. onaylı ses silinmez, önce geri çekilir) |
| `four_eyes_required` | 409 | Ses kütüphanesi: sesi oluşturan yönetici onaylayamaz; başka bir owner/admin onaylar |
| `voice_unavailable` | 409 | Seslendirme: kurum sesi onay bekliyor, askıda ya da geri çekildi; örnek kaydı yoksa da |
| `call_outcome_not_found` | 404 | Görüşme sonucu (GS, ADR-100): görüşme ya da sonucu yok, başka kurumun, şemasız, kayıt koşulu tutmadı, analiz kapalı ya da başarısız, saklama süresi doldu (ayrım verilmez) |
| `analysis_pending` | 409 | Görüşme sonucu (GS): şemalı görüşmenin analizi henüz bitmedi; sonra yeniden dene |
| `voice_not_allowed` | 403 | Sesli görüşme (asistan bileti): asistanın sesi (kurum sesi) kişinin gruplarına açık değil (YT3 K9); görüşme sesine düşülmez. Genel sohbet biletinde dönmez: kullanılamayan ses görüşme sesine (Duru) düşer (GSS) |
| `voice_engine_unavailable` | 502 | TTS modelinin ses kayıt defterine (vLLM-Omni) ulaşılamadı |
| `watermark_disabled` | 503 | Ses filigran servisi bu kurulumda tanımlı değil (`WATERMARK_URL`); ses filigransız verilmez (SES S4b) |
| `watermark_unavailable` | 502 | Ses filigran servisine ulaşılamadı; ses filigransız verilmez (SES S4b) |
| `design_limit` | 429 | Ses tasarlama: kurumun saatlik aday sınırı (`voice_design_candidates_per_hour`) dolu |
| `voice_channel_off` | 409 | Sesli dene (SES S6): asistanda ses kanalı kapalı; sihirbazın Yetenekler adımından açılır. Genel sohbet hedefinde (GSA) sesli görüşme kapalı; Ayarlar › Asistanlar › Genel asistan'dan açılır |
| `batch_limit` | 409 | Toplu iş (SES S5): kurumda bitmemiş iş sınırı (`voice_batches_per_tenant`) dolu |
| `batch_file_limit` | 409 | Toplu iş: kayıt sınırı (`voice_batch_files_max`) dolu |
| `invalid_batch_state` | 409 | Toplu iş bu işlem için uygun durumda değil (ör. başlamış işe kayıt eklemek, işlenen işi silmek) |
| `batch_item_error` · `batch_item_unavailable` · `batch_audio_missing` | — | Toplu iş kaydının hata kodu (yanıt değil, `BatchItem.error_code`): beklenmeyen hata · ses hizmeti denemelere rağmen yanıt vermedi · kayıt dosyası depoda yok |
| `batch_key_invalid` | 403 | Toplu işin şifreli anahtarı çözülemedi ya da başka kuruma ait (iş durur) |
| `call_key_invalid` | 403 | Sesli görüşme analizi (S6b): görüşmenin şifreli çağrı anahtarı çözülemedi ya da başka kuruma ait (analiz başarısız; portalda analiz hatası olarak görünür) |
| `call_analysis_error` · `call_analysis_unavailable` | — | Sesli görüşme analizinin hata kodu (yanıt değil, `analysis_error`): beklenmeyen hata · model denemelere rağmen yanıt vermedi |
| `chat_model_not_allowed` | 403 | Model geçidi anahtarın bu modele erişimini reddetti (LiteLLM 401 / 403): asistan koşusu, toplu analiz (SES S5; kurumun `strong` modeline erişimi yok). İptal edilmiş ya da engellenmiş anahtar da bu kodu verebilir |
| `invalid_model_output` | 502 | Toplu analiz: model JSON şemasına uymayan yanıt verdi (kayıt "analiz başarısız") |
| `unreadable_audio` | 422 | Filigran okuması: ses dosyası çözülemedi (WAV, FLAC, MP3, OGG) |
| `consent_link_invalid` | 404 | Rıza sayfası: bağlantı yok, süresi dolmuş, kullanılmış ya da deneme hakkı bitmiş (ayrım verilmez) |
| `phrase_not_verified` | 409 | Rıza sayfası: doğrulama cümlesi okunup doğrulanmadan örnek kayıt gönderildi |
| `voice_sample_invalid` | 422 | Rıza sayfası: kayıt WAV değil ya da süresi `voice_sample_min_seconds`–`voice_sample_max_seconds` dışında |
| `voice_model_not_allowed` | 403 | Ses API'si: kurumun takımında ses modelinin izni yok (`make models-sync`; ADR-088) |
| `unsupported_document_type` | 415 | Desteklenmeyen tür veya uzantı/içerik uyuşmuyor |
| `document_conflict` | 409 | Aynı ada eşzamanlı yükleme / doküman bu sırada değişti; tekrar dene |
| `storage_unavailable` | 502 | Nesne deposuna (RustFS) ulaşılamıyor |
| `image_input_not_allowed` | 403 | Kurumun sohbette resim anahtarı (`image_input_allowed`) kapalı: resim yüklenmez, gönderilmez, modele hiçbir yoldan gitmez (GR, K4) |
| `image_input_unsupported` | 422 | Resim girdisi kabul etmeyen model: hedef modelin görmesi yok ya da kurulumda görme modeli yok (portal yüklemesi, `POST /v1/chat/completions` düz model ve asistan yolu; GR) |
| `image_store_disabled` | 503 | Sohbet resmi deposu bu kurulumda tanımlı değil (`IMAGES_STORE_SECRET`); depoya ulaşılamazsa `storage_unavailable` (GR) |
| `search_unavailable` | 502 | rag-service veya gömme modeli yanıt vermiyor |
| `assistant_unavailable` | 502 | agent-service veya model yanıt vermiyor |
| `agent_busy` | 429 | Kiracının eşzamanlı ajan sınırı (`agent_concurrency`) dolu ve sırada bekleme süresi doldu (ADR-087); biraz sonra tekrar |
| `four_eyes_waiting` | 409 | İkinci onay isteyen işlem (kurum kuralı `second`, KK-B) başka bir yönetici onaylamadan çalıştırılamaz |
| `four_eyes_no_edit` | 422 | İkinci onay isteyen işlem düzenlenemez; reddedip asistandan düzeltilmiş hâli istenir |
| `user_budget_exceeded` | 429 | Kişinin aylık token sınırı (`user_monthly_tokens`, KK) dolu; yeni ay başında açılır ya da kurum sahibi artırır |
| `conversation_full` | 409 | Konuşma `conversation_messages_max` iletiye ulaştı; yeni sohbet başlatılır (ADR-032) |
| `limit_not_tenant_scoped` | 400 | Kısıt yalnızca platform varsayılanı; kurum bazında değişmez (konsol, ADR-032) |
| `limit_increase_too_large` | 400 | Kurum kısıtı tek seferde iki katından fazla artırılamaz (docs/11) |
| `limit_above_model_context` | 400 | Token kısıtı modelin bağlamından büyük olamaz (ADR-032) |
| `limit_not_overridden` | 400 | Kuruma özel değer yok; varsayılana dönülecek bir şey yok |
| `limit_reason_required` | 400 | Kısıt değişikliğinde gerekçe zorunlu |
| `limit_invalid_value` | 400 | Kısıt değeri izin verilen sınırların dışında: negatif, aralık dışı, bayrakta 0 / 1 değil ya da araç sınırlarında aynı aracın sınırı toplamı geçiyor |
| `queue_unavailable` | 502 | İndeksleme kuyruğu okunamadı (yalnızca sıra bilgisi; liste yine döner). Yüklemede iş doküman satırıyla aynı transaction'da kuyruğa girer (H17); `/v1/runs` arka plan işi kuyruğa (DBOS) yazılamadı |
| `queue_disabled` | 503 | Arka plan kuyruğu bu kurulumda kapalı: toplu ses işi (`voice` kovası ya da şifreleme yok) ya da `/v1/runs` arka plan çalıştırması (kasa ya da `RUNS_KEY_SECRET` yok) |
| `call_records_disabled` | 503 | Sesli görüşme kaydı bu kurulumda kapalı (voice-agent iç ucu) |
| `validation_error` | 422 | Gövde şemaya uymuyor |
| `rate_limited` | 429 | `docs/11` hız sınırları (giriş, kayıt, davet, yükleme, arama); resim çözme kapasitesi dolu (portal resim yüklemesi, `POST /v1/chat/completions` resimli istek; GR) |
| `key_create_limit` | 429 | Günlük API anahtarı oluşturma sınırı (`key_create_per_day`); `details` sınır değerini taşır |
| `assistant_access_removed` | 403 | Asistan gruba kısıtlı ve kullanıcı o gruplarda değil (AY): eski sohbet okunur, yeni ileti gönderilemez |
| `identity_unavailable` | 502 | Keycloak'a ulaşılamıyor |
| `internal_error` | 500 | Beklenmeyen hata; ayrıntı yalnızca logda, `request_id` ile bulunur (ADR-016) |
| `gateway_unavailable` | 502 | Model geçidine (LiteLLM) ulaşılamıyor, 5xx döndü ya da akış yarıda kesildi |
| `api_bridge_disabled` | 503 | REST API bağlantısı bu kurulumda kapalı (`API_BRIDGE_SECRET`, `API_BRIDGE_TOKEN` ya da `API_SECRETS_KEY` yok) |
| `api_bridge_unavailable` | 502 | API köprüsüne ulaşılamadı ya da köprü beklenmeyen hata verdi |
| `api_call_invalid` | 422 | REST aracına giden argüman şemaya uymuyor (api-bridge) |
| `api_operation_limit_reached` | 409 | Bağlantıdaki işlem sayısı sınırı (`api_operations_per_connection`) |
| `api_secret_unreadable` | 500 | Bağlantının kimlik bilgisi çözülemedi (anahtar değişti); bağlantı yeniden kaydedilir |
| `api_spec_fetch_failed` | 422 | OpenAPI adresi alınamadı (https değil, ulaşılamadı, boyut sınırı) |
| `api_spec_invalid` | 422 | OpenAPI / elle uç tanımı geçersiz |
| `api_timeout` | 504 | Bağlı REST API süre içinde yanıt vermedi (api-bridge) |
| `api_unreachable` | 502 | Bağlı REST API'ye ulaşılamadı (api-bridge) |
| `assistant_conflict` | 409 | Aynı anda aynı adla asistan oluşturuldu; tekrar dene |
| `capacity_full` | 409 | Platform kiracı kapasitesi dolu; onay kapasite açılınca yapılır (operatör) |
| `change_request_closed` | 409 | Değişiklik isteği zaten sonuçlanmış (ADR-052) |
| `change_request_exists` | 409 | Aynı hedef için bekleyen istek var |
| `change_request_stale` | 409 | Hedef istekten sonra değişti; istek geçersiz, yeniden istenir. Araç açarken: REST ucu bu arada değişti ya da silindi, liste yenilenir |
| `delegate_cycle` | 422 | Alt asistan zinciri döngü kuruyor (ADR-054) |
| `delegate_invalid` | 422 | Geçersiz alt asistan tanımı |
| `embedding_unavailable` | 502 | Gömme modeli yanıt vermedi (arama, rag-service) |
| `environment_empty` | 409 | Test ortamında sürüm yok; önce teste yayınlanır |
| `four_eyes_needs_two_admins` | 409 | Dört göz açılamaz: kurumda en az iki owner/admin yok |
| `four_eyes_self` | 403 | İsteyen kendi isteğini onaylayamaz |
| `installation_exists` | 409 | Pazaryeri (MP): bu kısa adla kurulu bir ajan var |
| `installation_limit_reached` | 429 | Pazaryeri (MP): kurumun kurulu ajan sınırı (`installations_per_tenant`) |
| `sandbox_busy` | 429 | Eşzamanlı sandbox sınırı dolu; kod çalıştırmada `sandbox_queue_wait_s` kadar beklendikten sonra |
| `browser_not_configured` | 409 | Tarayıcı açılamadı: kurumun izin verdiği alan adı yok ya da kurumun sandbox sınırı tarayıcıya küçük (en az 500 mCPU, 768 MiB; TA, ADR-078) |
| `browser_disabled` | 503 | Tarayıcı bu kurulumda kapalı (tarayıcı imajı ya da çıkış vekili yok) |
| `browser_unavailable` | 502 | Tarayıcıya ulaşılamadı; biraz sonra tekrar (TA, ADR-078) |
| `sandbox_domain_exists` | 409 | Alan adı izin listesinde zaten var |
| `sandbox_domain_invalid` | 422 | Alan adı biçimi geçersiz (ADR-053) |
| `sandbox_domain_limit_reached` | 409 | İzin listesi sınırı (`sandbox_domains_per_tenant`) |
| `sandbox_file_not_found` | 404 | Sandbox'ta dosya yok |
| `sandbox_file_too_large` | 413 | Sandbox dosya sınırı aşıldı |
| `sandbox_session_not_found` | 404 | Sandbox oturumu yok ya da süresi doldu |
| `sandbox_unavailable` | 502 | Kod çalıştırma ortamına ulaşılamadı |
| `sandbox_write_failed` | 422 | Sandbox'a dosya yazılamadı (alan dolu olabilir) |
| `tool_rule_invalid` | 422 | Araç kuralı geçersiz (ADR-049) |
| `tool_rule_limit_reached` | 409 | Araç kuralı sınırı doldu |

## rag-service (8200)

Yalnızca iç ağ: ters proxy izin listesinde yok. Her istek `X-Hisar-Service-Token` başlığı
taşır; belirteç çağıran başınadır (portal-api, agent-service, runs-worker; SG F1.4); yoksa / yanlışsa
`not_authenticated` (401). Kurum ve kullanıcı grupları **istek gövdesinden okunmaz** (SG F0): zorunlu
`X-Hisar-Caller-Key` LiteLLM'de anahtarın kendisiyle doğrulanır (takım = kurum, kurum etkin; geçersizse 401 / 403),
kurum ve gruplar (`metadata.user_groups`, biçim denetimli, en çok 20) bu anahtardan alınır.

```
POST /search
{
  "collection_ids": ["uuid"],
  "query": "fesih ihbar süresi",
  "top_k": 8
}
→
{
  "chunks": [
    {
      "content": "...",
      "document_id": "uuid",
      "filename": "cerceve-sozlesme-2024.pdf",
      "heading_path": ["Bölüm 4", "Madde 12"],
      "page_from": 14,
      "page_to": 14,
      "score": 0.0325
    }
  ]
}
```

Gruplar anahtardan (grubu olmayan anahtar = yalnızca herkese açık belgeler); portal "Arama dene" anahtarı o grup
kümesiyle basılır. Geçiş için gövdede `tenant_id` gönderilirse anahtarın kurumuyla aynı olmalı, değilse `not_found`
(404); gövdedeki `user_groups` yok sayılır. Servis hem koleksiyon ACL'ini hem parça ACL'ini uygular. `top_k` 1–50, kiracının `context_chunks` kısıtıyla tavanlanır. İsteğe bağlı
`lists` (`vector`, `turkish`, `simple`; varsayılan üçü) yalnızca ölçüm içindir (`make eval-search`).
Zorunlu `X-Hisar-Caller-Key`: sorgu gömmesi bu müşteri anahtarıyla yapılır (ADR-009; agent-service çağıranın
anahtarı, portal "Arama dene" kurumun kısa ömürlü çağrı anahtarı — M2, ADR-061). Yoksa `validation_error` (422);
sistem anahtarına düşüş yok.
Hata kodları: `not_authenticated` (401), `validation_error` (422), `embedding_unavailable` (502).

### Genel RAG API'si (M2, ADR-061)

`api.*` üzerinden, müşterinin API anahtarıyla (`Authorization: Bearer sk-…`; agent-service ile aynı doğrulama:
LiteLLM'de geçerli, takımı kurumun takımı, kurum etkin). Anahtar yalnızca **API erişimi açık ve erişim grubu olmayan**
koleksiyonları görür (portalda koleksiyon formunda "API erişimi", varsayılan kapalı); görmediği koleksiyon ve onun
dokümanı → `not_found` (404). Anahtarın grubu yoktur: arama yalnızca grupsuz parçaları döner.

```
GET    /v1/collections                         → [{id, name, description, document_count, ready_count,
                                                   failed_count, created_at, updated_at}]
POST   /v1/collections {name, description?}    → 201  (API'ye açık, grupsuz açılır)
GET    /v1/documents?collection_id=…           → [{id, collection_id, filename, mime_type, size_bytes, version,
                                                   status, error, page_count, chunk_count, queue_position,
                                                   created_at, updated_at}]
POST   /v1/documents   multipart: collection_id, file   [Idempotency-Key]
                                               → 202 {document, replaced, unchanged}  (aynı içerik → 200 unchanged)
GET    /v1/documents/{id}                      → doküman (durumu izlemek için: pending → processing → ready | failed)
DELETE /v1/documents/{id}                      → 204
POST   /v1/search {collection_ids (1–20), query (≤ 500), top_k? (1–20, varsayılan 8)}
                                               → {chunks: [{content, document_id, filename, heading_path,
                                                            page_from, page_to, score}]}
```

- Kurallar portaldakiyle aynı: tür ve imza denetimi, `document_max_bytes`, zip bombası, koleksiyon başına doküman
  sınırı, `upload_per_hour`, aynı ad yeni içerik → yeni sürüm, `Idempotency-Key` (8–200 karakter; aynı gövde ilk
  sonucu döner, farklı gövde `idempotency_key_reused`). Arama `search_per_minute` (kurum başına) ve `context_chunks`
  ile sınırlı; sorgu gömmesi anahtarın kendisiyle (harcama kuruma).
- Denetim kaydı: `actor_type=system`, `detail.by = api:<anahtar adı>`.
- Hata kodları: `not_authenticated`, `invalid_api_key` (401), `key_not_bound_to_tenant`, `tenant_not_active` (403),
  `not_found` (404), `document_too_large`, `archive_too_large` (413), `unsupported_document_type` (415),
  `validation_error`, `idempotency_key_reused` (422), `collection_limit_reached`, `document_limit_reached`,
  `document_conflict`, `idempotency_in_progress` (409), `rate_limited` (429), `embedding_unavailable`,
  `gateway_unavailable` (502).
İndeksleme rag-service'te değil: yükleme portal-api'de, işleme ingest-worker'da (1.3).

## voice-service (8400)

### Genel ses API'si (ADR-088, SES S1)

`api.*` üzerinden, müşterinin API anahtarıyla (`Authorization: Bearer sk-…`; rag-service ile aynı doğrulama). OpenAI
uyumlu: OpenAI istemcileri `base_url` değiştirilerek kullanılır. `model` alanı kabul edilir ama **yok sayılır**: model
`stt` / `tts` rolünden gelir (`infra/models.toml`), kullanılan model yanıtın `X-Hisar-Model` başlığında. Çağrı kurumun
anahtarıyla LiteLLM'e geçer: bütçe, hız sınırı (takım RPM / TPM) ve harcama (STT ses saniyesi, TTS karakter) kurumun.

```
POST /v1/audio/transcriptions   multipart: file, model?, language? (ISO 639-1), prompt? (≤ 1000, yazım ipucu),
                                response_format? (json | text | verbose_json; varsayılan json — modelin ailesine göre:
                                Whisper / vLLM srt ve vtt'yi desteklemez), temperature? (0–1),
                                timestamp_granularities[]? (segment; verbose_json her zaman segment zamanlı, kelime
                                zamanı yok)
                                → istenen biçimde (json: {"text": …})
POST /v1/audio/speech {input, voice? (varsayılan "default"), response_format? (wav | pcm | flac | mp3 | opus;
                       varsayılan wav), speed? (0.25–4.0), normalize? (varsayılan true), instructions? (≤ 500;
                       ses tarifi / üslup, modele iletilir — VoxCPM2'de etkisi denenmekte), model?,
                       stream? (varsayılan false; true yalnızca pcm — ADR-089 ek 4)}
                                → ses gövdesi (Content-Type biçime göre); stream: true → filigranlı PCM parçaları
                                  (ilk parça hemen, ~0,2 sn; sonra ~0,5 sn), kayıt akış bitince;
                                  akış kapalıysa 409 streaming_unavailable, anahtar bütçesi dolmuşsa 429
POST /v1/audio/normalize {input} → {input, spoken, changes: [{start, end, original, spoken}]}  (model çağrısı yok)
GET  /v1/audio/voices           → {voices: [{id, name, description, tags, language, type, gender}]}   # type: preset · clone (kurum sesi, id = UUID; anahtar izinliyse); tags: call_center · announcement · narration; gender: hazır seste female · male
POST /v1/audio/detect           multipart: file (WAV, FLAC, MP3, OGG)
                                → {watermarked, probability, origin, duration_ms, matches: [Synthesis]}
```

```bash
curl https://api.<alan>/v1/audio/speech -H "Authorization: Bearer $FABREON_API_KEY" \
  -H "Content-Type: application/json" -d '{"input": "Merhaba, size nasıl yardımcı olabilirim?", "voice": "default"}' \
  -o merhaba.wav
curl https://api.<alan>/v1/audio/transcriptions -H "Authorization: Bearer $FABREON_API_KEY" \
  -F file=@kayit.wav -F language=tr
```

```python
import os

from openai import OpenAI
client = OpenAI(base_url="https://api.<alan>/v1", api_key=os.environ["FABREON_API_KEY"])
client.audio.speech.create(model="tts", voice="default", input="Merhaba").write_to_file("merhaba.wav")
print(client.audio.transcriptions.create(model="stt", file=open("kayit.wav", "rb"), language="tr").text)
```

- **Türkçe okunuş** (ADR-088 eki, kendi kodumuz): `normalize` açıkken seslendirmeden önce tutar ("1.254,15 TL" →
  "bin iki yüz elli dört lira on beş kuruş"), tarih, saat, yüzde, sıra sayısı, telefon, IP ve harf harf okunan
  kısaltma (büyük harf, boşluklu: KVKK → "K V K K") okunuşa çevrilir; kesme işaretli ek okunuşa uyar ("3'te" → "üçte"). `normalize`
  ucu aynı okunuşu ve değişen parçaları (özgün metindeki yeriyle) döner: önizleme için. Kurum sözlüğü S3'te.
- **Değerler (DZ6, ADR-099):** ses kimliği, tını (`gender`), ses etiketi (`tags`) ve toplu işteki duygu (`sentiment`)
  İngilizce değerlerdir. Eski Türkçe ses kimliği `voice="varsayilan"` istekte bir sürüm `default` olarak kabul edilir
  (ANAYASA §15 madde 35); yanıtlar yalnızca yeni değeri döner. Ayrıntı: Hata biçimi › Dış sözleşme değişiklikleri.
- Kısıtlar: `stt_file_max_bytes` (25 MB; gövde okunmadan Content-Length ile), `tts_input_chars` (4000, özgün metne;
  normalize ucunda da; uzun metin parçalara bölünür). Ses kataloğu `catalog/voices/*.yaml` (S1: modelin varsayılan sesi).
- **Kurum sesleri** (S4a, ADR-088 eki): onaylı klon ses `voices` listesinde `type: clone`, `id` sesin UUID'si;
  `voice` alanına bu kimlik verilir. Sesin izinli anahtar listesi doluysa yalnızca o anahtar adları görür ve kullanır
  (diğerine `unknown_voice`). Durum her istekte okunur: askıya alınan ya da geri çekilen ses anında `voice_unavailable`
  (409).
- **Filigran** (S4b, ADR-088 eki): her seslendirmeye (API, stüdyo, önizleme) duyulmayan iz gömülür (AudioSeal; kurumun
  16 bitlik kodu). Filigran servisi tanımlı değilse ses verilmez: `watermark_disabled` (503); ulaşılamazsa
  `watermark_unavailable` (502). Her seslendirme kaydedilir
  (kim, hangi ses, kanal, karakter, süre; metin ve ses yok).
- **Bu ses bizde mi üretildi?** `detect`: `probability` sesin izli kısmının payı (≥ 0,5 → `watermarked`); `origin`
  `tenant` (kurumunuzun koduyla eşleşiyor; `matches` süresi ± %10 yakın son 10 seslendirme), `other` (başka bir
  Hisar kurumunda üretilmiş), `unknown` (iz var ama ses 2 saniyeden kısa, kod okunamadı), `none`. Dosya sınırı
  `stt_file_max_bytes`. İz kanıt değil: ağır işlenmiş seste kaybolabilir; kod 16 bit olduğundan başka kurumla çakışma
  olasılığı düşük ama sıfır değil. `Synthesis`: `{id, voice, voice_name, channel (api | studio | preview), actor,
  chars, duration_ms, created_at}`.
- TTS yanıtı sentez ve filigran bitince tek parça gelir (iz bütün sese gömülür; LiteLLM v1.103.4 ses yolunu da
  akıtmıyor; ADR-088 bilinen sınır, S6'da karar).
- Ses içeriği loglanmaz. Yerelde (Ollama) ses rolü yok: uçlar `speech_disabled` (503).
- Hata kodları: `not_authenticated`, `invalid_api_key` (401), `key_not_bound_to_tenant`, `tenant_not_active`,
  `voice_model_not_allowed` (403), `audio_too_large`, `text_too_long` (413), `validation_error`, `unknown_voice` (422),
  `budget_exceeded`, `quota_exceeded` (429), `gateway_rejected` (400), `gateway_unavailable` (502),
  `speech_disabled` (503), `speech_unavailable` (502), `model_timeout` (504), `voice_unavailable` (409),
  `voice_engine_unavailable` (502), `watermark_disabled` (503), `watermark_unavailable` (502), `unreadable_audio`
  (422; detect), `call_outcome_not_found` (404), `analysis_pending` (409) (görüşme sonucu; aşağıda).

### Toplu transkripsiyon ve analiz (SES S5)

```
POST   /v1/audio/batches {name, language? (tr | en | null: algıla; varsayılan tr), questions?[] (en çok 5),
                          night? (gece penceresinde işle)}                          → Batch (201, draft)
POST   /v1/audio/batches/{id}/files   multipart: file                             → BatchItem (201; yalnızca taslak)
POST   /v1/audio/batches/{id}/start                                               → Batch (queued | waiting_window)
GET    /v1/audio/batches                                                          → [Batch]  (bu anahtarın işleri)
GET    /v1/audio/batches/{id}                                                     → Batch + items: [BatchItem]
GET    /v1/audio/batches/{id}/items/{item}/transcript                             → verbose_json (text, segments, duration)
GET    /v1/audio/batches/{id}/results.csv                                         → CSV (UTF-8 BOM)
POST   /v1/audio/batches/{id}/cancel                                              → Batch (canceled)
DELETE /v1/audio/batches/{id}                                                     → 204 (ses, transkript, analiz silinir)
Batch = {id, name, channel (BatchChannel: api | portal), status (BatchStatus: draft | waiting_window | queued |
         running | done | failed | canceled), language, questions, night, created_by, files, done, failed, error_code,
         created_at, started_at, finished_at, not_before}
BatchItem = {id, filename, size, status (ItemStatus: pending | done | failed | canceled), error_code, duration_s, summary,
             sentiment (positive | neutral | negative), topics[], answers: [{question, answer}], truncated, processed_at}
```

- Başlatınca işin çağrıları (yazıya dökme, analiz) bu anahtarla yapılır; anahtar şifreli saklanır, iş bitince silinir.
  Anahtar iptal edilirse ya da bütçe dolarsa iş durur (`failed`, `error_code`); kayıt başına hata (ör.
  `invalid_model_output`) yalnızca o kaydı başarısız sayar — transkript yine okunur.
- Anahtar yalnızca kendi açtığı işleri görür (başkasınınki `not_found`). Gece penceresi `voice_batch_window_start` /
  `_end` (İstanbul saati); dışında başlatılan `night` işi `waiting_window`, `not_before` pencere başı.
- Kısıtlar: `stt_file_max_bytes` (dosya), `voice_batch_files_max`, `voice_batches_per_tenant`,
  `voice_batch_analysis_chars` (fazlası kesilir, `truncated`), `voice_batch_retention_days`. Toplu iş kapalı kurulumda
  `queue_disabled` (503). Konuşmacı ayrımı yok (ADR-088 eki).

Portal (`/api/voice/batches`, aynı biçim + `mine`; `created_by` portal işinde e-posta): liste, ayrıntı, transkript,
CSV kurum üyesi; oluşturma üye; kayıt ekleme, başlatma, iptal, silme işi açan ya da owner/admin (`forbidden` 403).
Portal işi kişi adına basılan 24 saatlik anahtarla (`CallKeys.batch_key`) yürür.
Portal transkripti (`GET /api/voice/batches/{id}/items/{item}/transcript`) yalnızca `{text, duration, segments: [{id,
start, end, text}]}` döner (`BatchTranscriptOut`); saklı nesnede olmayan `duration` / `segments` `null`, öteki alanlar
düşer. Dış ucun `verbose_json` biçimi değişmez.

### Görüşme sonucu (GS, ADR-100)

Sonuç şeması açık asistanın sesli görüşmelerinden analizle çıkarılan, doğrulanmış ve maskeli değerler. Yalnızca kurumun API
anahtarı kabul edilir (müşterinin portalda API anahtarları sayfasında oluşturduğu anahtar; K4, K10): anahtar kurumun
bütün görüşme sonuçlarını okur. Portalın sohbet ve iş anahtarları, gömme oturumu ve otonom görev anahtarları gibi iç
anahtarlar `forbidden` (403) alır; geçerli bir kurum belirteci eşlik etse de sonuç değişmez. Yeni sonuç webhook
olayıyla duyurulur (`voice.call.outcome_recorded`, gövdede yalnızca `call_id`; Çalıştırmalar › Webhook), değerler bu
uçlardan okunur. Onay: `docs/denetim/2026-11-27-gs-dis-sozlesme-api.md` (ekleri `-api-2.md`, `-api-3.md`).

```
GET /v1/audio/calls/{call_id}/outcome                                     → CallOutcome
GET /v1/audio/calls/outcomes?assistant&since&until&limit&cursor           → CallOutcomePage
CallOutcome = {call_id (UUID), assistant (kısa ad), assistant_version (tam sayı ≥ 1 | null), schema_name,
               created_at (ISO 8601, saat farklı),
               outcome: {<alan>: {value, status (ok | unanswered | invalid), turn (tam sayı | null), reason (metin | null)}}}
CallOutcomePage = {data: [CallOutcome], next_cursor (metin | null)}
```

- `value` alanın türünde: `integer` sayı, `choice` seçeneklerden biri, `boolean`, `text` (kurumun koruma kurallarıyla
  maskeli), `date` `YYYY-MM-DD`, `datetime` ISO 8601 (kurum saat dilimiyle), `money` JSON sayısı — para birimi yanıtta
  yok, asistan şemasındaki `currency`'dendir (sayı biçimi kalıcıdır). Alanlar asistanın görüşme anındaki yayın
  sürümünün şemasından (`assistant_version`, `schema_name`); şema sürümler arasında değişebilir.
- Durum `ok` değilse `value` ve `turn` `null`. `reason` her alanda vardır, `invalid` dışında `null`; insan okuması
  içindir, metni sözleşme değildir — makine kararı `status` ile verilir. `reason` reddedilen değeri taşımaz; yalnızca
  kuralı söyler (ör. izin verilen aralık, tarih aralığı, mesai saatleri); `text` alanında reddedilen metnin içeriği değil
  yalnızca uzunluğu ve sınırı görünür. Metin değişebilir; reddedilen değerin `reason`'da görünmemesi değişmez. `turn`
  görüşme dökümündeki tur numarasıdır (0'dan, görüşme detayındaki döküm ve kontrol listesi `turn`'üyle aynı taban).
- Liste eskiden yeniye (`created_at`, eşitlikte `call_id`). `since` dahil, `until` hariç; ikisi de saat dilimli ISO 8601
  (saat dilimsiz değer 422, kurum ya da UTC varsayılmaz); `since > until` 422, `since == until` boş liste. `assistant`
  kısa adla süzer. `limit` 1–`voice_outcomes_page_max` (varsayılan 50 ya da tavan küçükse tavan); dışında 422.
- `next_cursor` her yanıtta vardır: sonraki sayfa varsa opak imleç, yoksa `null` (sonda boş sayfa dönmez). İmleç
  yalnızca konumu taşır; `assistant` / `since` / `until` her istekte yeniden verilir, `limit` sayfalar arasında
  değişebilir. Liste değişiklik akışı değildir: yeni sonuçların duyurusu webhook'tur; listeyle takip eden istemci son
  gördüğü `created_at`'i `since` verir ve `call_id` ile tekilleştirir (işlem sırası yüzünden geç görünen satır olabilir).
- Denetim kaydı: her okuma `voice.call_outcome_read` · `voice.call_outcomes_listed` (ayrıntıda anahtar takma adı ve
  sayı; değer, `reason` ve süzgeç değeri yok).
- Hata kodları: `not_authenticated`, `invalid_api_key` (401), `key_not_bound_to_tenant`, `tenant_not_active` (403),
  `forbidden` (403 — kurum API anahtarı değil: portal, gömme ya da görev anahtarı; kurum belirtecine ve girdiye
  bakılmadan), `call_outcome_not_found` (404 — görüşme yok, başka kurumun, şemasız, kayıt koşulu tutmadı, analiz kurumda kapalı ya da
  başarısız, sonuç saklama süresi `voice_call_outcome_retention_days` dolup silindi; ayrım verilmez, aynı mesaj, kesin:
  yeniden analiz yok; `call_id` UUID değilse 404 değil 422 `validation_error`), `analysis_pending` (409 — görüşme anında şeması açıktı, analizi henüz bitmedi; sonra yeniden
  dene, istemci kendi zaman aşımını koyar), `validation_error` (422 — bozuk `call_id` biçimi, bozuk `cursor`, aralık
  dışı `limit`, bozuk ya da saat dilimsiz tarih, `since > until`). Sıra: kimlik (401) → anahtar türü (403) → girdi
  (422) → sonuç (404 / 409).

Örnekler (sorgu dizgisinde `+` kodlanmazsa boşluk olur ve 422 döner — `%2B` yazın):

```bash
curl -s "https://api.<alan>/v1/audio/calls/outcomes?assistant=memnuniyet-anketi&since=2026-11-01T00:00:00%2B03:00" \
  -H "Authorization: Bearer $FABREON_API_KEY"
curl -s "https://api.<alan>/v1/audio/calls/outcomes?assistant=memnuniyet-anketi&since=2026-11-01T00:00:00%2B03:00&cursor=<next_cursor>" \
  -H "Authorization: Bearer $FABREON_API_KEY"
curl -s https://api.<alan>/v1/audio/calls/<call_id>/outcome -H "Authorization: Bearer $FABREON_API_KEY"
```

### Portal: ses kütüphanesi ve rıza sayfası (SES S4a)

```
GET    /api/voice/library                 → [VoiceProfile]   (üye: yalnızca kullanabildiği sesler; diğerine 404)
POST   /api/voice/library {name, owner_name, description?, allowed_keys?[]} → VoiceProfile   (owner/admin)
GET    /api/voice/library/{id}            → VoiceProfile
PUT    /api/voice/library/{id} {…}        → VoiceProfile   (owner/admin; geri çekilmiş ses değişmez)
PUT    /api/voice/library/{id}/access {allowed_groups[]} → VoiceProfile   (owner/admin; YT3 K9; denetim voice.access)
POST   /api/voice/library/{id}/invite     → {token, expires_at}   (owner/admin; sır bir kez; önceki bağlantı geçersiz)
POST   /api/voice/library/{id}/approve | suspend | resume | revoke → VoiceProfile   (owner/admin; onay: oluşturan değil)
DELETE /api/voice/library/{id}            → 204   (taslak, rıza bekleyen ya da geri çekilmiş)
POST   /api/voice/library/{id}/preview {input ≤ 400} → audio/wav   (owner/admin; onay bekleyen ses de)
VoiceProfile = {id, name, description, owner_name, status, allowed_keys, allowed_groups, requested_by, approved_by,
                sample_seconds, created_at, updated_at, approved_at, revoked_at,
                consent: {status, expires_at, score, decided_at}?}
# Kullanır kuralı (YT3 K9, `may_use_voice`): allowed_groups boşsa voice.use taşıyan herkes; doluysa grubu (alt gruplar
# dahil) kesişen kişi ya da yönetici (content.view_all / voice.library.manage). API anahtarı: grupsuz seste
# allowed_keys (boş = hepsi); gruplu seste yalnızca adı allowed_keys'te açıkça yazılıysa. Sesler listesi, seslendirme
# ve sesli görüşme bileti (asistanın sesi açık değilse voice_not_allowed 403; görüşme sesine düşülmez) aynı kuraldan.
# Genel sohbet bileti (GSS): kurumun seçtiği ses kurum düzeyinde uygun (onaylı, grupsuz) ve kişinin listesindeyse o,
# değilse herkes için görüşme sesi (Duru); 403 yok.

# Girişsiz (ses sahibi); sır başlıkta: X-Voice-Consent: <token>  (portal sayfası /voice-consent#<token>)
GET    /api/voice/consent                 → {tenant_name, voice_name, owner_name, consent_text, consent_version,
                                             phrase, status (pending | verified), expires_at, sample_min_seconds,
                                             sample_max_seconds, attempts_left}
POST   /api/voice/consent/phrase  multipart: file (WAV) → {passed, score, heard, attempts_left}
POST   /api/voice/consent/sample  multipart: file (WAV) → 204   (rıza + örnek; ses onay bekliyor)
POST   /api/voice/consent/decline         → 204
```

Geçersiz, süresi dolmuş, kullanılmış ya da deneme hakkı bitmiş bağlantı aynı yanıtı alır (`consent_link_invalid`
404). Kayıtlar 4 MB'ı geçemez (tarayıcı 16 kHz tek kanal WAV'a çevirir).

### Portal: ses tasarlama (SES)

```
POST /api/voice/design/candidates {count? (1–5, varsayılan 3), prompt? (≤ 300, deneysel ses tarifi)}
                                                               → [{id, seconds}]   (owner/admin)
GET  /api/voice/design/candidates/{id}/audio                   → audio/wav (aday 1 saat geçerli)
POST /api/voice/design {candidate_id, name, gender (female | male), description?, allowed_keys?[]}
                                                               → VoiceProfile (201; kind designed, approval_pending)
```

Model rastgele yapay ses üretir. `prompt` deneyseldir: modele `instructions` olarak gider; VoxCPM2 vLLM-Omni üzerinden
tarifi şu an uygulamıyor (sunucu denemesi), sonuç dinlenerek seçilir. Aday kurumun kısa
ömürlü portal anahtarıyla seslendirilir (filigran ve kayıt aynen). Seçilen ses kurum sesi olur; rıza adımı yok, başka
bir yönetici onaylar (`/api/voice/library/{id}/approve`). Sınır `voice_design_candidates_per_hour` (`design_limit` 429).
`VoiceProfile`'a `kind` (clone · designed) ve `gender` eklendi.

### Portal: sesi dinle (GSS)

```
POST /api/voice/voices/{voice_id}/preview   (gövdesiz; voice_id ≤ 40: hazır ses adı ya da kurum sesi UUID'si)
                                            → audio/wav   (voice.use; Cache-Control: private, no-store)
```

Genel sohbet ses seçicisindeki "Dinle". Metin istekten gelmez: hazır seste katalogdaki örnek kayıt döner (model
çağrısı, filigran ve seslendirme kaydı yok; değer yalnız açılışta yüklenen katalogda aranır, dosya yoluna girmez);
kurum sesinde sunucudaki sabit cümle mevcut seslendirme yolundan (filigranlı, seslendirme kaydı kanal `preview`,
kişiyle; kurumun ses kullanımına sayılır) seslendirilir, sesin kaynak örneği hiçbir durumda dönmez. Kurum sesinde
yalnız onaylı ve kişinin kullanabildiği ses (`may_use_voice`); onay bekleyen sesin önizlemesi yalnız
`/api/voice/library/{id}/preview`'da. Kişi başına saatlik sınır `voice_previews_per_hour` (kova kurum + kişi; sayaç
seslendirmeden önce, başarısız istek ve hazır ses örneği de sayılır).
Hatalar: `forbidden` (403 — `voice.use` yok), `unknown_voice` (422 — örneksiz hazır ses `default`, katalogda olmayan
ad, var olmayan, başka kurumun, kişiye kapalı (gruplu), taslak ya da rıza bekleyen kurum sesi; ayrım verilmez, aynı
gövde), `validation_error` (422 — `voice_id` 40 karakteri aşıyor), `voice_unavailable` (409 — sese erişebilen kişiye:
onay bekleyen, askıda, geri çekilmiş), `rate_limited` (429 — saatlik dinleme sınırı), `budget_exceeded` (429 —
harcama bütçesi doldu), `speech_disabled` (503 — seslendirme rolü yok ya da kurulumda modelin kayıt defteri yok; ikinci
durumda hazır ses örneği yine döner), `watermark_disabled` (503 — filigran servisi tanımlı değil),
`watermark_unavailable` (502 — filigran servisine ulaşılamadı). Bütçe ve filigran kodları yalnız kurum sesinde;
model geçidinin öteki kodları seslendirmeyle (`/v1/audio/speech`) aynı. Ses, metin ve bayt boyutu loga ya da metriğe girmez.

### Portal: sesli dene (SES S6, ADR-089)

```
POST /api/voice/agent/sessions {assistant_id} | {general: true}
     → {token, path: "/voice-agent/ws", sample_rate_in: 16000, sample_rate_out: 48000}
WS   /voice-agent/ws?t=<token>     (portal ana makinesinde; Traefik → voice-agent; Pipecat protobuf çerçeveleri)
```

Hedef tam biri: `assistant_id` ya da `general: true`; ikisi birden, hiçbiri ya da `general: false` 422
`validation_error`. İzin `voice.use` (403 `forbidden`).
Asistan hedefi: erişebildiği (yoksa 404 `assistant_not_found`), ses kanalı açık (`voice_channel_off` 409) ve
yayınlanmış (`assistant_not_published` 409) asistanda.
Genel hedef (GSA): kurumun genel asistanı; ret sırası sohbet izni (403 `forbidden`) → genel asistan kurumda kapalı
(403 `general_assistant_disabled`) → genel sohbette sesli görüşme kapalı (409 `voice_channel_off`; Ayarlar ›
Asistanlar › Genel asistan, varsayılan kapalı) → kurum hazır değil (403 `tenant_not_active`); ret dallarında anahtar
basılmaz, bilet yazılmaz. Bilette `assistant` genel asistanın kısa adı, sürüm ve sonuç şeması yok. Ses (GSS) kurumun
genel asistan ayarından (`voice`, boşsa görüşme sesi Duru), istekten gelmez: bilet anında genel sohbete uygun değilse
(silinmiş, onaysız, askıda, geri çekilmiş, sonradan gruba kısıtlanmış, kurulumda seslendirilemez) ya da kişinin ses
listesinde yoksa herkes için Duru (403 yok); sunucu kaydına içeriksiz `voice.general_voice_fallback` satırı (kurum,
ses kimliği, sabit neden). Asistan ve telefon biletinde örneksiz hazır ses (`default`, istek başına başka konuşmacı)
görüşmede Duru ile konuşur; tanımdaki değer değişmez, öteki sesler aynen (403 / 409 dalları aynı). Genel hedefte görüşmenin en uzun süresi varsayılan ses
kanalının 10 dakikası ile `voice_call_max_minutes`'ın küçüğüdür (kurum değeri 10 dakikayı aşsa da 10 dakika).
Bilet tek kullanımlık, 60 sn; içinde taze kısa ömürlü portal anahtarı (tarayıcıya gitmez). Görüşmenin en uzun süresi
asistan ayarı ile `voice_call_max_minutes`'ın küçüğü. WebSocket kapanış kodları: 4401 bilet geçersiz / kullanılmış ·
4429 kurumun eşzamanlı görüşme sınırı (`voice_calls_concurrent_per_tenant`) dolu · 4503 servis dolu. Görüşme
sessizlikte (`silence_s`), süre dolunca ya da istemci ayrılınca biter.
Kurumda konuşmacı doğrulama açıksa (`voice_speaker_check`) kullanıcıdan başka sesin parçası yazıya dökülmez ve botu
kesmez (ADR-089 ek 6); ayarlar biletle voice-agent'a gider, yanıt şeması değişmez.
Koşu olayları RTVI sunucu mesajıyla (`server-message`, `data.type: "hisar-run"`): `{event: "start"}` her cevabın
başında, `{event: "step", step}` biten araç adımı (agent-service `hisar` adımı), `{event: "done", reply: {answer,
sources, steps, not_found?, files?, usage?}}` cevabın sonu (adım çıktısı ≤ 4000 karakter, bağlam ve özet gitmez),
`{event: "failed", code}`. İçerik aynı kişinin yazı modunda gördüğüyle aynı; Playground çalışma paneli kullanır.

İç uç (voice-service, Traefik'ten açılmaz): `POST /internal/voice/calls` (görüşmenin anahtarıyla → 204). Gövde:
`{call_id?, assistant, duration_s, turns, stt|llm|tts: {avg_ms, max_ms, total_ms, count} (tts: ortalama / en yüksek her cevabın ilk sesine kadar, total_ms bütün seslendirmeler), end_reason, errors, talk: {user_s, bot_s},
interruptions, latency: {avg_ms, p95_ms} (Pipecat `USER_SILENCE` kırılımının ölçtüğü aralık `total_secs`; karşılama ve araya girilen tur girmez — GA), latency_parts: {parça: ms}, transcript: [{role, text, at_ms, interrupted}],
checklist: [madde], outcome?: {sonuç şeması}, assistant_version?: sayı, channel?: browser | phone}` — `latency_parts`: kullanıcı susunca ilk sese kadar geçen sürenin parçaları, cevap başına
ortalama (Pipecat `UserBotLatencyObserver`; bilinen parçalar `endpointing_wait`, `transcription`, `turn_detection`,
`llm_inference`, `sentence_aggregation`, `speech_synthesis`, `output_transport`, `pipeline`; bilinmeyen parça `pipeline`'a eklenir, böylece parçaların toplamı `latency.avg_ms` ile aynı cevaplardan) —
turlar `voice_call_turns_max` / `voice_call_transcript_chars` ile kırpılır; analiz açıksa iş aynı transaction'da
`voice.call` kuyruğuna (S6b).

- Araç öncesi söz (AHD): model araçtan önce konuştuysa söz araç çalışırken okunur; `transcript`'te ayrı asistan turu,
  `tts` ortalamasında ayrı örnektir. `turns` ve `llm` cevap başına bir kalır.
- `call_id?` (CY2): voice-agent'ın görüşme başında ürettiği UUID; bağlantı kopunca yinelenen istek aynısını yollar.
  Kurumda o kimlikle kayıt varsa istek yine 204 döner, ikinci satır, tur ya da analiz işi yazılmaz. Alan yoksa sunucu
  üretir (eski voice-agent); UUID değilse `validation_error` (422).
- `channel` (TEL, ADR-106): görüşmenin geldiği yol; yoksa `browser` (tarayıcı yolu göndermez), bilinmeyen değer
  `validation_error` (422).
- `outcome`, `assistant_version` (GS, ADR-100): portalın bilete koyduğu yayın sürümünün sonuç şeması (yalnızca açıksa)
  ve sürüm; voice-agent aynen geçirir. Şema geçersiz ya da kapalıysa görüşme yine kaydedilir, sonuç çıkarılmaz
  (içeriksiz uyarı `voice.call_outcome_schema_invalid`).

**Telefon yolu (TEL, ADR-106; iç, Traefik'te yok):**

```
WS   /voice-agent/sip?number=<dahili>   (yalnızca `sip` iç ağında Asterisk'ten; chan_websocket: JSON denetim + slin16)
POST /voice/agent/phone-sessions {number}   (portal-api iç ucu; yalnızca voice-agent servis belirteci)
     → tarayıcı biletinin alanları + channel: "phone"   (kişisiz kısa ömürlü anahtar yalnızca gövdede)
```

- `phone-sessions`: yalnızca `x-hisar-service-token` (voice-agent); çerez ve oturum okunmaz, bu yüzden CSRF muaf.
  Belirteçsiz ya da yanlış belirteç 401 `not_authenticated`. Sıra: numara (eşsiz, kapalı ya da başka biçim 404
  `not_found`; başka kurumda var olduğu sızmaz) → kurumun dakikalık sınırı (`agent_calls_per_minute`, 429
  `rate_limited`) → kurum etkin (403 `tenant_not_active`) → asistan (silinmiş 404 `not_found`; arşivde 409
  `assistant_archived`; yayında değil 409 `assistant_not_published`; ses kanalı kapalı 409 `voice_channel_off`) →
  gruba kısıtlı asistan ya da ses 403 `forbidden`. Ret dallarında anahtar basılmaz; anahtar ve numara loglanmaz.

- Kimlik: Basic (`TELEPHONY_WS_USER`, parola kasadan `TELEPHONY_WS_PASSWORD`); kullanıcı ve parola birlikte sabit
  süreli karşılaştırılır. Parola yapılandırılmamışsa her bağlantı reddedilir. `number` yalnızca rakam, 3–15 hane, ilk
  hane 1–9. İkisi de `accept()`'ten önce: red el sıkışmayı kurmaz (HTTP 403).
- Kabulden sonra bilet portal-api'den (`POST /voice/agent/phone-sessions`, servis belirteci); ret 4401 (`rate_limited`
  4429), süreç dolu 4503, kurumun eşzamanlı görüşme sınırı (tarayıcıyla ortak) 4429.
- Kareler: Asterisk'ten `MEDIA_START` (yalnızca `format`, `optimal_frame_size`, `ptime` okunur; kanal adı ve kanal
  değişkenleri okunmaz, loglanmaz), `MEDIA_XOFF` / `MEDIA_XON` (ses gönderimi bekler / sürer), ikili slin16 (16 kHz,
  20 ms = 640 bayt). voice-agent'tan ikili slin16, araya girmede `{"command": "FLUSH_MEDIA"}`, bitişte
  `{"command": "HANGUP"}`. Karşılama bağlantıda; RTVI ve koşu olayları yok. Kayıt `channel: phone`.

### Portal: Analitik › Sesli görüşmeler (SES S6b, ADR-089 ek 3)

```
GET /api/voice/calls?start&end&assistant&end_reason&sentiment&errors=true&check&check_result&limit=50(1–200)&offset
    → {items: [Call], total, retention_days}
GET /api/voice/calls/summary?start&end&assistant&check&check_result
    → {start, end, calls, avg_duration_s, avg_turns, error_rate, errors_by_stage {stt, llm, tts, other},
       avg_stt_ms, avg_llm_ms, avg_tts_ms, avg_latency_ms, avg_interruptions, talk_user_pct, talk_bot_pct,
       silence_pct, avg_quality, analyzed, end_reasons, sentiments, topics [[konu, sayı]] (en çok 10),
       checks [{item, met, failed, not_applicable}], daily [{day, calls, errored, left}],
       funnel {started, user_spoke, answered, clean, positive}, latency_pct {stt|llm|tts|total: {p50_ms, p95_ms}},
       weekly [{week (pazartesi), positive, neutral, negative}], avg_totals {stt|llm|tts: görüşme başına ortalama toplam ms},
       retention_days}
GET /api/voice/calls/{id}
    → Call + {stt|llm|tts: {avg_ms, max_ms, total_ms (görüşme boyunca; eski görüşmede null)}, user_talk_s, bot_talk_s, latency_p95_ms, summary, topics, reason,
              checklist [{item, result, evidence, turn}], analysis_error, purged, transcript [{seq, role, text,
              at_ms, interrupted}], latency_parts {parça: cevap başına ortalama ms} | null (eski görüşme),
              outcome {schema_name, assistant_version, created_at, fields: {alan: {value, status, turn, reason}}} | null}
GET /api/voice/calls/outcomes.csv?assistant&start&end                → text/csv (görüşme sonucu, GS)
Call = {id, assistant (kısa ad), actor (e-posta), created_at, duration_s, turns, end_reason, errors, interruptions,
        latency_avg_ms, analysis_status, sentiment, quality_score, channel (browser | phone; TEL)}
```

- **Görüşme sonucu (GS, ADR-100):** ayrıntıdaki `outcome` dış okumayla aynı alan şeklidir (docs/03 › Görüşme sonucu);
  yok / şemasız / kayıt koşulu tutmadı / süresi doldu → `null`. CSV (`VOICE_CALLS_VIEW`): `assistant` zorunlu (yoksa 422),
  dönem listeyle aynı kural (en çok 366 gün, varsayılan son 30), gün süzgeci görüşme tarihi (kurum saat dilimi). Sütunlar
  `call_id`, `tarih` (görüşme tarihi, kurumun saat diliminde `YYYY-AA-GG SS:DD`), `asistan_surumu`, sonra her alan için
  değer ve `<alan>_durum`; alanlar dönemin şema sürümlerinin
  birleşimi (en yeni sürümün sırası, eskide olup yenide olmayan sona). Biçim portalın tek CSV biçimi: `;`, CRLF, UTF-8
  BOM, sayı kaçışsız ve ondalık virgül (tam sayı değerli ondalık tam sayı yazılır), evet / hayır `evet` / `hayir`, formül başlangıçlı metin `'` önekli ve tırnaklı.
  Satırlar parça parça yazılır; akış sürerken yeni gelen sonuç sonda görünebilir ya da dışarıda kalabilir. Dışa aktarım
  akıştan önce denetim kaydı yazar (`voice.call_outcomes_exported`: kim, asistan, dönem; değer yok).

Yalnızca owner / admin (üye 403); başka kurumun görüşmesi 404. Tarih aralığı en çok 366 gün (varsayılan son 30 gün,
günler Europe/Istanbul). Ayrıntıyı açmak denetim kaydı yazar (`voice.call_viewed`). Saklama süresi dolan görüşmede
`purged: true`, transkript ve analiz metni boş. `check` (+ `check_result`: met · not_met · not_applicable) kontrol maddesine
göre süzer (liste ve özet).

### Portal: ses doğrulama ve kullanım geçmişi (SES S4b)

```
POST /api/voice/detect  multipart: file (WAV, FLAC, MP3, OGG) → {watermarked, probability, origin, duration_ms,
                                                                  matches: [Synthesis]}   (üye)
GET  /api/voice/library/{id}/usage?limit=50 (1–200) → [Synthesis]   (owner/admin; yeniden eskiye)
Synthesis = {id, voice, voice_name, channel (api | studio | preview), actor, chars, duration_ms, created_at}
```

Kurallar genel API'deki `/v1/audio/detect` ile aynı. Portalda `actor` portal kullanıcısıysa e-postası (bulunamazsa
kimliği), API anahtarıysa anahtarın adı. Stüdyo ve önizleme seslendirmeleri de filigranlı ve kayıtlı.

## guard-service (8500)

### Koruma API'si (KS, ADR-104)

`api.*` üzerinden, kurumun API anahtarıyla (`Authorization: Bearer sk-…`; portal / gömme / görev anahtarı
`forbidden`; rag-service ile aynı doğrulama: LiteLLM'de geçerli, takımı kurumun takımı, kurum etkin). Sıra: kimlik
(401) → anahtar türü (403) → girdi (422) → sonuç (404 / 429). Kurum anahtardan okunur: bilinmeyen alanlar yok sayılır;
gövdedeki kurum alanı etkisizdir. Portaldaki Dene ve model geçidindeki koruma aynı motoru kullanır: kurumun
profili ve kapatılamaz tabanı (KVKK varlıkları, kelime / kalıp kuralları, anlamsal kategoriler, yasak konular).
Kurum anahtarı ("Korumayı tamamen kapat", ADR-104 Ek 6; portal `PUT /guardrails/protection`) kapalıyken sohbet
uçları (`/v1/chat/completions`, Agent Protocol, `/v1/runs`, gömülü sohbet, ses) geçitte denetimsiz geçer; bu bölümdeki
dış koruma API'si ve Dene anahtara bakmaz, profil ve tabanla çalışmaya devam eder (TL K5).

```
POST /v1/guard/check {input (1–guard_check_max_chars), side? (input | output; varsayılan input),
                      profile? (profil kimliği ya da adı; yoksa kurum varsayılanı)}
→ {safe, action (allow | flag | redirect | mask | block), mode (monitor | enforce), unchecked,
   categories: [{category, detected, action (off | flag | block)}],
   entities: [{label, count, action (mask | block)}],
   rules: [{label, kind (keyword | pattern), count, action (mask | block)}],
   topics: [{id, label, detected, action (off | flag | redirect | block)}],
   masked_text, refusal}

POST /v1/moderations {input: str | [str] (1–32 öğe), model? (kabul edilir, yok sayılır)}
→ {id: "modr-…", model: "hisar-guard",
   results: [{flagged, categories: {<OpenAI kategorisi>: bool}, category_scores: {<OpenAI kategorisi>: 0.0 | 1.0}}]}
```

- **`action`** uygulanan karardır (`Verdict`): engel > maske > yönlendirme > işaret > geçir. İzle kipindeki profilde
  yalnızca taban uygulanır; profilin kendi kuralları sayılır ama uygulanmaz (`action` çoğunlukla `allow`; profilin
  yönlendirme konusu yakalansa da `action` `redirect` olmaz, `topics[].action` yine `redirect` ve `safe` `false`).
- **`redirect`** (KYR, ADR-104 Ek 6): kurumun profildeki yasak konusuna "Yönlendir" eylemi verdiği konu yakalandı.
  Metin engellenmez; model geçidinde o cevap için asistana kurumun talimatı sistem talimatı olarak eklenir. Yalnızca
  profil konusunda ve girdi tarafında (`side: input`) olur: `topics[].action` `redirect` taşıyabilir,
  `categories[].action` hiçbir zaman `redirect` olmaz, taban konusu da olmaz; `side: output` denetiminde yönlendirme
  yoktur. Kurumun talimat metni dış yanıtta dönmez; API yalnızca kararı bildirir. Aynı metinde engel de varsa engel
  kazanır (`action: block`).
- **`safe`** kipten bağımsızdır: bir kategori ya da konu tespit edildiyse (yönlendirilen konu dahil) veya bir engel
  kuralı eşleştiyse (izle kipinde "uygulansaydı engellenirdi" dahil) `false`. Maske tek başına `safe`'i düşürmez;
  maskeli metin `masked_text`'tedir. Engellenen metinde `masked_text` `null`.
- **`categories` / `topics`** yalnızca o tarafta açık olan (profil ∪ taban, `off` olmayan) kategori ve konuları
  listeler; `action` gözlenen kuraldır (taban ∪ profil). Kapalı kategori denetlenmez ve listede yoktur.
- **`entities` / `rules`** eşleşen KVKK varlıkları ve kurumun özel kurallarıdır; `label` kuralın etiketidir, kural
  değeri ve eşleşen metin dönmez.
- **`unchecked`**: anlam katmanı yapılamadı (koruma modeli kapalı, erişilemez, zaman aşımı ya da kurum bütçesi / hız
  sınırı dolu); kural katmanı uygulanmıştır, istek geçer.
- **`refusal`** kurumun ret metni; yalnızca `action = block` olduğunda döner ve tarafa göredir (KYR): `side: input`'ta
  profilin "Mesaj engellendiğinde" metni, `side: output`'ta "Cevap engellendiğinde" metni (boşsa mesaj metni). Metin
  yazılmamışsa `null`. Aynı metin sohbet uçlarının `content_blocked` hatasında `message` olarak da gelir (aşağıda Hata
  biçimi ve agent-service).
- **`/v1/moderations`** kurumun varsayılan profiliyle, girdi tarafında denetler; her öğe ayrı bir denetimdir. Ya hep
  ya hiç: bir öğe `guard_check_max_chars`'ı aşarsa hiçbiri denetlenmez ve sayılmaz (`guard_text_too_long` 422).
  Yalnızca metin girdisi: OpenAI'nin çok kipli girdisi (`[{"type": "image_url", …}]`) `validation_error` 422.
  Kategori eşlemesi: `insult` → `harassment`; `threat` → `harassment/threatening` ve `violence`; `hate` → `hate`;
  `self_harm` → `self-harm`; `sexual` → `sexual`. Diğer OpenAI kategorileri her zaman `false`. Yargıç ikili karar
  verdiği için puan 1.0 ya da 0.0'dır. `flagged`, `/v1/guard/check`'teki `safe`'in tersidir (profilin kategorisi,
  konusu ya da engel kuralı; `prompt_attack` ve `special_category` de `flagged` yapar ama OpenAI anahtarına eşlenmez).
  Yönlendirme konusu yakalanan öğe de `flagged: true`'dur (KYR; konu OpenAI anahtarına eşlenmez).
- Anlamsal denetimin yargıç çağrısı kurumun takımındaki kısa ömürlü anahtarla yapılır: harcama, bütçe ve hız sınırı
  kurumun (müşterinin gönderdiği anahtar yargıca geçmez).
- Hız sınırı `guard_checks_per_minute` (kurum başına, dakikalık; `/v1/moderations`'ta her öğe bir denetim). Metin
  saklanmaz, loglanmaz; sayılar Etkinlik'e (portal › Koruma) `api` kaynağıyla yazılır.
- Hata kodları: `not_authenticated`, `invalid_api_key` (401), `forbidden` (403; amaçlı iç anahtar),
  `key_not_bound_to_tenant`, `tenant_not_active` (403), `guard_profile_not_found` (404; başka kurumun profili de),
  `validation_error`, `guard_text_too_long` (422), `rate_limited` (429), `gateway_unavailable` (502; anahtar
  doğrulanamadı).

Örnekler (`api.<alan>` kurulumun API adı, anahtar ortam değişkeninde):

```bash
curl -s https://api.<alan>/v1/guard/check \
  -H "Authorization: Bearer $FABREON_API_KEY" -H "Content-Type: application/json" \
  -d '{"input": "TC kimlik numaram 10000000146", "side": "input", "profile": "Müşteri hizmetleri"}'

curl -s https://api.<alan>/v1/moderations \
  -H "Authorization: Bearer $FABREON_API_KEY" -H "Content-Type: application/json" \
  -d '{"input": ["Merhaba", "Seni bulacağım"]}'
```

```python
import os
from openai import OpenAI

client = OpenAI(base_url="https://api.<alan>/v1", api_key=os.environ["FABREON_API_KEY"])
result = client.moderations.create(input=["Merhaba", "Seni bulacağım"])   # model gönderilirse yok sayılır
print([r.flagged for r in result.results])
```

Yönlendirme örneği (profilde "Kullanıcı unvan ya da lakapla hitap edilmek istiyor" konusu, eylem "Yönlendir", uygula
kipi; kısaltılmış yanıt, talimat metni dönmez):

```json
{"safe": false, "action": "redirect", "mode": "enforce", "unchecked": false,
 "categories": [{"category": "insult", "detected": false, "action": "block"}],
 "entities": [], "rules": [],
 "topics": [{"id": "hitap", "label": "Kullanıcı unvan ya da lakapla hitap edilmek istiyor", "detected": true,
             "action": "redirect"}],
 "masked_text": "Bana patron başkan de", "refusal": null}
```

### İç uç: web araması sorgusu maskesi (WA, ADR-107)

İç ağ, Traefik'ten açılmaz. Yalnızca agent-service ve runs-worker (çağıran başına servis belirteci
`GUARD_TOKEN_AGENT` / `GUARD_TOKEN_RUNS`, iki ayrı değer; başka çağıran ve belirteçsiz istek `not_authenticated` 401).

```
POST /internal/mask {tenant_id, text (1–400)} → {text}
```

- Kurumun saklama maskesi uygulanır: varsayılan profil ∪ taban, KVKK varlıkları ve özel kurallar MASKE kipinde
  (sohbet soru konuları ve görev e-postasıyla aynı kural). Kurum gövdede; çağıran koşunun kanıtından okur.
- Gövde katı: bilinmeyen alan ya da 400 karakteri aşan metin `validation_error` (422; girdi yansıtılmaz).
- Metin saklanmaz, loglanmaz, sayılmaz (`guard_activity` ve metrik yok).
- Hata (kurallar okunamadı) `internal_error` 500; maskesiz metin dönmez. Çağıran bu durumda aramayı yapmaz (fail-closed).
- guard-service açılışta `WEB_SEARCH_ENABLED` ya da `RUN_DETAIL_ENABLED` açıksa iki belirteci ister; ikisi de kapalıyken
  isteğe bağlı (tanımsız belirteç hiçbir çağrıyı geçirmez).

### İç uç: koşu ayrıntısının toplu maskesi (KAY, ADR-112)

İç ağ; çağıranlar ve belirteçler `/internal/mask` ile aynı (başkası ve belirteçsiz istek `not_authenticated` 401).

```
POST /internal/mask-batch {tenant_id, limit (1–2000), texts: [1–20 metin, her biri en çok 2500 karakter]}
  → {items: [{text, state: "full" | "cut" | "dropped"}]}          # metinlerle aynı sırada
```

- Çağıran ham metni gönderir; `limit`'ten uzun metnin ilk `limit` + 500 karakteri yeter (fazla 500 yalnızca sınırda
  yarım kalan değeri tanımak için okunur, dönmez).
- Kurumun saklama maskesi (`/internal/mask` ile aynı kurallar) ve sır desenleri (`hisar_core.log`: anahtar, belirteç,
  parola alanı, bağlantı adresindeki parola) aynı ham metinde bulunur; çakışan aralıklar birleşir, tamamı gizlenir.
- Kesim ham metindedir ve hiçbir değeri bölmez: nokta bir değerin ya da sözcüğün içindeyse başına çekilir (sözcük
  ayıracı boşluk ve `, ; { }`). `cut`: metin kısaltıldı. `dropped`: güvenli kesim noktası yok, `text` boş. Etiketler
  metni uzatabilir: dönen metin `limit`'ten uzun olabilir.
- Yük: süreçte aynı anda tek toplu maske; istek, sıra beklemesi dahil 5 saniyede bitmezse `internal_error` 500. Çağıran
  bağlantıyı kapatırsa kalan metinler işlenmez.
- Gövde katı (`validation_error` 422; girdi yansıtılmaz). Metin saklanmaz, loglanmaz, sayılmaz; hata olursa hiçbir
  metin dönmez.

## docgen-service

İç ağ, Traefik'ten açılmaz, çıkış ağı yok (SM, ADR-108). Güvenilmez şablon dosyası yalnızca burada açılır. Her uç iki
kanıt ister: çağıran başına servis belirteci (`x-hisar-service-token`; `DOCGEN_TOKEN_PORTAL`, `DOCGEN_TOKEN_AGENT`,
`DOCGEN_TOKEN_RUNS`, üç ayrı değer) ve kasada imzalı iş belirteci (`x-hisar-job-token`; `aud = docgen-service`,
imzalayan çağıranın kendi anahtarı `docgen-portal` / `docgen-agent` / `docgen-runs`). Kurum yalnızca iş belirtecinden
okunur; gövdede ve yolda kurum yok. Uca açık olmayan çağıran, belirteçsiz ya da başka çağıranın imzasıyla gelen istek
`not_authenticated` (401).

```
PUT    /internal/templates/{template_id}   (portal-api) ham gövde .pptx / .potx
       → {object_key: "docgen/<kurum>/<template_id>", inventory, size, sha256}
PUT    /internal/logos/{logo_id}           (portal-api) ham gövde PNG / JPEG → {object_key}
DELETE /internal/objects/{object_id}       (portal-api) → 204 (olmayan nesne de 204)
POST   /internal/render                    (agent-service, runs-worker) Deck JSON
       → {filename, slide_count, content_b64}
POST   /internal/preview                   (agent-service, runs-worker) Deck JSON → {html}
GET    /health
```

- Şablon: kurumun `presentation_template_max_bytes` sınırı (`template_too_large` 413) → .potx ise ana bölüm türü sunuma
  çevrilir → izin listeli paket denetimi (yalnızca bilinen PresentationML / DrawingML / tema / ilişki / belge özelliği
  türleri ve PNG / JPEG; dış hedefli ilişki, makro, OLE / ActiveX / gömülü paket, tanınmayan tür, güvensiz ya da
  yinelenen ad red; açılmış boyut `presentation_template_unpacked_max_bytes`, üye sayısı ve sıkıştırma oranı tavanlı)
  → envanter (slaytlı şablon ve eksik yerleşim red). Saklanan baytlar doğrulanan baytlardır (`sha256`); satırı
  portal-api yazar. Hata kodları: `presentation_template_invalid`, `template_macro`, `template_external_link`,
  `template_has_slides`, `template_too_large`, `logo_invalid` (sunum şablonu hata tablosu).
- Çizim: `template` `"default"` ise kurumun varsayılan şablonu, yoksa Hisar şablonu; kimlik yalnızca kurumun kendi
  kaydı (`presentation_template_not_found` 404, varlık sızmaz). Saklanan nesnenin özeti satırdakiyle uyuşmazsa
  `presentation_template_invalid`. Geçersiz yapı HTTP hata kodu değildir: 422 `{"deck_error": {path, reason}}`
  (çağıran modele araç hatası olarak verir). Süre ve eş zamanlı iş tavanı: `docgen_timeout` 504.
- Önizleme A2'de portala çıkmaz; metin kaçışlı, dış kaynak yok.
- Çağıranın istemcisi docgen-service hatasını yalnızca bu kodlarla aktarır (`payload_too_large` dahil); ulaşılamayan ya
  da tanınmayan yanıt `docgen_unavailable` 502.
- Gövde, yapı, metin ve paket içeriği loglanmaz; yalnızca red nedeni kodu, slayt sayısı, boyut ve süre.

## agent-service (8300)

OpenAI uyumlu uç nokta sunar; böylece müşteri kodu ve hazır OpenAI istemcileri aynı şekilde bağlanır.

```
POST /v1/chat/completions
{
  "model": "assistant:contract-review",
  "messages": [...],
  "stream": true
}
```

`model` alanı `assistant:<slug>` biçimindeyse ajan çalıştırılır; düz model adıysa
doğrudan LiteLLM'e geçirilir.
`agent:<kurulum>` pazaryerinden kurulu ajandır (MP adım 4): `/v1/chat/completions`, `/v1/runs`, Agent Protocol
(`graph_id: "agent"`) ve kurumun asistanının alt asistanı olarak (`delegates[].assistant: "agent:<kurulum>"`)
çağrılır. Kurulu sürüm çalışır; sürüm eki (`@vN`, `@test`), önizleme, değerlendirme ve gömme yok (`assistant_not_found`).
Pazaryeri kurumda kapalıysa kurulu ajan da yoktur. Yanıttaki `model` ve koşu kaydı tam kimliği taşır.
Mühürlü kurulu ajanda (MP adım 4b) adımlar (`metadata.steps`, akıştaki adım olayı, `/v1/runs` `output.steps`, koşu
izi) argümansız ve çıktısızdır; skill adımı `skill`, paket işaretlerse bağlı sistem adımı `mcp` olarak görünür. Thread
durumu (`values`, `/threads/{id}/state`, `/history`) yalnızca kullanıcı iletileri ve ajanın metin cevaplarıdır; araç
çağrısı ve araç sonucu dışarı verilmez. İşaret thread'de kalır: aynı thread'deki sonraki koşularda da geçerlidir.
Mühürlü ajanda akışlı cevap parça parça gelmez: denetimden sonra tek metin parçası olarak gelir (MP adım 5).
Cevap ajanın gizli talimatını sızdırırsa (kurulum başına gizli işaret) sabit metinle değişir; koşu `content_blocked`,
kategori `guard`, kural `sealed` olarak kaydedilir; thread durumunda da sabit metin kalır.
OpenAI `user` alanı (son kullanıcı, H20 adım 8d): ajan koşusunda `[A-Za-z0-9._:-]{1,64}` biçimindeyse koşu kaydına ve
LiteLLM'e (kiracı önekiyle) gider, kırılım `GET /usage/end-users`; biçim dışıysa ölçülmez (OpenAI bu alanda serbest
metne izin verir, istemci bozulmaz). Düz model çağrısında olduğu gibi LiteLLM'e geçer.

**Yazmadan sonra hata (CY2).** Yazma yapılmış ya da cevapsız kalmış bir istek hata alırsa yanıt
`x-should-retry: false` taşır; `error.details` içindeki `write` satırı `done` (işlem yapıldı) ya da `no_reply`
(yapılmış olabilir) der. Akış başladıktan sonraki hatada başlık yoktur, aynı bilgi hata olayındadır. Akışlı
`/v1/runs`'ta `write` satırı yoktur: bilgi `run.failed` içindeki `output.steps`'tedir, `GET /v1/runs/{id}`'de de öyle.
Agent Protocol `__error__` yalnız kod taşır. İstemci isteği yinelemeden önce hedef sistemden kontrol eder.
Bağlantı koparsa bu bilgi ulaşmaz; yinelenen `POST /v1/chat/completions` işlemi yeniden yapabilir.

```python
# Yazma yapabilen asistan: kütüphanenin kendiliğinden yinelemesi kapalı
client = OpenAI(base_url="https://api.<alan>/v1", api_key=os.environ["FABREON_API_KEY"], max_retries=0)
r = client.chat.completions.create(model="assistant:talep-asistani",
                                   messages=[{"role": "user", "content": "Yazıcı arızası için talep aç"}])
```

Güvenli yineleme gerekiyorsa `POST /v1/runs` ve `Idempotency-Key` kullanın: aynı anahtar ve gövde ikinci koşu açmaz.

**Cevabın kesinliği ve boş cevap (AHD).** Modelin cevabı, yaptığını söylediği işe ya da aramanın kaynak bulup bulmadığına bakılarak değiştirilmez ya da silinmez. İşlemin ve dosyanın kanıtı cevap metni değil, yanıtın alanlarıdır: `metadata.files`, `metadata.pending_action`, `metadata.action`, `metadata.steps[].ok` (`/v1/runs`'ta `output.files`, `required_action`, `output.action`, `output.steps`). Model boş ya da geçersiz araç çağrılı cevap verirse aynı istek yeniden denenir. Denemeler tükenirse yarım metin cevap sayılmaz, `empty_answer` (502) döner. Onay kartı ya da dosya varsa koşu geçerlidir ve metin boş olabilir; tur sınırında ve plan notunda sabit metin döner. Akış parçaları geçicidir: araçtan önceki sözü ve yeniden denenen turun yarım metnini de içerebilir, geri alınmaz. Akış bitince istemci parçaları `metadata.answer` (`/v1/runs`'ta `run.completed` ya da `run.requires_action` içindeki `output.text`) ile değiştirir; hata olayı gelirse parçaları cevap saymaz.

**Anahtar devri (ADR-009).** agent-service istekteki `Bearer sk-...` anahtarını:
1. LiteLLM `/key/info` ile doğrular (kendi doğrulama mantığını yazmaz); anahtarın
   `team_id`'si kiracının `litellm_team_id`'siyle eşleşmeli (security Z9),
   `metadata.tenant_id` tek başına yetmez
2. İçerideki TÜM model çağrılarında aynı anahtarı kullanır

Kendi servis anahtarını kullanırsa harcama platforma yazılır, müşteriye değil.

Uygulama kuralları:
- agent-service'in yapılandırmasında **hiçbir LiteLLM anahtarı yoktur**; master key
  de yoktur (`05-litellm-gateway.md` kural 3). Model istemcisi her istekte
  doğrulanmış müşteri anahtarından kurulur — başka anahtarla çağrı yapmanın yolu yok.
- `/key/info` müşteri anahtarının kendisiyle çağrılır (anahtar yalnızca kendi
  bilgisini görebilir). `metadata.tenant_id` geçerli bir UUID değilse istek reddedilir.
- Doğrulama sonucu önbelleğe alınmaz: iptal edilen anahtar bir sonraki istekte düşer.
- Düz model adı (`hisar-qwen4-35b-a3b` gibi, `GET /playground/models`; rol adı değil) LiteLLM'e aynen geçirilir. Kurum
  takımı yalnızca müşteriye açık modelleri çağırabilir; müşteriye açık olmayan (`customer = false`) modeller kapalıdır; `stream: true`
  ise SSE akışı aynen aktarılır. İstek/yanıt içeriği loglanmaz.
- Araç çağrısı argümanı (KS): koruma kuralları araç çağrısı argümanını maskelemez; argümana yalnızca engel kuralları
  geçitte uygulanır. Engel kuralı eşleşirse akışsızda 400 `content_blocked`; akışta araç parçaları ham ve parça parça
  gelir, engel akış sonunda `data: {"error": {"message": "Content blocked: <ETİKET> (<input|output>)", "type": "None",
  "param": "None", "code": "400"}}` çerçevesiyle gelir ve akış biter (`[DONE]` yok). Ek engelin tarafıdır (`input`:
  isteğin iletisi, `output`: modelin cevabı; araç argümanı engeli `output`); kelime engelinde etiket `word`. Kurum
  koruma profilinde o taraf için ret metni yazdıysa sona `: <metin>` eklenir (KYR; tek satır, en çok 500 karakter:
  `Content blocked: <ETİKET> (<input|output>): <metin>`). Sınırlama
  (S2): akışlı + araçlı kullanımda engele takılan argüman istemciye ulaşmış olur; istemci engeli `message`'ın
  `Content blocked` önekinden tanıyıp çağrıyı çalıştırmamalıdır (önek değişmez; ekin tamamına eşitlik aranmamalıdır).
- Düz model geçişinde eski `functions` / `function_call` alanları `validation_error` 422 ile reddedilir: geçidin araç
  argümanı engelini atlatırdı (KS); yerine `tools` / `tool_choice` kullanın. Araç türü yalnızca `function`.
- Düz model geçişinde istek başına model işleyici / şablon alanları (`mm_processor_kwargs`, `media_io_kwargs`,
  `chat_template`, `chat_template_kwargs`, `vllm_xargs`, `extra_body`) resimsiz istekte de `validation_error` 422,
  `details: [{"field": "<alan>", "issue": "not_supported"}]` (GR): resim piksel tavanını ve sohbet şablonunu
  atlatırdı. Düşünme seviyesi için standart `reasoning_effort` kullanın (geçide aynen gider). OpenAI istemcisinin
  `extra_body=` parametresi bu alanları gövdenin üst düzeyine yazar; sonuç aynı 422'dir.
- Düz model adının durumu (MY; ADR-026 eki, ADR-099 ek 1): aşağıdaki "Model adı kuralı".
- `assistant:<slug>`: ajan çalışır (docs/07). Önce yerleşik `document-assistant` (kodda), sonra
  kiracının asistanları (tablo, 1.6); `assistant:taslak` yalnızca portal sohbet anahtarıyla.
  Bilinmeyen slug → `assistant_not_found`. Kiracı asistanında koleksiyonlar bağlı olanlardır
  (`metadata.collection_ids` yalnızca daraltır).
- Kiracı asistanı **yayındaki sürümle** çalışır (ADR-043); hiç yayınlanmamışsa `assistant_not_found`.
  `assistant:<slug>@v<N>` o yayın sürümüne sabitler (yoksa `assistant_not_found`). Önizleme (`preview`) ve
  değerlendirme (`eval`) kanalı taslağı çalıştırır.

**Model adı kuralı (MY; ADR-026 eki, ADR-099 ek 1).** Düz model adı `infra/models.toml`'daki modelin dışarıya
görünen adıdır (önek + anahtar, ör. `hisar-qwen4-35b-a3b`; docs/05). Katalogdaki her modelin bir durumu vardır; kurum
modelinde (`customer = true`) `/v1/chat/completions` düz model çağrısı (akışlı ve akışsız aynı, karar akış açılmadan):

| Durum | Yanıt |
|---|---|
| `active` (açık) | geçide gider (bugünkü yol) |
| `standby` (beklemede: kapalı, bakımda) | `model_disabled` 503, `"Bu model şu an kapalı"`; geçide gitmez. Model açılınca aynı adla çalışır |
| `retired` (emekli) | `model_retired` 410, `"Bu model kullanımdan kaldırıldı; yerine <ad> kullanın"`, `details: [{"field": "model", "issue": "<yerine geçen ad>"}]`; geçide gitmez. Kalıcıdır |

Örnek (emekli ad, yerine geçen model `hisar-qwen4-35b-a3b` varsayımıyla):

```json
{"error": {"code": "model_retired", "message": "Bu model kullanımdan kaldırıldı; yerine hisar-qwen4-35b-a3b kullanın",
           "details": [{"field": "model", "issue": "hisar-qwen4-35b-a3b"}], "request_id": "..."}}
```

- Müşteri modeli olmayan (`customer = false`: koruma, yeniden sıralama) model kapalı ya da emekli olsa da bugünkü yoldan
  geçidin yanıtını alır (`chat_model_not_allowed` 403); iç modelin varlığı ve durumu açığa çıkmaz, yerine geçen ad
  verilmez. Katalogda olmayan ad da bugünkü yoldan gider.
- Geçidin doğrudan ucu (`/v1/embeddings`; Traefik'ten doğrudan LiteLLM'e) geçidin kendi yanıtını verir: beklemedeki
  ya da emekli model geçitten ve takım izninden düştüğü için LiteLLM'in 401'i döner. `/v1/models` yalnızca açık
  modelleri listeler.
- `/v1/completions` dışarıya kapalıdır (LHR, ADR-104 madde 11 eki): `api.*` üzerinde Traefik'in düz metin 403'ünü
  alır (JSON hata zarfı ve `request_id` yok; sonda `/` ve `/completions` yazımları da kapalı). OpenAI istemcisi bunu
  `PermissionDeniedError` olarak görür. Yerine `POST /v1/chat/completions` (düz model adı); duyuru ve geçiş: Hata
  biçimi › Dış sözleşme değişiklikleri. Doğrulama: `make proxy-test`.
- Model adı için eşanlamlı yoktur: eski ad başka modeli göstermez (ADR-099 ek 1). Müşteri modeli önceden duyurularak
  emekli edilir (aşağıda Hata biçimi › Dış sözleşme değişiklikleri › Model emekliliği); istemci yerine geçen adı
  `details[0].issue`'dan okur.
- Gömme anahtarı düz model çağıramaz (`model_not_allowed` 403, bu kuraldan önce).

**Asistan isteği (1.5).** İsteğe bağlı `metadata.collection_ids` (≤ 20) aramayı o
koleksiyonlarla sınırlar; yoksa kiracının çağırana açık tüm koleksiyonları. Her durumda kiracı
ve grup süzgeci uygulanır (yabancı kimlik boş sonuç verir). Çağıranın grupları anahtar
metadata'sından gelir (`metadata.user_groups`; yalnızca master key'le yazılabilir — portal
sohbet anahtarı). Müşteri uygulamasının anahtarında grup yok: yerleşik asistan yalnızca grupsuz
koleksiyonlarda arar; kiracının asistanı ise bağlı koleksiyonlarının hepsinde (bağlama yetkidir).
`tools`/`tool_choice` alanları yok sayılır (araçları asistan tanımı belirler). `stream: true`
desteklenir: ajan tamamlanınca cevap SSE olarak gönderilir (1.5'te parça parça değil).
Düşünme seviyesi (RE) asistanın tanımından gelir (`definition.reasoning_effort`, sesli görüşmede
`voice.reasoning_effort`); istekteki `reasoning_effort` yok sayılır. Düşünme metni yanıtta, `metadata`'da ve akışta yer
almaz. Düşünme açık asistanda cevap gecikir ve düşünme jetonları istekteki `max_tokens` payından harcanır (kullanımda
`completion_tokens`'a sayılır).

Yanıt OpenAI `chat.completion` biçimindedir, ek olarak:

```json
"metadata": {
  "sources": [{"n": 1, "document_id": "uuid", "filename": "izin.pdf",
               "heading_path": ["Madde 2"], "page_from": 3}],
  "steps": [{"tool": "search_documents", "arguments": {"query": "yıllık izin"}, "ok": true}]
}
```

`metadata.sources` koşuda bulunan kaynaklardır. Cevaptaki `[n]`, `sources[].n` ile eşleşir. Atfı model yazar: `[n]`
bulunmayabilir ya da kaynak adıyla yazılmış olabilir; sunucu metni düzeltmez. İstemci eşleşmeyen atfı düz metin
gösterir ve kaynak listesini `metadata.sources`'tan alabilir.

`usage` ajanın tüm model çağrılarının toplamıdır. Araç girdileri yanıtta döner ama araç
çıktıları ve içerik loglanmaz (ANAYASA §7.7). Asistanda grafik (chart) skill'i seçiliyse
`choices[].message.content` / `output.text` içinde ```` ```hisar-chart ```` JSON bloğu olduğu gibi döner (gömülü
pencere gizler).

```
GET  /health                → {"status": "ok"}
POST /v1/chat/completions   → OpenAI uyumlu
```

**Onay (ADR-046).** API anahtarıyla çağrılan asistan onaylı yazma aracına gelirse yanıt
`metadata.pending_action` ve `metadata.hisar = {run_id, required_action}` taşır; bir çalıştırma kaydı açılır ve
devam aşağıdaki `actions` ucuyla verilir.

**Resim girdisi (GR, K4–K5; docs/07 › Resim girdisi).** `POST /v1/chat/completions` OpenAI'nin çok kipli ileti
biçimini kabul eder: düz model adında ve `assistant:<slug>` / `agent:<kurulum>`'da kural aynı, akışlı ve akışsız aynı.
`stream: true`'da bu bölümdeki her hata akış başlamadan HTTP durumu ve JSON hata zarfıyla döner. Uç ve gövde şeması
(OpenAPI) değişmez.

- **İçerik:** dize ya da parça dizisi. Parça yalnızca `{"type": "text", "text": "…"}` ve
  `{"type": "image_url", "image_url": {"url": "data:image/<png|jpeg|webp>;base64,…", "detail"?: …}}`. `image_url`
  nesnedir (dize biçimi 422); `detail` kabul edilir, yok sayılır. Adres yalnızca `data:` ve bu üç tür: `http` /
  `https` / `file` adresi, `data:image/jpg`, svg, gif 422 (adresteki resmi istemci indirip base64'e çevirir). Resim
  yalnızca `user` iletisinde (`system`, `assistant`, `tool` 422). Öteki parça türleri (`input_audio`, `file`,
  `video_url`, `refusal` …) 422. Yalnızca metin parçalı dizi her rolde kabul edilir (düz model yolunda bugünkü gibi).
- **Yalnızca müşteri API anahtarıyla:** gömme ve telefon anahtarında, Agent Protocol'de (`/threads/{id}/runs`,
  `/runs/wait`, `/runs/stream`) ve `POST /v1/runs`'ta içerik yalnızca dizedir; parça dizisi `validation_error` 422
  (`/v1/chat/completions`'ta `issue: parts_not_allowed`). Gömülü sohbet (`/embed/v1/chat`) metindir.
- **Kurum anahtarı:** resimli istekte kurumun `image_input_allowed`'ı her istekte okunur (`GET /tenants/me` kısıtları;
  Ayarlar › Kurum, yukarıda Kiracı › Sohbette resim). Kapalıysa 403 `image_input_not_allowed`, model çağrılmaz.
  Koruma ayarı bu kararı değiştirmez. Okunamazsa istek hata alır (arızada kapalı).
- **Model:** resim kabul etmeyen model 422 `image_input_unsupported` ("Seçilen model resim girdisi kabul etmiyor"),
  model çağrılmaz. Düz model yolunda karar model adına, asistan yolunda asistanın tanımındaki model rolüne göre verilir.
  Dış API'de modelin görmesini gösteren alan yoktur; keşif bu 422 iledir.
- **Temizleme:** resim modele gitmeden açılır. İçerik imzası adresteki türle aynı olmalı (PNG diye gönderilen JPEG
  422). Bozuk resim ve açılınca aşırı büyüyen resim (bomba) 422 döner. Hareketli resmin ilk karesi alınır, yön düzeltilir,
  uzun kenar modelin sınırına küçültülür (hata değil) ve meta verisiz (EXIF, konum, ICC yok) WebP olarak yeniden
  kodlanır. Modele bu kopya gider.
- **Asistan yolunda model ne görür:** iletinin metin parçaları satır sonuyla birleşir, resmin yeri `[resim n]`
  (konuşmada 1'den) olur. Temizlenmiş resim yalnızca asistanın ana model çağrısına eklenir. Yedek model, alt asistan,
  alt görev ve bağlam özeti yer tutucuyu görür. `metadata.attachments` API anahtarıyla yok sayılır (yalnızca portal
  sohbeti).

Sınırlar ve denetim sırası (ilk tutan hata döner; model hiçbirinde çağrılmaz):

| Sıra | Denetim | Sınır | Hata |
|---|---|---|---|
| 1 | İstek gövdesi (kimlikten önce, gövde okunmadan) | 10 MiB (agent-service `max_body_bytes`) | 413 `payload_too_large` |
| 2 | Kimlik ve anahtar türü | — | 401, gömme / telefon anahtarında 403 `model_not_allowed` |
| 3 | Biçim (yukarıda İçerik) | — | 422 `validation_error` |
| 4 | Kurum anahtarı | `image_input_allowed` | 403 `image_input_not_allowed` |
| 5 | Model (düz model yolunda önce model durumu ve araç / işleyici alanları; asistan yolunda önce asistan çözümü, `assistant_not_found`) | modelin görmesi | 422 `image_input_unsupported` |
| 6 | Resim sayısı | istek başına modelin `max_images`'ı (Qwen4: 4) | 422 `validation_error`, `issue: count` |
| 7 | Resim baytı (base64 çözülmüş) | resim başına kurumun `chat_attachment_max_bytes`'ı (önerilen varsayılan 10 MB) | 422 `validation_error`, `issue: size` |
| 8 | Temizleme | uzun kenar modelin `max_side`'ı (Qwen4: 2048 px, küçültülür) | 422 `validation_error`, `issue: unreadable`; çözme kapasitesi doluysa 429 `rate_limited` (biraz sonra yeniden deneyin) |

Base64 baytı yaklaşık 4/3 büyütür: 10 MiB gövdede bütün resimlerin çözülmüş toplamı ≈ 7,5 MiB'tır ve gövde sınırı
(413) resim baytı sınırından önce gelir. Modelin bağlam bütçesi resim başına katalogdaki tahminle sayılır (Qwen4: 4098
jeton), aşımda `context_too_long`.

Biçim hatasında `details` yalnızca alan yolu ve sabit sorun adıdır; adres, base64 ve çözücü mesajı gövdeye ve loga
yazılmaz:

```json
{"error": {"code": "validation_error", "message": "İleti içeriği geçersiz",
           "details": [{"field": "messages.0.content.1", "issue": "address"}], "request_id": "..."}}
```

| Ne zaman | `issue` |
|---|---|
| bu anahtarda / uçta içerik yalnızca dize (`field`: `messages.<i>.content`) | `parts_not_allowed` |
| içerik dize ya da parça dizisi değil | `content` |
| `text` / `image_url` dışı parça | `part_type` |
| metin parçasının `text`'i dize değil | `text` |
| resim `user` dışı iletide | `role` |
| `image_url` nesne değil ya da `url` dize değil | `image_url` |
| adres `data:image/(png\|jpeg\|webp);base64,` değil | `address` |
| base64 çözülmüyor (boşluk dahil) | `base64` |
| resim sayısı sınırı aşıyor (`field`: `messages`) | `count` |
| çözülmüş resim baytı sınırı aşıyor | `size` |
| resim açılamadı (imza / tür uyuşmazlığı, bozuk, bomba, süre) | `unreadable` |

**Kalıcılık.** Resmin baytı saklanmaz. Düz model yolunda agent-service istek ve yanıt içeriğini yazmaz (geçidin
harcama kaydında da içerik yok). Asistan yolunda koşu kaydında, konuşma durumunda, `metadata.steps`'te, akış
olaylarında ve onaya düşen koşunun kaydında (`POST /v1/runs` kaydı, `runs.input`) resmin yerinde yalnızca `[resim n]`
yazar. Bayt yalnızca isteğin belleğindedir. Onaya düşen koşu (`metadata.pending_action`) `actions` ucuyla
sürdüğünde model resmi görmez, yalnızca `[resim n]`'i görür. Resme yeniden bakması gereken soru için resmi yeni istekte
gönderin.

Örnekler (`api.<alan>` kurulumun API adı, anahtar ortam değişkeninde; base64 komut satırına değil, gövdeye
`-d @-` ile girer):

```bash
RESIM=$(base64 < fatura.png | tr -d '\n')
curl https://api.<alan>/v1/chat/completions -H "Authorization: Bearer $FABREON_API_KEY" \
  -H "Content-Type: application/json" -d @- <<EOF
{"model": "hisar-qwen4-35b-a3b", "messages": [{"role": "user", "content": [
  {"type": "text", "text": "Bu faturadaki toplam tutar nedir?"},
  {"type": "image_url", "image_url": {"url": "data:image/png;base64,$RESIM"}}]}]}
EOF
```

Asistan yolunda yalnızca `model` değişir (`"model": "assistant:fatura-asistani"`); cevap `metadata` ekleriyle döner.

```python
import base64, os
from openai import OpenAI

client = OpenAI(base_url="https://api.<alan>/v1", api_key=os.environ["FABREON_API_KEY"])
with open("fatura.png", "rb") as f:
    url = "data:image/png;base64," + base64.b64encode(f.read()).decode()
messages = [{"role": "user", "content": [
    {"type": "text", "text": "Bu faturadaki toplam tutar nedir?"},
    {"type": "image_url", "image_url": {"url": url}}]}]
for model in ("hisar-qwen4-35b-a3b", "assistant:fatura-asistani"):      # düz model, asistan
    r = client.chat.completions.create(model=model, messages=messages)
    print(r.choices[0].message.content)
```

### Agent Protocol (HS 4c; H20 adım 8)

**Dışarıda** (H20 adım 8e, K9): `https://<API_HOST>/agent` altında yalnızca **thread'ler ve thread koşuları**
(`/agent/threads…`), müşterinin API anahtarıyla; istemci `langgraph_sdk`
(`get_client(url="https://<API_HOST>/agent", headers={"Authorization": "Bearer sk-..."})`).

**İçeride:** durumsuz `/runs/wait`, `/runs/stream` ve `/assistants…` portalın asistan koşusu için iç taşımasıdır;
müşteri API'si değildir (Traefik dışarı açmaz, API anahtarı `404 not_found`). Biçim LangGraph Agent Protocol'ünün durumsuz koşusudur; istemci `langgraph_sdk` (harness `Runs`
sözleşmesi, `modules/harness/adapters/http_runs.py`).

```
POST /runs/wait     {assistant_id: "assistant:<slug>", input: {messages}, context, command?}  → values
POST /runs/stream   aynı gövde + stream_mode                                                  → SSE
  context  = koşu bağlamı (RunContext: hisar_channel, hisar_eval, hisar_record, hisar_workspace, hisar_summary,
             hisar_project {instructions, shared; KPA / PPY, yalnızca portal genel sohbeti}, hisar_embed_*, attachments,
             collection_ids, draft)
  command  = onay kararı {resume: {action_id, decision: approve | reject}}
  values   = {messages: [{type: "ai", content}], hisar: {sources, steps, pending_action, action, files,
             not_found, recorded, ...}, usage}
  SSE      = metadata · messages ([AIMessageChunk, {}]) · custom (adım) · values · error {error, message,
             details?} · end
```
Asistanlar (AP adım 1; `client.assistants.*`):
```
POST /assistants/search  {name?, graph_id?, metadata?, limit (1–agent_protocol_page_max, 10), offset,
                          sort_by: name | created_at | updated_at, sort_order: asc | desc, select?}  → [Assistant]
POST /assistants/count   {name?, graph_id?, metadata?}                                                → sayı
GET  /assistants/{assistant_id}            → Assistant          (yoksa / yayımlanmamışsa 404 assistant_not_found)
GET  /assistants/{assistant_id}/schemas    → {graph_id, input_schema, output_schema, state_schema, config_schema: null,
                                              context_schema}   (context_schema = ajanın yapılandırma şeması)
  Assistant = {assistant_id: "assistant:<kısa ad>", graph_id: "assistant", config: {}, context: {}, metadata: {},
               version, name, description, created_at, updated_at}
```
Yalnızca yayımlı asistanlar; ad süzgeci Türkçe büyük-küçük harf duyarsız (İ / I / ı / i aynı). Tanım (talimat,
skill, araçlar) hiçbir alanda yok. Gömme anahtarı yalnızca kendi asistanını görür. Asistanlarda metadata yok:
`metadata` süzgeci boş liste döner. Yazma uçları (`POST /assistants`, `PATCH`) yok: asistan studio'da yönetilir.

Thread'ler (AP adım 2; H20 adım 8a; `client.threads.*`). Yalnızca **API anahtarı**, kendi thread'leri (sahip =
anahtarın izi); portal sohbet ve gömme anahtarı `404 not_found` (portal konuşmaları `/conversations`'da). Thread'in
kimliği ve meta verisi conversations modülünde (göç 0050; saklama `conversation_retention_days`); **durumu ve geçmişi
LangGraph checkpointer'ında** (aynı thread kimliği), durumu koşulardan.
```
POST   /threads                {thread_id?, metadata?, if_exists?: raise | do_nothing}            → Thread
POST   /threads/search         {metadata?, ids?, status?, limit, offset, sort_by: created_at | updated_at,
                                sort_order, select?}                                              → [Thread]
POST   /threads/count          {metadata?, status?}                                               → sayı
GET    /threads/{id}           → Thread (values = son durum)
PATCH  /threads/{id}           {metadata}  (birleştirir)                                          → Thread
DELETE /threads/{id}           → 204 (harness'teki koşular, bekleyen onaylar ve durum da silinir; süren koşu iptal)
GET    /threads/{id}/state     → ThreadState (checkpoint'ten)
POST   /threads/{id}/history   {limit?, before?: {configurable: {checkpoint_id}}, metadata?}  → [ThreadState]
                                (checkpoint'ler, en yeni önce)
  Thread      = {thread_id, created_at, updated_at, metadata, status: idle | busy | interrupted | error, values?,
                 interrupts: {"": [{value, id}]}}
  ThreadState = {values: {messages}, next, checkpoint, parent_checkpoint, metadata: {source, step, run_id},
                 created_at, tasks: [], interrupts: [{value: {action_id, id, tool, arguments, ...}, id}]}
  messages    = LangGraph dökümü: human, ai (tool_calls), tool; koşunun iç payı ve kullanım meta verisi yok
  metadata    = düz nesne (anahtar ≤ 64, değer metin / sayı / mantıksal), ≤ 4 KB; arama içerme ile süzer
```
`copy`, `prune` ve `update_state` yok (AP K4).

Thread'de koşu (H20 adım 8a; `client.runs.*`). Geçmiş thread'in checkpoint'inde; `input.messages` yalnızca bu koşunun
iletileri.
```
POST   /threads/{id}/runs              RunCreate → Run (arka plan: kuyrukta, thread'in koşuları sırayla)
POST   /threads/{id}/runs/wait         RunCreate → değerler (thread'in son durumu; onayda `__interrupt__`,
                                                   hatada `__error__`)
POST   /threads/{id}/runs/stream       RunCreate → text/event-stream: metadata {run_id, thread_id} · messages
                                                   (metin parçası) · custom (adım) · values (son durum) · error · end
GET    /threads/{id}/runs              ?limit&offset&status → [Run], yeniden eskiye
GET    /threads/{id}/runs/{run_id}     → Run
POST   /threads/{id}/runs/{run_id}/cancel  → Run (kuyruktaki başlamaz, sürenin sonucu yazılmaz: interrupted)
GET    /threads/{id}/runs/{run_id}/join    → değerler (koşu bitene ya da onaya düşene kadar bekler)
GET    /threads/{id}/runs/{run_id}/stream  → text/event-stream, yeniden bağlanma (8b, K7a): metadata · custom (koşunun
                                       checkpoint'e giren adımları; sürerken yenileri) · values · end. Metin parçası
                                       saklanmaz, tekrar gönderilmez; cevap son durumda
DELETE /threads/{id}/runs/{run_id}     → 204 (süren koşu `run_active`)
  RunCreate = {assistant_id: "assistant:<kısa ad>[@vN]", input?: {messages: [{role|type, content}]},
               command?: {resume: approve | reject | {decision, args?, message?}}, metadata?: {user_id?, ...},
               context?: {collection_ids?}, multitask_strategy?: reject | enqueue, webhook?, stream_mode?}
  Run       = {run_id, thread_id, assistant_id, created_at, updated_at,
               status: pending | running | interrupted | success | error, metadata, multitask_strategy, kwargs: {}}
```
- **Yürütme (K10):** thread boşsa wait / stream istek sürecinde. Meşgulse `reject` (varsayılan) `thread_busy` (409);
  `enqueue` arka plana düşer, wait / stream ona bağlanır (yeniden bağlanmayla aynı: adımlar + son durum). Arka plan
  koşusu çalıştırma API'siyle aynı kuyrukta (kurtarılır), kurumun sınırı `background_runs_per_tenant`.
- **Onay (K12):** yazma aracı onay isterse koşu `interrupted`, thread `interrupted`; yeni girdi `thread_interrupted`
  (409). Devam yalnızca `command.resume` ile, aynı anahtarla; bekleyen işlem thread'in son koşusundan. Kurtarılan arka
  plan koşusunda bekleyen onay aynı işlem kimliğiyle `interrupted` olarak döner. `auto` kipinde de geçerlidir:
  sonucu bilinmeyen yazmadan sonra aynı thread'in sonraki koşusu, `wait` ve `stream` dahil, o araç için
  `interrupted` olabilir.
- **Koşu başına webhook (8d):** `webhook` kurumun kayıtlı ve etkin webhook adreslerinden biri olmalı (yoksa
  `webhook_not_registered`, 422; keyfi adrese gönderim yok — çıkış vekili ve imza aynı). O adres, olaya abone
  olmasa da bu koşunun `run.requires_action` / `run.completed` / `run.failed` olaylarını alır; abone ise bir kez.
- **Son kullanıcı (8d):** `metadata.user_id` (`[A-Za-z0-9._:-]{1,64}`, biçim dışı 422) koşu kaydına ve LiteLLM'e
  (`user`, kiracı önekiyle: LiteLLM'in son kullanıcı kimliği tüm sistemde ortaktır) gider; kırılım
  `GET /usage/end-users`.
- **Desteklenmeyen:** `interrupt` / `rollback` stratejileri, `checkpoint` / `checkpoint_id`,
  `interrupt_before` / `after`, `on_completion`, `after_seconds`, `if_not_exists` → 422.

Düz model adı (`strong` vb.) ajan koşusu değildir → `assistant_not_found`; yargıç ve soru önerisi
`/v1/chat/completions`'ı kullanır. Desteklenmeyen Agent Protocol alanı (thread, checkpoint, webhook...) → 422.

### Çalıştırmalar — `/v1/runs` (H6, ADR-046)

Müşterinin API anahtarıyla (portal / gömme anahtarı `forbidden`). Çalıştırmayı yalnızca başlatan anahtar görür.

```
POST /v1/runs   {model: "assistant:<kısa ad>[@vN]", input: "metin" | [{role: user|assistant, content}] (≤ 50),
                 metadata?: {collection_ids}, attachments?: [{name, content_b64}], max_tokens?,
                 user?: "[A-Za-z0-9._:-]{1,64}" (son kullanıcı, 8d), stream?: bool, background?: bool}
     varsayılan → 200 Run (bitene ya da onay gerekene kadar bekler)
     stream     → text/event-stream: run.created · run.step {run_id, step} · run.delta {run_id, delta} ·
                  run.requires_action | run.completed | run.failed  (her biri Run ya da parçası)
     background → 202 Run {status: queued}; sonra GET ile yoklanır
GET  /v1/runs/{id}                              → Run
POST /v1/runs/{id}/actions/{action_id}  {decision: approve|reject|edit|respond, args?, message?, stream?, background?}
     → çalıştırma aynı thread'den sürer (ADR-044); yanıt biçimi POST /v1/runs ile aynı
POST /v1/runs/{id}/cancel                       → Run {status: cancelled}
GET  /v1/runs/{id}/files/{file_id}              → üretilen dosya (Content-Disposition: attachment)

Run = {id, object: "run", model, status: AgentRunStatus (queued|running|requires_action|completed|failed|cancelled),
       created_at, output: {text, sources, steps, files: [{id, name, size, content_type}], action?} | null,
       required_action: {type: "approve_tool_call", action: {id, tool, arguments, expires_at, ...}} | null,
       error: {code} | null}
```

- **Hatalı koşunun adımları (CY2):** yazma yapılmış ya da cevapsız kalmış `failed` koşuda `output.steps` doludur;
  yazmasız hatada dolu ya da `null` olabilir. Dolu `output` `{text: "", sources: [], steps: [...], files: []}`
  biçimindedir. `error` yalnız `code` taşır.
- **Şema** (H20 adım 7c): gövdeler ve `Run` OpenAPI'de (`RunCreate`, `RunAction`, `RunOut`). Biçim hatası standart
  `validation_error` zarfıyla 422 (`details`: alan ve hata türü; girdi değeri yansıtılmaz). Kurumun dosya sınırları
  serviste denetlenir. Bilinmeyen alanlar yok sayılır.
- **`Idempotency-Key`** (8–200 karakter, `POST /v1/runs`): aynı API anahtarı, aynı `Idempotency-Key` ve aynı gövdeyle tekrar
  gelen istek yeni koşu açmaz; koşunun **güncel hâli** 200 ile döner (koşu sürüyorsa `running` / `queued`; akış
  istenmiş olsa da JSON). Farklı gövde `idempotency_key_reused` (422); koşu açılmadan önce ilk istek sürüyorsa
  `idempotency_in_progress` (409). Koşu açılamadıysa (doğrulama, kısıt) anahtar boşalır. 24 saat; kapsam API
  anahtarı başına (otonom görevde görev başına). Arka plan koşusunda anahtar ve koşu tek işlemde yazılır; tekrar, kurumun
  koşu sınırı doluyken de ilk koşuyu döner. Kayıtta yalnızca koşu kimliği (platformun `idempotency_keys` kaydı).

- **Yazma kipi** asistan tanımındaki `api_write`: `off` (varsayılan; yazma aracı yok) · `approve`
  (`requires_action`) · `auto` (`api_auto_tools` listesindekiler onaysız çalışır ve `mcp.auto_write` denetim
  kaydı bırakır; diğerleri onaylı). Onaylayan özne `api:<anahtar izi>`. İstisnalar: kurum kuralı onay istiyorsa araç
  onaya düşer. Yazmaya cevap gelmediyse ya da koşu yazma sırasında kesildiyse aynı thread'de o aracın sonraki yazması,
  araya istemcinin onayladığı ve başarıyla çalışan bir işlem girene kadar `requires_action` ister. `auto` kullanan
  istemci de bu durumu ele alır: `actions` ile karar verir ya da koşuyu iptal eder.
- `attachments` (en çok `api_run_files_max`, dosya başına `api_run_file_max_bytes`) kod çalıştırma açık asistanda
  sandbox'ın `input/` klasörüne konur.
- **Plan adımı** (PY; docs/07 › Planla-yürüt): plan modlu asistanda plan `output.steps` içinde **tek** `write_todos`
  adımıdır ve yerinde güncellenir (akışta her durum değişikliği aynı adlı `run.step`). Yürütülen her plan adımı ayrıca
  bir `sub_task:<beceri>` adımıdır. Biçim yalnızca ekleme; `todos[].content` ve `todos[].status` aynen:

  ```
  step = {tool: "write_todos", ok, arguments: {
            todos: [{content (≤ 200), status: pending|in_progress|completed,
                     id: "s<n>", skill: "<beceri kısa adı>" | "general", depends_on: ["s<n>", ...],
                     required: bool, outcome?: done|partial|failed|needs_user}],   (outcome yalnızca biten adımda)
            assumptions?: [metin]}}                                              (varsayım yoksa alan yok)
  step = {tool: "clarify", ok: true, arguments: {questions: [{question (≤ 200), default (≤ 200)}]}}   (en çok 3)
  ```

  `id` sunucunun verdiği kimliktir; başlamış adımın kimliği yeni adıma verilmez. `clarify` netleştirme turudur: tur
  soruları ve önerilen varsayılanları taşıyan cevapla `completed` biter, istemci cevabı ya da "devam" ile yeni koşu
  açar. Son kullanıcı (`user`) verilmemiş koşuda soru sorulmaz; varsayılanlar `assumptions`'a yazılır. Araç eşiğiyle
  plana yükseltilen koşuda, planlayıcı turun sonuçlarını görüyorsa soru sorulmaz: makul varsayım `assumptions`'a yazılır,
  koşu sürer. Aramaların hepsi boşsa plan adımı olmadan modelin bilgiyi bulamadığını söyleyen cevabı
  dönebilir. API'de alt asistanı olan asistanda
  soru sürebilir. Mühürlü kurulu ajanda adımın argümanları ayıklanır (aşağıda). `tool` açık metin alanıdır:
  bilinmeyen adı genel etiketle gösterin.
- **Plan onayı** (asistanda "Planı önce bana sor" açıksa): planlayıcıdan sonra, ilk adımdan önce `requires_action`;
  `action.tool = "write_todos"`, `action.arguments` yukarıdaki `write_todos` argümanlarıdır (biçim bugünkü, alanlar
  eklendi). `edit` kararında `args: {todos}` sunucuda yeniden doğrulanır: `content`, `skill`, `depends_on` ve mevcut
  maddenin `id`'si okunur; `status`, `outcome` ve `required` yok sayılır (sunucudan ve asistan tanımından). Zorunlu adım
  düşürülemez, metni değiştirilemez; geçmeyen düzenlemede plan yürütülmez ve karar `rejected` olur. Plan onayı yazma
  onayının yerine geçmez: adımdaki her yazma kendi `requires_action`'ını açar.
- **Süre:** senkron ve akış koşusunun en uzun süresi kurumun kısıtlarından `agent_max_turns × tool_call_timeout_s +
  delegate_timeout_s + plan_timeout_s` ve bir kod çağrısının farkıdır (`sandbox_queue_wait_s` + 60 + komut süresi, en
  çok 100, eksi `tool_call_timeout_s`; önerilen varsayılanlarla 2910 sn, CAK); istemci zaman aşımını buna göre ayarlar
  ya da `background: true` kullanır. Kod çalıştıran akışsız istek ve `/v1/runs` akışı bir çağrıda yaklaşık 4 dakika
  sessiz kalabilir; istemci ve vekil okuma süresi buna göre ayarlanır, uzun işte `background: true` önerilir.
- Arka plan çalıştırması (ADR-048; H20 adım 7b) DBOS kuyruğunda (`harness.runs`), `runs-worker` yürütür (kopya sayısı
  ölçeklenir, iş tek kopyaya düşer). İşçi düşerse çalıştırma kurtarılır ve kaldığı adımdan sürer. Kurtarılan
  çalıştırmada bekleyen bir onay varsa çalıştırma aynı işlemle `requires_action` döner: `action.id`, `arguments` ve
  `expires_at` değişmez, süre uzamaz. Kararla süren çalıştırma kurtarılırsa `output.steps` onaydan önceki adımları da
  içerebilir; istemci adımları yanıtlar arasında toplamaz, son yanıttakini esas alır. Verilmiş bir karar yalnızca kendi
  işlemine uygulanır, başka işleme geçmez.
  `expires_at` geçmişse karar (ret dahil) `mcp_action_expired` alır ve çalıştırma `failed` olur; `background: true` ile
  verilen kararda hata yanıtta değil, çalıştırmanın `error.code` alanındadır. Başlamış ama sonucu kaydedilmemiş yazma
  yeniden gönderilmez: adım `ok: false`, `error: "failed"` olur, cevap sonucun bilinmediğini söyler ve koşu `completed`
  bitebilir. `failed` biten çalıştırma (`error.code` ne olursa olsun) ve `output.action.status: "failed"` da yazmanın
  yapılmadığını göstermez. Yeni `POST /v1/runs` yeni bir iştir ve bu korumayı taşımaz; yinelemeden önce hedef sistemden
  kontrol edin. İşçi anahtarı yeniden doğrular: anahtar bu arada iptal edildiyse ya da kurum durdurulduysa `failed`
  (`error.code` doğrulama hatası).
  Senkron / akış çalıştırması istek sürecindedir; süreç düşerse ya da akışta istemci koparsa `failed`
  (`interrupted`). İstemci koparsa o ana kadar bildirilen adımlar `output.steps`'tedir; süreç düşerse `null` kalır, süren
  yazma görünmeyebilir.
  `RUNS_KEY_SECRET` verilmemiş kurulumda arka plan istenemez (`queue_disabled`). Onay süresi dolduysa karar
  `mcp_action_expired`.
- **Webhook** (ADR-048, ADR-100): kurumun adreslerine abone olduğu olaylarda POST. Gövde içeriksiz, zarf hepsinde
  aynı: `{id: "evt_…", type, created, data}`.
  - `run.requires_action`, `run.completed`, `run.failed`: `data: {run_id, status, model, tool?, error?}`; ayrıntı
    `GET /v1/runs/{id}`. `run.requires_action` her bekleyen işlem için ayrı bir olaydır: aynı `run_id` ile birden çok
    kez, farklı `id`'lerle gelebilir. Kurtarma aynı işlem için ikinci olay açmaz. Alıcı `run_id` ile değil olay
    `id`'siyle tekilleştirir; güncel işlemi `GET /v1/runs/{id}` › `required_action.action.id` ile okur.
  - `voice.call.outcome_recorded` (görüşme sonucu kaydedildi; yalnızca sonuç şeması açık asistanda ve kayıt koşulu
    tutunca): `data: {call_id}`; değerler `GET /v1/audio/calls/{call_id}/outcome` ile kurumun anahtarıyla. `id`
    görüşme başına sabittir.
  - **En az bir kez teslim:** bir olay için bir adrese tek teslim açılır; 2xx gelmezse yeniden denenir ve her deneme
    aynı `id` ve aynı `Idempotency-Key` ile gelir. Alıcı `id` ile tekilleştirmelidir.
  - **Deneme** (portaldaki "dene" düğmesi): adresin abone olduğu ilk olay, `data.test: true`, kimliği her denemede
    farklı; çalıştırma olaylarında `run_id: "test"`, görüşme sonucunda `call_id: "test"` (UUID değil). Alıcı 2xx ile
    karşılar, işlemez.
  - Başlıklar: `X-Hisar-Event`, `Idempotency-Key` (olay kimliği), `X-Hisar-Signature:
    t=<unix>,v1=<hex>` — `v1 = HMAC-SHA256(sır, t + "." + ham gövde)`; doğrularken zamanı 5 dakika içinde tut ve
    sabit zamanlı karşılaştır. 2xx dışı yanıt yeniden denenir (30 sn, 2, 8, 32 dk, ~2, ~8,5 sa; `webhook_retries`).

```python
import hashlib, hmac, time
def dogrula(sir: str, govde: bytes, baslik: str) -> bool:
    parca = dict(p.split("=", 1) for p in baslik.split(","))
    if abs(time.time() - int(parca["t"])) > 300:
        return False
    beklenen = hmac.new(sir.encode(), parca["t"].encode() + b"." + govde, hashlib.sha256).hexdigest()
    return hmac.compare_digest(beklenen, parca["v1"])
```

| Hata kodu | HTTP | Ne zaman |
|---|---|---|
| `run_not_found` | 404 | Çalıştırma yok ya da başka anahtarın |
| `run_not_waiting` | 409 | Çalıştırma bu işlem için onay beklemiyor (ör. karar zaten verildi) |

Bu uçlar ayrıca portal-api hata kodları tablosundaki `queue_unavailable`, `queue_disabled`, `file_not_found`,
`payload_too_large` ve `forbidden` kodlarını döner (her kod tek satırda, DZ4 adım 2).

| Hata kodu | HTTP | Ne zaman |
|---|---|---|
| `missing_api_key` | 401 | `Authorization: Bearer sk-...` yok |
| `invalid_api_key` | 401 | LiteLLM anahtarı tanımıyor veya engellenmiş |
| `key_not_bound_to_tenant` | 403 | Anahtar bir kiracı takımına bağlı değil, ya da takımı `metadata.tenant_id`'deki kiracının takımı değil (Z9) |
| `assistant_not_found` | 404 | Asistan yok ya da başka kurumun (portal asistan, sohbet, değerlendirme, görev uçları); `assistant:<slug>` ya da `agent:<kurulum>` bu kiracıda yok (pazaryeri kapalıysa kurulu ajan da yok) |
| `thread_exists` | 409 | Agent Protocol: bu kimlikle bir thread var (`if_exists: do_nothing` ile mevcut döner) |
| `thread_limit_reached` | 429 | Agent Protocol: anahtar başına thread sınırı (`threads_per_key`) |
| `thread_busy` | 409 | Agent Protocol: thread'de kuyrukta ya da süren koşu var (`multitask_strategy: reject`); `enqueue` ile sıraya alınır |
| `thread_interrupted` | 409 | Agent Protocol: thread onay bekliyor; yeni girdi yerine `command.resume` ile karar verilir |
| `thread_not_interrupted` | 409 | Agent Protocol: `command.resume` geldi ama thread onay beklemiyor |
| `run_active` | 409 | Agent Protocol: süren ya da kuyruktaki koşu silinmek istendi (önce iptal) |
| `webhook_not_registered` | 422 | Agent Protocol: koşunun `webhook` adresi kurumun kayıtlı ve etkin webhook adreslerinden biri değil |
| `installation_needs_config` | 409 | Kurulu ajan (`agent:<ad>`, MP): yapılandırma değerleri artık geçersiz; owner/admin değerleri yeniden kaydeder |
| `package_version_exists` | 409 | Operatör (MP): paketin içeriği değişti ama sürüm numarası artırılmadı (`make package-publish`) |
| `background_run_limit` | 429 | Kurumun arka plan koşusu sınırı (`background_runs_per_tenant`) dolu |
| `config_invalid` | 422 | Ajan yapılandırma değeri şemaya uymuyor ya da kiracıda yok (koleksiyon, bağlantı); `details` yalnızca alan adlarını taşır (HS 4b) |
| `request_token_limit_exceeded` | 400 | `max_tokens` kiracının çıktı tavanını aşıyor (`docs/11`) |
| `budget_exceeded` | 429 | Kurum aylık bütçesi ya da anahtar bütçesi doldu (ADR-030); ham LiteLLM mesajı aktarılmaz |
| `quota_exceeded` | 429 | LiteLLM hız sınırı (429) |
| `gateway_rejected` | 400 | Diğer LiteLLM ret durumları (ör. bilinmeyen model); ham LiteLLM mesajı aktarılmaz |
| `model_timeout` | 504 | Model zamanında yanıt vermedi (LiteLLM 408/504 ya da bağlantı zaman aşımı; ADR-031) |
| `context_too_long` | 400 | Konuşma + okunan dokümanlar modelin bağlam sınırını aşıyor (ham metin aktarılmaz; ADR-031) |
| `empty_answer` | 502 | Model yeniden denemelere rağmen cevap üretmedi (ADR-050, ADR-111); `/v1/runs` `failed` |

Ayrıca portal-api hata kodları tablosundaki `tenant_not_active`, `agent_busy` ve `gateway_unavailable` (her kod tek
satırda, DZ4 adım 2).

`content_blocked` hatası kural etiketini `details: [{field: "rule", issue: "TCKN"}]` ile taşır (katalog etiketi
ya da kurumun kendi kalıbının adı; kelime listesinde yalnızca `"word"` — kelimenin kendisi asla). Engelin tarafı
biliniyorsa `rule` satırından sonra `{field: "side", issue: "input" | "output"}` gelir (`input`: kullanıcının iletisi,
`output`: asistanın cevabı ya da araç argümanı; KSD). Değer kümesi kapalıdır; `side` isteğe bağlıdır: taraf
bilinmediğinde (eski biçimli koruma iletisi, LiteLLM içerik filtresi) satır yoktur, istemci yokluğu "bilinmiyor" diye
okur. Kurum koruma profilinde engelin tarafı için ret metni yazdıysa (KYR; mesaj engelinde "Mesaj engellendiğinde",
cevap engelinde "Cevap engellendiğinde" metni, boşsa mesaj metni) `message` o metindir (tek satır, en çok 500 karakter)
ve `details`'in sonuna `{field: "message", issue: "tenant"}` işareti gelir; istemci kurumun metnini yalnızca bu işaret
varken son kullanıcıya gösterir. Metin yalnızca geçidin kendi engel yanıtlarından gelir (400, akış hata çerçevesi,
`content_filter` bitişli akışsız yanıt); akış içindeki sentetik içerik işaretinde `message` sabit metindir, işaret
yoktur (ADR-104 Ek 6 madde 4). İşaret yoksa `message` bugünkü sabit metindir; metin `details`'e yazılmaz. Kod ve
HTTP durumu aynıdır. Aynı `details` ve `message` akışın hata olayında da gelir. Hata gövdesindeki
`request_id` kullanıcının gördüğü referans kodudur; portal-api kendi kimliğini `x-request-id` ile agent-service'e
geçirir (agent-service 32 onaltılık biçimdeki gelen kimliği korur), iki servisin logu ve koşu özeti aynı kodu taşır.
Asistan cevabında `metadata.steps[].error` başarısız adımın nedenidir (`unreachable` | `tool_error` | `timeout` |
`failed` | `policy_denied` — kurum kuralı engelledi, `message`: kural adı ve mesajı, gömülü pencerede yok; bağlı
sistemin ham hatası aktarılmaz) ve doküman araması ya da okuması bu koşuda koştuğu hâlde dayanak bulunamadığında
`metadata.not_found = {reason: no_match|no_collections, collections[]}` (koleksiyon adları yalnızca portal sohbet
anahtarında). `failed` yazma adımında işlemin yapılmadığı anlamına gelmez; kesilen arka plan koşusunda sonuç bilinmiyor
olabilir. `message` insan içindir, metni değişebilir ve her adımda gelmez (mühürlü ajanda yoktur); istemci metne göre
karar vermez. Aramasız turda `metadata.steps` ve `metadata.sources` boş olabilir, `metadata.not_found` gelmez.
`metadata.not_found` cevabı değiştirmez ve cevabın içeriği hakkında bir şey söylemez: modelin metni aynen döner, alan
yalnız aramanın kaynak bulmadığını bildirir. `always` kipinde ön arama her turda koştuğu için selamlaşmada da
gelebilir.
Asistanın arama kipi (`definition.retrieval_mode`, RM) dış API'de alan değildir:
`/v1/chat/completions`, Agent Protocol ve `/v1/runs` istek ve yanıt şemasına yeni alan eklenmez.

**Kısıtlar** (`docs/11-kisitlar.md`): istek başına 100.000 girdi / 8.000 çıktı
tokeni, 8 tur, kiracı başına 3 eşzamanlı ajan. Aşımda
`request_token_limit_exceeded` döner — kesilmiş cevap değil.


## Asistan tanımı şeması

```yaml
slug: contract-review
name: Sözleşme inceleme asistanı
description: Yüklenen sözleşmelerde riskli maddeleri ve süreleri çıkarır
model: strong
temperature: 0.2
system_prompt: |
  Sen bir sözleşme analiz asistanısın. Yalnızca verilen dokümanlardaki bilgiye
  dayan. Emin olmadığın konuda "dokümanda bulunamadı" de. Her iddian için
  madde numarası ve sayfa referansı ver.
knowledge_bases:
  - collection_id: <uuid>
tools:
  - search_documents
  - get_document
  - calculate
output_format: markdown
max_tool_calls: 8
```

Katalog şablonlarında `knowledge_bases` boştur; müşteri çatallarken doldurur.

Yerleşik araçlar (`tools`): `search_documents`, `list_documents`, `get_document`, `calculate`, `web_search`,
`create_presentation`; başka ad `validation_error` (422). `web_search` (WA, ADR-107) internette arar; koşuda yalnızca kurulum (`WEB_SEARCH_ENABLED`,
`/auth/me` › `features.web_search`) ve kurum ayarı (`web_search_allowed`) açıkken verilir, kapalıyken tanımda kalır
ama etkisizdir. Şablondan türetilen asistanda araç listesi değişirse (ör. `web_search` eklenirse) "doğrulanmış şablon"
rozeti düşer (`verified: false`). Kök ve demo şablonlarında `web_search` yoktur. `create_presentation` (SM) kurumun
sunum şablonuyla düzenlenebilir .pptx üretir; asistan başına seçilir, varsayılan kapalı. Koşuda yalnızca kurulumda
sunum motoru açıkken (`/auth/me` › `features.presentations`) ve dosya teslim kanalı varken verilir; kapalıyken tanımda
kalır ama etkisizdir. Grafik ayrı bir araç değildir.

**Görüşme sonucu şeması** (`outcome`, ADR-100, GS): asistanın görüşmeden sonra kaydedeceği alanlar. Varsayılan kapalı;
yoksa tanımda alan yoktur (parmak izi değişmez). Şablonla taşınır.

```yaml
outcome:
  enabled: true                      # kapalıyken hiçbir görüşmede sonuç çıkarılmaz
  name: cozum-merkezi-memnuniyet     # kısa ad (3–50; küçük harf, rakam, tire)
  record_when: {field: anket_onayi, equals: evet}   # isteğe bağlı: yalnızca bu değerde yazılır
  fields:                            # 1–20 alan; key: ^[a-z][a-z0-9_]{0,39}$, tekil; description ≤ 200 (modele gider)
    - {key: anket_onayi, type: choice, rule: {values: [evet, hayir]}, description: Katılmayı kabul etti mi}
    - {key: genel_puan, type: integer, rule: {min: 1, max: 10}, description: Genel memnuniyet puanı}
    - {key: genel_neden, type: text, rule: {max_length: 200}, description: Puanın nedeni}
    - {key: soz_tarihi, type: date, rule: {min_days: 0, max_days: 30}, description: Ödeme sözü günü}
    - {key: geri_arama, type: datetime, rule: {business_hours: ["09:00", "18:00"]}, description: Geri arama zamanı}
    - {key: soz_tutari, type: money, rule: {currency: TRY, min: 1}, description: Söz verilen tutar}
    - {key: aranmali, type: boolean, description: Geri aranmalı mı}
```

Türler ve kuralları: `integer` {min, max} · `choice` {values: 2–20, değer ≤ 40} · `boolean` · `text` {max_length 1–500} ·
`date` {min_days, max_days: görüşme gününe göre ±366} · `datetime` {aynı + business_hours ["SS:DD", "SS:DD"]} ·
`money` {currency ISO 4217 (varsayılan TRY), min, max}. Kayıt koşulu yalnızca `choice`, `boolean` ya da `integer` alana
bağlanır ve değeri alanın kuralına uyar. Kural dışı tanım `validation_error` (422).

**Koruma** (`guard_profile`, `semantic_guard`; KS, K1): asistanın koruma profili (kurumun profil kimliği; boş → kurum
varsayılanı) ve anlamsal denetim (boş ya da `true` → açık; `false` → yargıç çağrılmaz, profilin anlamsal kategori ve
konuları uygulanmaz, KVKK ve kelime / kalıp kuralları sürer). Varsayılanlarda tanımda alan yoktur (parmak izi
değişmez). Şablonla taşınmaz (`template_invalid`), şablon güncellemesi kurumun seçimini korur. Profil bu kurumda
olmalı (`guard_profile_not_found` 404); kurum tabanı anlamsal kategori zorluyorken `semantic_guard: false`
`guard_semantic_required` (409; `details[]` `{field: semantic_guard, issue: <kategori>}`). Taban sonradan anlamsal
kategori kazanırsa kayıtlı asistan bozulmaz: taban her durumda uygulanır, sonraki kayıtta anahtar açılmalıdır.
Silinmiş profile bağlı kalan asistan kurum varsayılanıyla çalışır ve `hisar_dangling_references{reference=
"assistants.guard_profile"}`'a sayılır.

**Koruma kapalı** (`guard_enabled`; KYR, ADR-104 Ek 6 madde 5 a): boş ya da `true` → açık; `false` → bu asistanda
profil kuralları (kategori, kişisel veri, kelime / kalıp, konu) ve ret metni uygulanmaz, kurum tabanı yine uygulanır.
Varsayılanda tanımda alan yoktur (parmak izi değişmez); şablonla taşınmaz (`template_invalid`), şablon güncellemesi
kurumun seçimini korur. `false` iken `guard_profile` dolu ise `validation_error` (422, "Koruma kapalı asistanda profil
seçilemez."); `semantic_guard` yok sayılır, tabanın anlamsal kilidi (`guard_semantic_required`) kapatmayı engellemez.
Yetki asistanı düzenleme yetkisidir (`studio.assistants.manage` ya da `düzenler` kademesi); ayrı koruma izni
istenmez. Gövdeden gelen taslakta yalnızca izin geçerlidir: taslakla deneme (`POST /assistants/preview/chat*`,
`POST /assistants/{id}/chat*` `draft`) ve formdaki taslakla değerlendirme (`POST /assistants/{id}/eval/runs` `draft`,
hedef `draft`) `guard_enabled: false` taşıyorsa ayrıca `studio.assistants.manage` ister, yoksa `forbidden` (403);
değerlendirme koşusu açılmaz. Denetim kaydında `assistant.created` ve `assistant.updated` `detail`'i `guard_enabled`
(bool) taşır. Kapalıdan açığa dönüşte koruma alanları yeni seçim gibi denetlenir (tabanın anlamsal kilidi dahil).

## Hata biçimi

```json
{"error": {"code": "collection_not_found", "message": "...", "request_id": "..."}}
```

`request_id` Langfuse iz kimliğiyle aynıdır; destek talebinde bu referans istenir.

Kural (ADR-095): **502** üst servise ulaşılamadı ya da bozuk yanıt (`<servis>_unavailable`), **503** özellik bu
kurulumda kapalı ya da yapılandırılmamış (`<servis>_disabled`), **504** üst servis zaman aşımı (`model_timeout`,
`api_timeout`). Her kod tek HTTP durumu taşır; iki anlam taşıyan kod ikiye bölünür.

### Dış sözleşme değişiklikleri

Dış API'nin (API anahtarıyla ya da gömme belirteciyle çağrılan uçlar: genel ses / RAG API'si, `/v1/*`, Agent
Protocol, gömülü sohbet) sürüm notu bu bölümdür (ADR-099; kural ANAYASA §13 › Uç nokta). Hata kodu, HTTP durumu, değer
kümesi ve alan adı değişiklikleri aynı tabloda. Yanıtta yeni değer hemen döner, eski değer için eşanlamlı dönüş
tutulmaz; kaldırılan ya da yeniden adlandırılan istek değeri bir sürüm eşanlamlı kabul edilir (ANAYASA §15'te kaldırma
koşuluyla; model kataloğu adları hariç, ADR-099 ek 1: eski model adı başka modeli göstermez, emekli ad `model_retired`
410 döner — aşağıda "Model emekliliği"). Geçiş sütunu ADR-099 ile eklendi; boş olan önceki satırlar ADR-095
kuralındadır (eşanlamlı dönüş yok).

| Tarih | Eski kod / durum / değer | Yeni kod / durum / değer | Etkilenen uç | Geçiş |
|---|---|---|---|---|
| 2026-11-23 | `queue_unavailable` 503 (kurulumda kapalı) | `queue_disabled` 503 | `POST /v1/audio/batches` ve toplu iş uçları, portal toplu iş uçları |
| 2026-11-23 | `queue_unavailable` 502 (arka plan kapalı) | `queue_disabled` 503 | `POST /v1/runs` (`background: true`) |
| 2026-11-23 | `queue_unavailable` 503 (görüşme kaydı kapalı) | `call_records_disabled` 503 | voice-service iç ucu `POST /internal/voice/calls` |
| 2026-11-23 | `api_bridge_unavailable` 503 (kurulumda kapalı) | `api_bridge_disabled` 503 | portal REST API bağlantısı uçları |
| 2026-11-23 | `browser_unavailable` 409 (alan adı yok, sınır küçük) | `browser_not_configured` 409 | tarayıcı aracı (sohbet adımı), sandbox-service `POST /v1/sessions` |
| 2026-11-23 | `browser_unavailable` 409 (kurulumda kapalı) | `browser_disabled` 503 | sandbox-service `POST /v1/sessions` |
| 2026-11-23 | `validation_error` 409 (kimlik kipi) | `mcp_identity_mode_mismatch` 409 | `PUT /mcp/connections/{id}/credentials`, kişisel hesap bağlama |
| 2026-11-23 | `validation_error` 413 | `payload_too_large` 413 | sandbox-service tarayıcı MCP ucu |
| 2026-11-23 | `api_call_invalid` 403 (yıkıcı işlem) | `mcp_destructive_tool_blocked` 422 | api-bridge araç çağrısı |
| 2026-11-23 | `not_found` 404 ("Asistan bulunamadı") | `assistant_not_found` 404 | asistan içgörüsü, sohbet, görev, studio uçları |
| 2026-11-23 | `sandbox_unavailable` 503 | `sandbox_unavailable` 502 | kod çalıştırma (sohbet adımı) |
| 2026-11-23 | `speech_unavailable` 503 (rol / kayıt defteri / depo yok) | `speech_disabled` 503 | `/v1/audio/*`, portal ses uçları |
| 2026-11-23 | `speech_unavailable` 503 (ses modeline ulaşılamadı) | `speech_unavailable` 502 | akışlı seslendirme |
| 2026-11-23 | `watermark_unavailable` 503 (tanımlı değil) | `watermark_disabled` 503 | seslendirme ve filigran okuma uçları |
| 2026-11-23 | `watermark_unavailable` 503 (ulaşılamadı) | `watermark_unavailable` 502 | seslendirme ve filigran okuma uçları |
| 2026-11-23 | `voice_engine_unavailable` 503 | `voice_engine_unavailable` 502 | kurum sesiyle seslendirme |
| 2026-11-23 | `gateway_rejected` LiteLLM'in durumu (401 dahil) | `chat_model_not_allowed` 403 (401 / 403; iptal edilmiş ya da engellenmiş anahtar da olabilir), `gateway_rejected` 400 (kalan 4xx) | agent-service (`/v1/chat/completions`, Agent Protocol, `/v1/runs`), portal sohbeti |
| 2026-11-23 | `gateway_rejected` 502 (akış yarıda kesildi) | `gateway_unavailable` 502 | agent-service akışları |
| 2026-11-24 | `metadata.not_found` dayanak bulunamayan her turda; aramasız turda da sabit "bulunamadı" cevabı | `metadata.not_found` yalnızca doküman araması / okuması koşmuş turda; aramasız turda modelin cevabı döner. Akışta, arama öncesi ilk ileti tutulurken bir kez `step_started` (`kind: "general"`, ardından `step` gelmeyebilir); araç çağrısıyla biten iletinin metni akmaz | `POST /v1/chat/completions` (akışlı ve akışsız), Agent Protocol `/runs/wait` · `/runs/stream`, `POST /v1/runs` |
| 2026-11-23 | `gateway_rejected` 400 (biçimsiz ileti: bilinmeyen rol, rolsüz ileti, bozuk araç çağrısı; bağlamı bilinen düz model) | `validation_error` 422 (modele gitmeden) | agent-service `/v1/chat/completions` |
| 2026-11-23 | `gateway_rejected` 400 (bütçe aşımı 400 ile) | `budget_exceeded` 429 | agent-service |
| 2026-11-23 | koruma kuralı ve bağlam aşımı ipucu ayrımı yalnızca agent-service'te | aynı eşleme toplu analiz ve ses uçlarında da (`content_blocked` 400, `context_too_long` 400) | `/v1/audio/*`, toplu analiz |
| 2026-11-23 | iç servisin kodu ve durumu aynen | izin tablosundaki kod tablodaki durumla; tanınmayan kod ya da iç servisin 5xx'i `assistant_unavailable` / `api_bridge_unavailable` / `sandbox_unavailable` 502 | portal sohbeti (koşu başlamadan gelen `model_timeout` dahil), REST API bağlantısı (api-bridge'in `api_timeout`, `api_unreachable` kodları dahil), kod çalıştırma ve tarayıcı |
| 2026-11-23 | litellm-admin elle gövde (`request_id` yok), bozuk JSON 400 | ortak hata biçimi, bozuk JSON `validation_error` 422 | litellm-admin (yalnızca portal-api'nin iç çağrısı) |
| 2026-11-23 | `mcp_url_not_public` 422 | `url_not_public` 422 | `POST /mcp/connections`, API bağlantısı, OAuth istemcisi uçları |
| 2026-11-23 | `mcp_url_unresolvable` 422 | `url_unresolvable` 422 | aynı uçlar |
| 2026-11-23 | `validation_error` 422 (webhook adresi iç / özel ağda ya da genel ad değil) | `url_not_public` 422 | `POST /tenants/me/webhooks` |
| 2026-11-23 | webhook adresinde `.home`, `.intranet`, `.corp`, `.test`, `.invalid`, `.example`, `.arpa` son ekleri ve geçersiz ad biçimi (ör. rakamlı üst düzey ad) kabul | `url_not_public` 422 (yeni ret) | `POST /tenants/me/webhooks` |
| 2026-11-23 | `Idempotency-Key` doğrulanmadan kabul (8 karakterden kısa da) | `validation_error` 422 (8–200 karakter dışı) | `POST /v1/tasks/{tenant_id}/{task_id}/trigger`, `…/trigger/{token}` |
| 2026-11-23 | `search_unavailable` 502 (rag-service arama metnini reddetti, 422) | `validation_error` 422 (adımın `error`'u yine `failed`; modele giden ileti "Arama metni geçersiz") | `search_documents` aracı (agent-service iç hatası; harness tek rag istemcisine geçti) |
| MY sürümü | `chat_model_not_allowed` 403 (düz model adı beklemedeki ya da emekli bir kurum modelinin, `customer = true`) | `model_disabled` 503 (beklemede: kapalı / bakımda), `model_retired` 410 (emekli; yerine geçen modelin adı `error.details[0].issue`'da ve mesajda); ikisi de geçide gitmeden | agent-service `POST /v1/chat/completions` düz model adı (akışlı ve akışsız), portal sohbetinin düz model çağrısı | yanıtta hemen; model adı için eşanlamlı yok (ADR-099 ek 1) |
| 2026-11-23 | koruma kuralı türü `kelime` / `kalip`, merkezi sözlük alanı `kisaltma` … `kelime` kabul | `validation_error` 422; yeni değerler `keyword` / `pattern` ve `abbreviation`, `organization`, `finance`, `law`, `unit`, `technology`, `word` (kayıtlı veri göç 0108'de çevrildi) | `PUT /guardrails`, `POST /guardrails/preview`, ops `POST` / `PUT /ops/voice/lexicon` |
| SON sürümü | ses kimliği `varsayilan` | `default` | `POST /v1/audio/speech` `voice` (istek; alan boşken kullanılan varsayılan da), `GET /v1/audio/voices` `voices[].id`, `POST /v1/audio/detect` `matches[].voice` | istekte bir sürüm eşanlamlı (`voice="varsayilan"` `default` olarak kabul edilir; ANAYASA §15 madde 35); yanıtta hemen |
| SON sürümü | duygu `olumlu` / `notr` / `olumsuz` | `positive` / `neutral` / `negative` | `GET /v1/audio/batches/{id}` `items[].sentiment`, `GET /v1/audio/batches/{id}/results.csv` `duygu` sütunu | yanıtta hemen (kayıtlı veri göçle çevrildi) |
| SON sürümü | tını `kadin` / `erkek` | `female` / `male` | `GET /v1/audio/voices` `voices[].gender` | yanıtta hemen |
| SON sürümü | ses etiketi `cagri_merkezi` / `duyuru` / `anlatim` | `call_center` / `announcement` / `narration` | `GET /v1/audio/voices` `voices[].tags` | yanıtta hemen |
| Q4 sürümü | `hisar-qwen3.8-27b` açık (geçide gider) | `model_disabled` 503 (beklemede, deneme süresince); yeni açık model `hisar-qwen4-35b-a3b` | agent-service `POST /v1/chat/completions` düz model adı (akışlı ve akışsız), portal sohbetinin düz model çağrısı; geçidin doğrudan uçları (`/v1/completions`: LiteLLM'in 401'i; `/v1/models` listesinde yok) | yanıtta hemen; eşanlamlı yok, eski ad yeni modeli göstermez (ADR-099 ek 1); istemci `hisar-qwen4-35b-a3b`'ye geçer |
| 2026-12-09 | `functions` / `function_call` (eski OpenAI araç alanları) LiteLLM'e geçiyordu | 422 `validation_error`; yerine `tools` / `tool_choice` | `POST /v1/chat/completions` (düz model adı) | yok — güvenlik (ENGEL atlatılıyordu, KS); TL kararı `docs/denetim/2026-12-09-tl-karar-KS-functions.md` |
| 2026-12-10 | `content_blocked` 400 `details`: yalnızca `{field: "rule"}`; düz model akış hatası çerçevesi `message`: `Content blocked: <ETİKET>` | `details`'e isteğe bağlı `{field: "side", issue: "input" \| "output"}` (`rule`'dan sonra; kod, durum ve `message` aynı); çerçeve `message`: `Content blocked: <ETİKET> (<input\|output>)` | agent-service (`POST /v1/chat/completions` akışlı ve akışsız, Agent Protocol, `POST /v1/runs`), `/v1/audio/*`, toplu analiz; çerçeve yalnızca `POST /v1/chat/completions` düz model adı, `stream: true` + araçlı | yanıtta hemen; ekleme türünde: `side` satırını bilmeyen istemci yok sayar; çerçeveyi `Content blocked` önekinden tanıyan istemci etkilenmez, `message`'ı tam metinle karşılaştıran istemci önek denetimine geçer |
| 2026-12-10 | gömülü sohbet akış ortası `error` çerçevesi yalnızca `{type, code}` | çerçeveye isteğe bağlı `details: [{field: "side", issue: "input" \| "output"}]` (yalnızca koruma engelinin tarafı; `code` aynı, `rule` ve `message` çerçevede yok) | `POST /embed/v1/chat/stream` | yanıtta hemen; ekleme türünde: `details`'i bilmeyen istemci yok sayar |
| 2026-12-10 | sohbet adımı araç adları (`steps[].tool`) içinde `current_time` yok; saat bilgisi modele gizli notla gidiyordu | `steps[].tool = "current_time"` (yeni değer, `arguments: {}`); saat yalnızca bu araçla | agent-service (`POST /v1/chat/completions` `metadata.steps[]`, Agent Protocol, `POST /v1/runs`), gömülü sohbet akışı (`POST /embed/v1/chat/stream` `step {tool, ok}`) | yanıtta hemen; ekleme türünde: `tool` açık metin alanı, bilinmeyen aracı genel etiketle gösteren istemci etkilenmez |
| 2026-12-10 | `content_blocked` 400 `message`: her zaman sabit metin; düz model akış hatası çerçevesi `message`: `Content blocked: <ETİKET> (<input\|output>)` | kurum koruma profilinde engelin tarafı için ret metni yazdıysa (KYR) `message` o metin (tek satır, ≤ 500) ve `details`'in sonuna `{field: "message", issue: "tenant"}`; yoksa bugünkü sabit metin, işaret yok. Çerçeve `message`'ına aynı koşulda `: <metin>` eki (`Content blocked: <ETİKET> (<input\|output>): <metin>`). Kod ve HTTP durumu aynı | agent-service (`POST /v1/chat/completions` akışlı ve akışsız, Agent Protocol, `POST /v1/runs`), `/v1/audio/*`, toplu analiz; gömülü sohbet akışsız ve akış öncesi hata gövdesi (`POST /embed/v1/chat`, `POST /embed/v1/chat/stream`); çerçeve eki yalnızca `POST /v1/chat/completions` düz model adı, `stream: true` + araçlı | yanıtta hemen; `message`'ı tam metinle karşılaştıran istemci kodu (`code`) ya da işareti denetler; kurumun metnini yalnızca işaret varken gösterin. Çerçeveyi `Content blocked` önekinden tanıyan istemci etkilenmez |
| 2026-12-10 | gömülü sohbet akış ortası `error` çerçevesi `{type, code, details?}` (`details` yalnızca `side`) | işaretli koruma engelinde çerçeveye `message` (kurumun ret metni) ve `details`'e `{field: "message", issue: "tenant"}`; işaretsiz engelde çerçeve aynı | `POST /embed/v1/chat/stream` | yanıtta hemen; ekleme türünde: `message`'ı bilmeyen istemci yok sayar. Hisar penceresi (`frame.js`) metni aynen gösterir |
| 2026-12-10 | `/v1/guard/check` `action`: `allow \| flag \| mask \| block`; `topics[].action`: `off \| flag \| block` | `action`'a ve `topics[].action`'a `redirect` (KYR, ADR-104 Ek 6: profil konusunda "Yönlendir"; yalnızca `side: input`; `categories[].action`'da dönmez). Kurumun talimat metni dönmez | `POST /v1/guard/check` | yanıtta hemen; değer kümesini sabit listeyle karşılaştıran ya da katı enum üreten istemci `redirect`'i ekler (engel değil, metin geçer) |
| 2026-12-10 | `/v1/guard/check` `refusal`: engelde profilin tek ret cümlesi (iki tarafta aynı) | `refusal` tarafa göre: `side: input`'ta mesaj metni, `side: output`'ta cevap metni (boşsa mesaj metni) | `POST /v1/guard/check` | yanıtta hemen; alan adı ve tipi aynı; cevap metni yazılmamış profilde değer değişmez |
| 2026-12-10 | `safe: false` / `flagged: true` yalnızca işaretlenen ya da engellenen konu, kategori ve engel kuralında | yönlendirme konusu yakalandığında da `safe: false`, `/v1/moderations` `flagged: true` (izle kipinde de) | `POST /v1/guard/check`, `POST /v1/moderations` | yanıtta hemen; `flagged`'i engel sayan istemci `/v1/guard/check` `action`'a bakmalı (yönlendirmede metin geçer) |
| 2026-12-18 | plan adımı `write_todos` `arguments: {todos: [{content, status}]}`; `steps[].tool` içinde `clarify` yok | `todos[]` maddelerine isteğe bağlı `id`, `skill`, `depends_on`, `required`, `outcome`; adıma isteğe bağlı `assumptions`; yeni `steps[].tool = "clarify"` (`arguments: {questions: [{question, default}]}`); plan onayı istemi (`required_action.action.arguments`) aynı eklerle. `edit` kararı yeniden doğrulanır (geçmeyen düzenleme `rejected`, `status` / `outcome` / `required` yok sayılır) | agent-service (`POST /v1/chat/completions` `metadata.steps[]`, Agent Protocol, `POST /v1/runs` `output.steps` ve `run.step`, `POST /v1/runs/{id}/actions/{action_id}`), gömülü sohbet akışı (`step {tool, ok}`: yalnızca `clarify` adı; pencerede `assumptions`, `questions` ve gözden geçiricinin yeniden yazdığı madde metni gitmez) | yanıtta hemen; ekleme türünde: `content` / `status` aynı, bilinmeyen alanı ve aracı yok sayan istemci etkilenmez. Senkron koşu tavanı varsayılanla 2700 sn (yukarıda › Çalıştırmalar › Süre) |
| 2026-12-19 | `steps[].tool` içinde `create_presentation` yok; `files` yalnızca kod çalıştırma çıktısı | yeni `steps[].tool = "create_presentation"` (`arguments: {}`; slayt yapısı ve metni adımda yok; hata `ok: false`, `error: failed \| timeout`); üretilen .pptx `files[]` içinde (`content_type` `application/vnd.openxmlformats-officedocument.presentationml.presentation`, indirme `GET /v1/runs/{id}/files/{file_id}`, pencerede `GET /embed/v1/files/{id}`); asistanda grafik skill'i seçiliyse cevap metninde ```` ```hisar-chart ```` bloğu olduğu gibi döner (pencere gizler) | agent-service (`POST /v1/chat/completions` `metadata.steps[]` / `metadata.files`, Agent Protocol, `POST /v1/runs` `output.steps` / `output.files` ve `run.step`), gömülü sohbet akışı (`step {tool, ok}`, `files`) | yanıtta hemen; ekleme türünde: alanlar ve biçim aynı, bilinmeyen aracı ve dosya türünü yok sayan istemci etkilenmez |
| LHR sürümü | `POST /v1/completions` açık (LiteLLM doğrudan; dizi istemde 400 / 500 (sağlayıcıya göre)) | uç dışarıya kapalı: Traefik 403 (düz metin, JSON gövdesi yok; OpenAI istemcisi `PermissionDeniedError` görür) | `POST /v1/completions` (`api.*`) | yok — harcama kaydı 65,1 gün = sistemin tüm ömrü, kurum kullanımı 0; erişim logu 6,3 gün, 401 dışı istek 0 (TL istisnası 2026-12-20, kayıt `docs/denetim/2026-12-20-lhr.md` §13; ADR-104 madde 11 eki); yerine `POST /v1/chat/completions` (düz model adı, `messages: [{"role": "user", "content": "<istem>"}]`) |
| GR sürümü | düz model yolunda resim parçası geçide gidiyordu, görmesi kapalı model sunucusu reddediyordu: `gateway_rejected` 400 (adım 0 geri doğrulaması: `data:` resim 400 "At most 0 image(s)"; ses / video parçası aynı kip sınırından 400); öteki parça türleri ve adresler model sunucusuna geçiyordu, kararı sunucu veriyordu | resim kabul: `data:image/(png\|jpeg\|webp);base64,` adresi temizlenip modele gider (200). Kurum anahtarı kapalı 403 `image_input_not_allowed`; görmesiz model 422 `image_input_unsupported`; biçim (adres `data:` değil ya da tür dışı, `image_url` dize, resim `user` dışı iletide, `text` / `image_url` dışı parça: `input_audio`, `file`, `video_url`, `refusal` …), sayı, bayt ve okunamayan resim 422 `validation_error` (`details[].issue`); çözme kapasitesi dolu 429 `rate_limited`; hepsi modele gitmeden. Yalnızca metin parçalı dizi aynı | `POST /v1/chat/completions` düz model adı (akışlı ve akışsız; akışta hata akış başlamadan) | yanıtta hemen; eşanlamlı yok. Adresteki resmi istemci indirip `data:` adresine çevirir; ses / video / dosya parçası gönderen istemci 400 yerine 422'ye göre davranır |
| GR sürümü | asistan yolunda parça dizisi içerikli `user` / `assistant` iletisi sessizce atılıyordu (son ileti diziyse 422 `validation_error` "Son ileti kullanıcıdan gelmeli"; önceki iletiler geçmişten düşüyordu) | iletinin metin parçaları okunur (satır sonuyla birleşir), resim `[resim n]` yer tutucusu ve ana modele temizlenmiş resim olarak gider; resim kuralı ve hata kodları düz model yolundakiyle aynı (403, 422, 429) | `POST /v1/chat/completions` `assistant:<slug>`, `agent:<kurulum>` (akışlı ve akışsız) | yanıtta hemen; anlam değişikliği: dizi içerikli geçmiş artık modele girer, cevap ve `usage` değişebilir. Dizi içeriği bilerek gönderip yok sayılmasına dayanan istemci içeriği dizeye çevirir |
| GR sürümü | düz model yolunda `mm_processor_kwargs`, `media_io_kwargs`, `chat_template`, `chat_template_kwargs`, `vllm_xargs`, `extra_body` geçide gidiyordu (adım 0 ölçümü: ilk üçü ve `extra_body.mm_processor_kwargs` `gateway_rejected` 400, `vllm_xargs` 200 etkisiz; `chat_template_kwargs` ölçülmedi, model sunucusuna geçen uzantı) | 422 `validation_error`, `details: [{"field": "<alan>", "issue": "not_supported"}]`, resimsiz istekte de; modele gitmeden | `POST /v1/chat/completions` düz model adı (asistan yolu gövde alanlarını modele geçirmez, değişmez) | yanıtta hemen; eşanlamlı yok — güvenlik (resim piksel tavanı ve sohbet şablonu atlatılırdı; security koşul 4). Düşünme seviyesi için standart `reasoning_effort` |
| CY sürümü | `api_write: auto`: `api_auto_tools` listesindeki araç her çağrıda onaysız çalışır; kurtarılan arka plan koşusu yarım kalan yazmayı yeniden gönderebilirdi | yarım kalan yazma yeniden gönderilmez, adım `ok: false`, `error: "failed"` (sonuç bilinmiyor). Aynı thread'de o bağlantı ve aracın sonraki yazması, araya istemcinin onayladığı ve başarıyla çalışan bir işlem girene kadar onay ister: `requires_action` / Agent Protocol `interrupted`. Alan, kod ve HTTP durumu aynı. Yazmada cevap gelmezse adım `ok: false`, `error: "timeout"` olur; aynı thread'de o aracın sonraki yazması, araya istemcinin onayladığı ve başarıyla çalışan bir işlem girene kadar `auto` kipinde de onay ister. Karttaki isteğe bağlı `outcome_unknown_before: true` önceki denemenin sonucunun bilinmediğini söyler. Yazma yapılmış ya da cevapsız kalmış koşu hata alırsa kod ve HTTP durumu aynı kalır; yanıt `x-should-retry: false` başlığını ve `error.details` içinde `{field: "write", issue: "done" \| "no_reply"}` satırını taşır (akışlı `/v1/runs`'ta satır yok, bilgi `run.failed` ve `GET /v1/runs/{id}` `output.steps`'te; Agent Protocol `__error__` yalnız kod taşır). `failed` koşuda `output` artık `null` yerine nesne olabilir | `POST /v1/runs` (`background: true`) ve kararla süren arka plan koşusu; Agent Protocol arka plan koşusu ve aynı thread'in sonraki `/runs`, `/runs/wait`, `/runs/stream` koşuları; abone olunan `run.requires_action` webhook'u; `POST /v1/chat/completions` (akışlı ve akışsız), senkron ve akışlı `POST /v1/runs`, `POST /v1/runs/{id}/actions/{action_id}`, Agent Protocol `/runs/wait` ve `/runs/stream`, gömülü sohbet (`pending_action`) | yanıtta hemen; eşanlamlı yok. Yalnız `auto` kullanan istemci de `requires_action`'ı ele alır (karar ver ya da iptal et). `failed` ya da `timeout` adımı "yapılmadı" sayıp işi yineleyen istemci önce hedef sistemden kontrol eder. Ekleme türünde. 5xx ve 429'da kendiliğinden yineleyen istemci başlığa uyar ya da yinelemeyi kapatır |
| AHD sürümü | bütün denemelerde geçersiz araç çağrısı üreten koşu 200 / `completed`, cevap yarım metin | `empty_answer` 502 (akışta hata olayı, `/v1/runs`'ta `failed`); gömülü sohbette `assistant_unavailable` 502. Onay kartı, dosya ve sabit metin durumları hariç | `POST /v1/chat/completions` (asistan), `/v1/runs`, Agent Protocol thread koşuları, gömülü sohbet | eşanlamlı yok; istemci `empty_answer`'ı zaten ele alır |
| AHD sürümü | dosya, onay ya da yazma iddiası içeren cevap sabit iletiyle değişebiliyordu; `metadata.context.problems` içinde `fabricated_file`, `fabricated_approval`, `fabricated_write` | modelin cevabı bu nedenle değişmez; üç değer üretilmez (alan ve öteki değerler aynı) | aynı uçlar | yanıtta hemen; sabit iletiyi arayan istemci `files`, `pending_action`, `action`, `steps` alanlarına geçer |
| AHD sürümü | belge araması kaynak bulamayınca cevap sabit "bulunamadı" ya da "koleksiyon yok" metniydi, `metadata.not_found` bunu bildiriyordu; kaynak bulamayan alt asistanın adımı `ok: false`; akışta arama öncesi metin tutuluyor, bir kez `step_started` (`kind: "general"`) geliyordu | modelin cevabı aynen döner; `metadata.not_found` aynı biçimde kalır, yalnız aramanın kaynak bulmadığını bildirir ve cevabın içeriği hakkında bir şey söylemez; alt asistanın adımı `ok: true`; metin tutulmadan akar, tutma için gönderilen `step_started` gelmez | `POST /v1/chat/completions` (akışlı ve akışsız), Agent Protocol koşuları, `/v1/runs`, gömülü sohbet (yalnız cevap metni ve akış) | yanıtta hemen; `not_found` gelince cevabı gizleyen ya da kendi metnini koyan istemci bunu bırakır |
| AHD sürümü | kaynak adı ve madde numarasıyla yazılmış atıf (ör. `[İzin Yönetmeliği, Madde 4]`) sunucuda `[n]`'ye çevriliyordu | modelin yazdığı atıf aynen döner; `metadata.sources` ve `[n]` eşleşmesi aynı | `POST /v1/chat/completions`, Agent Protocol koşuları, `/v1/runs`, gömülü sohbet | yanıtta hemen; istemci kaynak listesini `metadata.sources`'tan alır |
| AHD sürümü | model akışı başladıktan sonra susar ya da koparsa `internal_error`: düz model adında ilk metinden önce HTTP 500, asistanda akışın hata olayı; gömülü sohbette `assistant_unavailable` | susarsa `model_timeout` (504), koparsa `gateway_unavailable` (502): düz model adında ilk metinden önce HTTP durumuyla, asistanda aynı kodla hata olayı (`/v1/runs`'ta `run.failed`). Yedek model tanımlıysa ve cevap verirse hata gelmez. Gömülü sohbette susma `model_timeout`, kopma yine `assistant_unavailable`. Düz model adında metin aktıktan sonra değişiklik yok: akış hata olayı olmadan kesilir | `POST /v1/chat/completions`, `/v1/runs`, Agent Protocol koşuları, gömülü sohbet (hepsi akışlı istekte) | yanıtta hemen; eşanlamlı yok. `internal_error`'a göre yeniden deneyen istemci iki kodu ekler; `x-should-retry: false` ya da `details` içinde `write` satırı varsa yinelemez |
| CAK sürümü | akıştaki `queued` olayı: `position` ≥ 1, yalnızca koşu başlamadan önce | isteğe bağlı `reason: "code"` (kod çalıştırma sırası); `position: 0` = sıra geldi; cevap metninden sonra da ve beklerken yinelenerek gelebilir; akışı kapalı asistanın gömülü sohbetinde de gelebilir, bu olaydan sonraki hata HTTP yanıtı değil akışın `error` olayıdır (kod aynı) | `POST /v1/chat/completions` akışı (`hisar`), Agent Protocol akışı (`custom`), `POST /embed/v1/chat/stream` (`reason` yok) | hemen; istemci 0'da sıra yazısını kaldırır |
| CAK sürümü | kod çalıştırma sınırı doluyken adım hemen başarısız (`sandbox_busy`) | en çok `sandbox_queue_wait_s` (120 sn) bekler, sonra aynı hata; koşunun en uzun süresi 2700 → 2910 sn | kod çalıştıran asistan, bütün dış koşu uçları | hemen; istemci ve vekil okuma süresini › Çalıştırmalar › Süre'ye göre ayarlar |

AHD notu (ADR-111): tarih "AHD sürümü", sunucunun AHD'li sürümle güncellendiği (`update.sh`) gündür.

DZ6 (SON) notları: tarih "SON sürümü", sunucunun SON'lu sürümle güncellendiği bakım penceresidir (değer göçleri o
pencerede koşar). Duygu, tını ve ses etiketi dış istekte alınmaz, yalnızca yanıtta döner: etkilenen istemci yanıtı
sabit listeyle karşılaştıran ya da bu alanlar için katı enum üreten istemcidir (değer listesini güncellemesi yeter).
Ses kimliğinde eski değeri gönderen istemci bir sürüm çalışmaya devam eder; `default`'a geçmesi gerekir. Görüşme
kontrol sonucu (`met` / `not_met` / `not_applicable`) yalnızca portal yüzeyindedir, bu tabloya girmez.

GR notları (K4–K5): tarih "GR sürümü", sunucunun GR'li sürümle güncellendiği (görme modelinin açıldığı) bakım
penceresidir. Eski davranış o pencereye kadar sürer. Kurum anahtarı (`image_input_allowed`) önerilen varsayılanla
açıktır; kapatan kurumda resimli istek her yolda 403 alır, resimsiz istek etkilenmez. Agent Protocol (`/threads/{id}/runs`),
`POST /v1/runs` ve gömülü sohbet bugün de yalnızca metin aldığı için tabloya girmez. Durumsuz iç Agent Protocol
uçlarında (`/runs/wait`, `/runs/stream`) parça dizisi artık sessizce düşmez, 422 alır (dış sözleşme değil). Kurallar
yukarıda agent-service › Resim girdisi.

MY notları (ADR-026 eki, ADR-099 ek 1): tarih "MY sürümü", sunucunun MY'li sürümle güncellendiği bakım penceresidir.
Açık modellerin davranışı değişmez; müşteri modeli olmayan (`customer = false`: koruma, yeniden sıralama) model ve
katalogda olmayan ad bugünkü yoldan geçidin yanıtını alır. Etkilenen istemci, kapalı ya da kaldırılmış modelde 403'e
göre davranan istemcidir: 503 `model_disabled` model yeniden açılana kadar sürer (istemci başka model seçebilir);
410 `model_retired` kalıcıdır, `details[0].issue`'daki ada geçilir.

Q4 notları (ADR-025 eki Q4, ADR-099 ek 1): tarih "Q4 sürümü", sunucunun Q4'lü sürümle güncellendiği bakım
penceresidir. `hisar-qwen3.8-27b` emekli değil, beklemededir: hata kodu ve HTTP durumu MY'deki gibidir, yeni kod yoktur;
model yeniden açılırsa aynı adla çalışır. Rol adları (`strong`, `medium`, `judge`) değişmez, bağlandıkları model
`hisar-qwen4-35b-a3b` olur. Yargıç modeli de değiştiği için değerlendirme puanları (asistan değerlendirme koşuları ve
yargıçlı ölçümler) Q4 öncesi koşularla bire bir karşılaştırılamaz. Koruma modeli de bu sürümde beklemededir
(müşteriye açık olmayan model; düz model çağrısı bugünkü yoldan geçidin yanıtını alır).

LHR notları (ADR-104 madde 11 eki): tarih "LHR sürümü", sunucunun LHR'li sürümle güncellendiği (`update.sh`) gündür;
kapatma o gün yürürlüğe girer. 30 günlük ön duyuru yoktur: uçta dışarıya açık bir koruma atlatması vardı ve iki ölçüm
penceresinde de kurum kullanımı 0'dı (harcama kaydı 90 günden kısa, sistemin tüm ömrü; TL istisnası). Kapanan yalnızca
`api.*` üzerindeki `/v1/completions`'tır; `/v1/chat/completions`, `/v1/embeddings` ve `/v1/models` aynı kalır. Geçiş:

```bash
curl https://api.<alan>/v1/chat/completions -H "Authorization: Bearer $FABREON_API_KEY" \
  -H "Content-Type: application/json" -d '{"model": "<model>", "messages": [{"role": "user", "content": "Merhaba"}]}'
```

**Model emekliliği (duyuru akışı).** Müşteri modeli şu sırayla emekli edilir:
1. Bu tabloya duyuru satırı, emeklilik tarihinden önce: Tarih = emeklilik tarihi (`models.toml` `retired_on`);
   Eski = emekli adın kendisi (ör. `hisar-qwen3.8-27b` çalışır); Yeni = `model_retired` 410, yerine geçen ad (ör.
   `hisar-qwen4-35b-a3b`); Etkilenen uç = `POST /v1/chat/completions` (düz model), geçidin doğrudan uçları
   (`/v1/embeddings`, `/v1/models`); Geçiş = "eşanlamlı yok; tarihe kadar eski ad çalışır, tarihte
   410 (ADR-099 ek 1)".
2. Tarihte `models.toml`'da `state = "retired"`, `replacement`, `retired_on` (docs/15 › Yaşam döngüsü).
3. Ad geri gelmez ve başka modele verilmez; kullanım geçmişinde kendi adıyla kalır.

## Bellek (AM5, ADR-084)

| Uç | Yetki | Açıklama |
|---|---|---|
| `GET /memory` | oturum | Kendi notların, bütün asistanlardan (`key`, `note`, `updated_at`, `assistant`); `key` opak |
| `PUT /memory/{key}` | oturum | Notu düzelt; sonraki koşuda yeniden dizine girer |
| `DELETE /memory/{key}`, `DELETE /memory` | oturum | Bir notu ya da hepsini sil |
| `GET`, `PUT /memory/settings` | oturum | `{off, general_chat}`: `off` açıkken not yazılmaz, var olan kullanılmaz; `general_chat` genel sohbette kullanıcı notunu açar (varsayılan kapalı, kurumun genel sohbet bellek anahtarı da açık olmalı; GY). PUT'ta `general_chat` verilmezse saklı değer korunur; yanıt saklı durumdur |
| `GET /assistants/{id}/memory` | owner, admin (üyeye 404) | Asistan belleği |
| `PUT`, `DELETE /assistants/{id}/memory/{key}` | owner, admin | Düzelt, sil |

Başkasının notu 404. Asistan belleği sohbette `propose_memory` onay kartıyla eklenir; `metadata.hisar_memory_admin` yalnızca
portal sohbet anahtarından okunur. Denetim kaydında not metni yoktur.

