# YT2 — Kurum rolleri, gruplar ve gruba rol

**Durum: yapıldı (adım 1–8, 2026-11-20); onay TL, 2026-11-20: "uygundur başla".** Sunucuda `update.sh`
(`kc-sync-realms`) yeni izinleri, yönetim kimliği yetkilerini ve iki taşımayı (gruplar, SSO grup eşlemesi) uygular;
kalan geçiş kodu ve kaldırma koşulu ANAYASA §15.30. Uygulamadaki sapmalar §9. Üst plan `YT.md` (onaylı, 2026-11-17) §2 kararları ve §5 YT2 maddesi. YT0
(izin kataloğu, uç düzeyi kapı) ve YT1 (kurum başına realm, sistem rolleri bileşik rol, izinler belirteçte) bitti;
eski yol kaldırıldı (2026-11-20).

## 1. Bugün

- **Roller:** üç sistem rolü (`rol:owner`, `rol:admin`, `rol:member`) kurum realm'inde bileşik istemci rolü;
  şablondan gelir, `kc-sync-realms` katalogla eşitler, kurum değiştiremez. Kurum kendi rolünü tanımlayamaz.
- **Kullanıcıya rol:** Kullanıcılar ekranında üç sistem rolünden biri (UsersService → `RealmUserOps.set_role`).
- **Gruplar:** uygulama veritabanında (`users.groups`, portalda serbest metin; SSO'dan gelenler girişte kopyalanır).
  Keycloak'ta grup yok; gruba rol verilemez. Gruplar yalnızca görünürlükte (koleksiyon ACL'si, asistan erişimi).
- **İzinler:** belirteçte (`permissions`), portal en geç 5 dk'da bir tazeler (SG F2 §10.4); izdüşüm
  `users.permissions`.

## 2. Hedef

Kurum yöneticisi **Ayarlar › Roller** ve **Ayarlar › Gruplar** ekranlarından:
1. Kendi rolünü tanımlar: ad + açıklama + katalogdan izinler (modüle göre gruplu onay kutuları).
2. Rolü kullanıcıya ya da gruba verir; kullanıcıyı gruba ekler / çıkarır.
3. Kurum SSO'sundan gelen grubu bir kurum grubuna eşler (girişte kişi o gruba kendiliğinden girer).
4. Bir kişinin bir izni **neden** taşıdığını görür (doğrudan rol mü, hangi grup üzerinden mi).

Kaynak tek: **Keycloak** (YT.md §2). Uygulamada ayrı rol / matris tablosu yok; veritabanındaki `users.role`,
`users.permissions`, `users.groups` Keycloak'ın izdüşümü (yalnızca UsersService ve giriş yazar, `kc-sync-realms`
uzlaştırır).

## 3. Kararlar (TL onayı istenen)

| # | Konu | Öneri |
|---|---|---|
| K1 | Grupların kaynağı | **Keycloak realm grupları.** Bugünkü `users.groups` değerleri bir kez Keycloak grubuna taşınır (aynı ad); sonra `users.groups` girişte belirteçteki `groups` talebinden ve UsersService'ten yazılan izdüşüm. ACL'ler (koleksiyon, asistan) grup **adıyla** çalışmaya devam eder (YT3'te kaynak bağlarına geçer). |
| K2 | Kurum rolünün biçimi | `hisar-portal` istemcisinde bileşik rol `rol:k-<kısa-ad>` (sistem rollerinden ad alanıyla ayrı); içerik yalnızca katalog izin rolleri (rol içinde rol yok, düz liste). Açıklama ve görünen ad rolün Keycloak özniteliğinde. |
| K3 | Kim yönetir | Yeni izinler: `platform.roles.view` (yönetici + sahip varsayılanı), `platform.roles.manage` (yalnızca sahip varsayılanı). Gruplar: `platform.groups.manage` (yönetici + sahip). Katalog ve sistem rolü varsayılanları `kc-sync-realms` ile realm'lere iner. |
| K4 | Yetki yükseltme yasağı | Kimse kendi etkin izinlerinde olmayan bir izni role koyamaz, sahip olmadığı izinleri taşıyan bir rolü / grubu kimseye veremez. Son `rol:owner` kaldırılamaz (bugünkü kural). Sistem rolleri değiştirilemez, silinemez. Kişi kendi rolünü değiştiremez. |
| K5 | Değişikliğin etkisi | Bugünkü tazeleme yeterli: izin değişikliği kişinin oturumuna en geç 5 dk'da yansır (belirteç yenilenince); yeni girişte hemen. Ekranda "en geç 5 dakikada etkinleşir" notu. Ayrı anında iptal mekanizması yok. |
| K6 | Sınırlar | `limits.toml` (parametrik, panelden): `tenant_roles_max` (50), `tenant_groups_max` (200), `role_permissions_max` (katalog boyu). Ölçülen değer sonra "önerilen varsayılan". |
| K7 | SSO grup eşlemesi | Keycloak'ın kendi IdP eşleyicisi ("Advanced Claim to Group" / SAML "Advanced Attribute to Group"): SSO talebindeki değer → kurum grubu. Eşleme Ayarlar › Gruplar'da grup başına; bugünkü `idp_groups` özniteliği ve kopyalama yolu kalkar. |
| K8 | Silme | Kullanılan rol / grup silinirken atama sayısı gösterilir, onay istenir; ACL'de adı geçen grup silinmez (önce ACL'den çıkarılmalı) — YT3'e kadar bu koruma yeterli. |

**Reddedilen:** rol tanımlarını uygulama veritabanında tutmak (YT.md §2: Keycloak tek kaynak); Keycloak Admin
Console'u kurum yöneticisine açmak (realm'in tümüne yetki, arayüz bizim değil); Keycloak "fine-grained admin
permissions" ile kurum yöneticisine doğrudan Keycloak yetkisi (portal zaten realm başına yönetim kimliğiyle gidiyor;
kurallar — K4 — bizim katmanda tek yerde).

## 4. Tasarım

**Keycloak (adaptör, `modules/platform/adapters/keycloak_realm_users.py` genişler — yeni istemci yok):**
`hisar-realm-admin` kimliği bugün kullanıcı + rol ataması yapıyor; rol oluşturma / güncelleme / silme, bileşik
içeriği, grup CRUD, grup üyeliği, gruba rol, IdP eşleyicisi ve "etkin roller + kaynak" okuması eklenir. Gerekirse
şablondaki `hisar-realm-admin` servis hesabına `manage-users` yanında `view-clients` / `manage-clients` (yalnızca o
realm) — şablon değişir, `kc-sync-realms` var olan realm'lere uygular.

**Platform modülü:**
- Port `RealmRoles` / `RealmGroups` (ports/operator.py yanında, sözleşme dar) + servis `RolesService`,
  `GroupsService` (K4 denetimleri burada, tek yerde; her değişiklik denetim kaydı `role.*`, `group.*`).
- `UsersService.invite/update`: grup alanı Keycloak grubuna yazar, izdüşümü günceller.
- Giriş (`TenantMembership.open_session`, `touch_login`): `groups` talebinden `users.groups` izdüşümü.
- "Neden yetkili": kişinin doğrudan rolleri + grupları + grupların rolleri → izin başına kaynak listesi (Keycloak'tan
  okunur, önbelleksiz; yönetici ekranı, sık değil).

**API (portal-api, `docs/03`):** `/settings/roles` (liste, oluştur, güncelle, sil), `/settings/groups` (liste,
oluştur, sil, üyeler, roller, SSO eşlemesi), `/users/{id}/access` (neden yetkili), izin kataloğu
`/settings/permissions` (modül, ad, açıklama — çeviri anahtarıyla). Erişim haritası ve OpenAPI + ön yüz tipleri.

**Portal (`portal-screen` akışı):** Ayarlar altında iki sekme. Roller: liste (sistem rolleri kilitli rozetle),
oluştur / düzenle çekmecesi (modüle göre gruplu izin seçimi, aranabilir; kendi izninde olmayanlar devre dışı ve
gerekçesiyle), atamalar. Gruplar: liste, üyeler, roller, SSO eşlemesi. Kullanıcılar ekranında kişi ayrıntısına
"Erişim" sekmesi (izin → kaynak). Dört durum (yükleniyor / boş / hata / dolu), Türkçe hata eşlemesi, tr-TR.

**Taşıma (göç değil, komut):** `make kc-sync-realms` var olan `users.groups` değerlerinden Keycloak grupları açar ve
üyelikleri yazar (yeniden uygulanabilir, değişiklik raporu); sonra izdüşüm Keycloak'tan.

## 5. Adımlar (adım başı commit)

1. **Katalog ve şablon:** yeni izinler (K3), sistem rolü varsayılanları, realm şablonunda yönetim kimliğinin ek
   yetkileri; `kc-sync-realms` uygular. Kısıtlar (K6) `limits.toml` + docs/11.
2. **Adaptör:** Keycloak rol / grup / eşleyici işlemleri (MockTransport testleri, gerçek Keycloak yanıt biçimiyle).
3. **Servisler:** RolesService, GroupsService, K4 kuralları, denetim kaydı; UsersService ve giriş izdüşümü
   (birim testleri fakes'le: yükseltme yasağı, son sahip, sistem rolü, sınırlar).
4. **Grupların Keycloak'a taşınması:** `kc-sync-realms` grup taşıması + rapor; izdüşüm kaynağı değişir.
5. **API + erişim haritası + OpenAPI.**
6. **Portal ekranları:** Roller, Gruplar, kişi Erişim sekmesi; tarayıcıda dört durum, masaüstü + mobil ekran
   görüntüsü, klavye; Vercel kontrol listesi.
7. **SSO grup eşlemesi:** IdP eşleyicisi; eski `idp_groups` kopyalama yolu kalkar (kurum SSO'su olan kurumda
   eşleme ekranından kurulur; yerelde deneme IdP'siyle).
8. **Canlı test + belgeler:** `make test-live`'a bir senaryo (rol tanımla → gruba ver → kişiyi gruba ekle → yeni
   girişte izin belirteçte → gruptan çıkar → tazelemede düşer); docs/02, 03, 07 (ajan izinleri), 10, 11, 18,
   ANAYASA §15.29, mimari harita.

## 6. Bilinçli sınırlar (YT2)

- Kaynak düzeyi (asistan / koleksiyon / bağlantı / görev için görme-kullanma-yönetme) YT3; ACL bugünkü gibi grup adıyla.
- API anahtarı kapsamı ve dört göz onaylayıcılarının izinle seçilmesi YT4.
- Rol içinde rol (iç içe bileşik) yok; kurum rolü düz izin listesi.
- İzin değişikliği oturuma en geç 5 dk'da yansır (K5).

## 7. Doğrulama

Birim (servis kuralları, adaptör), API (erişim haritası, çapraz kurum 404), şema ve katalog testleri
(`test_permissions`, `test_access_map`), canlı senaryo (§5.8), portal ekranlarının tarayıcıda doğrulaması.
ruff, pytest (pipefail), tsc -b, eslint, prettier, vitest; e2e yalnızca TL isterse.

## 8. Sunucu

Kasa yapılandırması değişmez (yeni sır yok). Göç yok (Keycloak'ta). Sunucuda: `update.sh` (kc-sync-realms her
güncellemede koşuyor: yeni izinler, yönetim kimliği yetkileri ve grup taşıması kendiliğinden) — kontrol: rapor,
Ayarlar › Roller ekranı.

## 9. Uygulamadaki sapmalar ve notlar (adım 7–8)

- **Onaylı grup talebi Keycloak'ta** (K7): eşleyici, sağlayıcının çalışan (operatör onaylı) grup talebiyle yazılmalı;
  kurumun onaylanmamış taslağı farklı olabilir. Talep sağlayıcı ayarında `hisar.groupClaim` olarak tutulur (onay
  yazar); yeniden onay grup eşleyicilerini yeni protokol / talep ile yeniden yazar. Yeni tablo ya da sütun yok.
- **FORCE senkron:** Keycloak'ın grup eşleyicisi uyan gruba ekler, uymayanın grubundan çıkarır — eşlenmiş grubun SSO'lu
  üyeliğini sağlayıcı yönetir (portalda elle eklenen SSO'lu kişi sonraki girişte çıkabilir); ekranda yazılı.
- **Değer başına bir eşleyici:** "Advanced" eşleyicide çiftler VE ile bağlanır; aynı gruba birden çok eşleyici VEYA
  (Keycloak `hasMapperAssignedGroup`). Grup başına en çok 20 değer (girdi doğrulaması; `MAX_GROUP_VALUES`).
- **Yönetim kimliği:** `manage-identity-providers` eklendi (eşleyici yazmanın en dar yerleşik rolü; gerekçe
  `adapters/keycloak_realms.py`).
- **Eski eşleme taşınır:** `tenant_sso.group_map` → IdP eşleyicisi `kc-sync-realms`'te (§15.30); `group_map` sütunu
  taşıma sunucuda koştuktan sonra göçle düşer. Canlı olmayan SSO'nun eşlemesi taşınamaz (raporlanır).
- **İstemci eşleyicileri şablona eşitlenir:** `kc-sync-realms` şablondan çıkan `hisar-portal` eşleyicisini (`idp_groups`)
  var olan realm'lerden siler. Kullanıcılarda kalan eski `idp_groups` özniteliği silinmez (yalnızca yöneticiye görünür).
- **Canlı senaryo:** yetki yükseltme reddi, yöneticinin rol tanımlayamaması (403) ve sahibin iznini taşıyan rolü gruba
  verememesi (`permission_not_held`) olarak; gruptan çıkarınca düşüş yeni girişte doğrulanır (K5 tazeleme süresi
  beklenmez).
