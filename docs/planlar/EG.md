# EG — Erişim geçmişi: verilen ve alınan yetkilerin izi

**Durum: yapıldı (adım 1–4, 2026-11-22); onay TL, 2026-11-22: "Başla".** TL (2026-11-22): "şimdi sadece rol ve yetkiye odaklanalım, burada geçmişi tutmak
lazım verilen alınan yetkileri" → öneri (etkin izin farkı tek noktadan, SSO grup değişikliği, ekran) → "Uygundur".

## 1. Bugün

- Denetim kaydı merkezi: `audit_log` (platform), bütün modüller aynı portla, değişikliğin işleminde yazar; yalnızca
  ekleme (`hisar_app` UPDATE / DELETE / TRUNCATE yok), RLS + FORCE.
- Rol ve yetki olayları yazılıyor: `role.created|updated|deleted|granted|revoked`, `group.created|deleted|
  member_added|member_removed|roles_set|sso_set`, `user.invited|updated|removed|role_reconciled|sso_joined`.
- **Eksikler:** (1) portalda okuma ekranı yok; (2) kişinin **etkin izinleri** değişince ne kazandığı / kaybettiği
  yazılmıyor (yalnızca "X rolü verildi"; rol içeriği sonra değişince geçmiş yorumlanamaz); (3) SSO girişinde
  Keycloak'ın IdP eşleyicisinin yaptığı grup değişikliği, Keycloak konsolundan elle yapılan değişiklik ve
  `kc-sync-realms`'in düzelttiği izin farkı kayda girmiyor (`RoleProjection` farkı yalnızca rapora yazıyor).

## 2. Yaklaşım

**Tek nokta: izdüşüm yazımı.** Kişinin etkin izinleri ve grupları `users.permissions` / `users.groups`
izdüşümünde; bütün yollar (rol ver / al, gruba ekle / çıkar, gruba rol, rol içeriği değişince sahipleri, kişi
güncelleme, davet, giriş, eşitleme) bu satırı yazıyor. Yazımdan önce eski değer okunur, fark varsa aynı işlemde
`user.access_changed` yazılır:

```json
{"cause": "role.granted|role.revoked|role.updated|role.deleted|group.member_added|group.member_removed|
           group.roles_set|user.updated|user.invited|login|sso_login|reconcile",
 "by": "<işlemi yapan sub | system>", "via": "<rol / grup adı, varsa>",
 "permissions_added": [...], "permissions_removed": [...], "groups_added": [...], "groups_removed": [...]}
```

- İzinler açılmış (`expand`) kümelerle karşılaştırılır; yalnızca fark yazılır, değer yoksa kayıt yok.
- `resource` = etkilenen kişinin `users.id`; `user_id` = işlemi yapan (sistemse boş). Mevcut olaylar aynen kalır
  ("kim ne yaptı"); yeni olay "kişiye ne oldu".
- **Giriş:** `touch_login` öncesi satır okunur; belirteçteki grup / izin farkı `login` (kurum SSO'suyla gelende
  `sso_login`) nedeniyle yazılır. Böylece IdP eşleyicisinin grup değişikliği ve Keycloak konsolundaki elle
  değişiklik ilk girişte yakalanır. Eşitlemede (`RoleProjection`, `GroupProjection`) `reconcile`.
- Kural saf işlevde (`domain/access_history.py` `access_delta`), yazım tek yardımcıda
  (`services/access_projection.py` `record_access`); çağrı yerleri onu kullanır, `set_permissions` doğrudan
  çağrılmaz (mimari testi: platform dışında ve yardımcı dışında `set_permissions` / `touch_login` farkı yazılmadan
  kullanılmaz).
- İçerik loglanmaz: yalnızca izin / grup adları (katalog sözlüğü, kişisel veri değil).

## 3. Ekran

- **Uç:** `GET /settings/access-history?user=&role=&group=&since=&before=&limit=` (`platform.roles.view`) →
  `[{id, at, action, actor: {id, email}|null, target: {id, email}|null, via, permissions_added, permissions_removed,
  groups_added, groups_removed}]`, imleçli (`before` = son `id`), en çok 100. Yalnızca rol / yetki olayları
  (yukarıdaki liste + `user.access_changed`), başka denetim kaydı dönmez. Kişi süzgeci: `resource` ya da
  `detail.user` o kişi. `PgAuditLog.history` (kurum süzgeci + RLS); dizin `audit_log_tenant_created` yeterli
  (kurum başına kayıt az; büyürse ayrı iş).
- **Portal:** Ayarlar › **Erişim geçmişi** (yeni bölüm, `platform.roles.view`): tarih, kim, kime, ne (Türkçe cümle:
  "Ayşe, Mehmet'e Asistan tasarımcısı rolünü verdi — +8 izin"), açılınca izin / grup farkı; süzgeç kişi, rol, grup,
  tarih (URL'de, TanStack Router arama parametreleri); dört durum (iskelet, boş, hata, dolu); daha fazla yükle. Kişinin **Erişim** sekmesine
  "Geçmiş" listesi (aynı uç, `user=`). Masaüstü + mobil ekran görüntüsü.

## 4. Adımlar (adım başı commit)

1. **Fark kaydı.** `access_delta` + `record_access`; çağrı yerleri: `AccessProjection.write` (neden ve aracı
   parametre), `UsersService.invite / update`, giriş (`LoginPolicy.open_session`), `RoleProjection`,
   `GroupProjection`. Testler: her nedende doğru fark, fark yoksa kayıt yok, giriş / SSO girişi, eşitleme, mimari
   testi.
2. **Uç.** `PgAuditLog.history`, servis (kişi e-postası `users` tablosundan), şema, docs/03, OpenAPI + tipler.
   Testler: süzgeçler, imleç, başka kurumun kaydı görünmez (RLS), rol / yetki dışı olay dönmez, izin kapısı.
3. **Portal.** Ayarlar › Erişim geçmişi + kişinin Erişim sekmesinde Geçmiş; vitest, tarayıcıda doğrulama.
4. **Belgeler.** docs/02 olay tablosu (`user.access_changed`), docs/18, docs/10, mimari harita.

## 5. Kapsam dışı (ayrı karar)

Denetim kaydının saklama süresi ve kurcalanma kanıtı (hash zinciri / dışa aktarma) bütün `audit_log`'u ilgilendirir;
bu planda yok. Geçmiş, bu planın devreye girdiği andan başlar (geriye dönük fark üretilmez; eski olaylar listede
görünür, izin farkı olmadan).

## 6. Doğrulama

ruff, pytest (pipefail), tsc -b, eslint, prettier, vitest; tarayıcıda (yerel demo kurumu: rol ver / al, gruba ekle,
eşitleme) ekran görüntüsü. E2E yalnızca TL isterse. Sunucuda göç, kısıt, Keycloak değişikliği yok.

## 7. Uygulamadaki sapmalar

- **Süzgeçler TanStack Router arama parametrelerinde** (§3'te "URL'de, `nuqs`"): `nuqs` yığında yok, plana yanlışlıkla
  yazılmıştı; ilk uygulamada süzgeçler TL'ye sorulmadan sayfa içi duruma alındı, TL (2026-11-22): "nuqs'u kaldır. Bir
  daha kafana göre kütüphane ekleme. Tanstack ile yap" — Ayarlar rotasının `validateSearch` şemasında
  `historyUser|historyRole|historyGroup|historySince`; docs/10, portal-screen skill'i ve frontend rolündeki `nuqs`
  satırları düzeltildi.
- **Denetim portu ayrı dosyada** (`ports/audit.py`): `ports/core.py` 400 satır sınırındaydı.
- **Ortak parçalar `lib/access-history` ve `components/shared`**: özellikler birbirini içe aktarmaz (mimari testi);
  Ayarlar (access) ve kişi ayrıntısı (users) ikisi de kullanır.
- **Traefik izin listesi**: yeni uç `infra/traefik/dynamic.yml`'e eklendi (proxy testi).

