# SR — Veritabanı kimliği: kasanın geçici kullanıcısından sabit role

**Durum: TL onaylı (2026-11-22, "Plan uygun"); kod tamam, sunucuya geçiş TL'de.** TL: döndürmede servis düşerse aralık aylık olsun
("İki de bir servisler düşmesin"); sabit rolde açık bağlantı düşmez, §3.4'te ölçülür, düşme görülürse TL'ye sorulur. TL (2026-11-22): sunucu Postgres günlüğünde 72 saatte 182.969
`permission denied for schema dbos`; "bu kasa işi over engineering olmadı değil mi ?" → seçenekler → "1 ile ilerle"
(kasanın sabit rol kipi).

## 1. Sorun ve kök neden

Bugün (SG F1.6, ADR-091) her servis `database/creds/<servis>`'ten **geçici kullanıcı** alır: kira 1 saat, en çok 24
saat; kira bitince kasa kullanıcıyı siler (`DROP ROLE`).
- Kasada kira, onu alan **belirtece bağlı**: servis belirteci (`token_ttl = 1h`) yenilemiyor, süresi dolmadan yeniden
  giriş yapıyor; eski belirteç bir saatte düşünce onunla alınmış veritabanı kirası da iptal edilir, kullanıcı silinir.
  Kod kiranın geçerli olduğunu sanır. Kanıt (yerel): kasa günlüğünde 07:53:15'te servisin giriş belirteci ve
  veritabanı kiraları aynı anda iptal; servis günlüğünde ardından `lease expired` / `lease not found`.
- Postgres silinen kullanıcının açık bağlantılarını kapatmaz; havuzun yoklaması (`SELECT 1`) şema yetkisi istemediği
  için ölü bağlantıyı sağlam sanır → her sorgu `permission denied for schema dbos`. Döngü saatte bir tekrarlar.
- Geçici çare: uygulama servislerini yeniden başlatmak (bir saat dayanır).

## 2. Karar: sabit rol (OpenBao `database/static-roles`)

Aynı kasa, aynı veritabanı motoru, başka kip (OpenBao 2.7.1'de var; ikilide `static-roles`, `static-creds`,
`rotation_period` doğrulandı). Servis başına **kalıcı** Postgres kullanıcısı; kasa yalnızca parolasını belirli
aralıkla değiştirir (`ALTER ROLE … PASSWORD`).
- Kullanıcı hiç silinmez → açık bağlantılar ölmez; parola değişince yalnızca yeni bağlantılar yeni parolayı ister.
- Sabit rol parolası kiraya / belirtece bağlı değil → bugünkü hata türü kalkar; kira yenileme kodu kalkar.
- Servis başına en az yetki aynen: kullanıcı yalnızca `hisar_m_core` + kendi modül rollerinin üyesi (db-roles.toml),
  `NOBYPASSRLS`, RLS + `hisar_app` kuralları değişmez.
- Parola yalnızca kasada; sızan parolanın ömrü en çok bir döndürme aralığı (önerilen 24 saat, `services.toml`'da).
- Kasaya ulaşılamazsa servis eldeki parolayla çalışmayı sürdürür (döndürmeyi kasa yaptığı için o da durur).

Reddedilen: geçici kullanıcıda kalıp belirteç yenileme + silmede bağlantı kesme (çalışır ama karmaşıklık kalır);
kasasız düz parola (SG F1'den geri adım).

## 3. Adımlar (adım başı commit)

1. **Postgres rolleri.** `scripts/db_roles.py` (`make db-module-roles`): servis başına giriş rolü
   `hisar_svc_<servis>` (LOGIN, parolasız açılır, NOBYPASSRLS NOCREATEDB NOCREATEROLE), üyelik `hisar_m_core` +
   modülleri (db-roles.toml), `hisar_vault`'a bu roller üzerinde ADMIN (parola değiştirebilsin). Tablodan çıkan
   servisin rolü düşer. Yeniden uygulanabilir. Testler: üretilen SQL, gerçek Postgres'te üyelik ve RLS (atlayamaz).
2. **Kasa.** `infra/openbao/bao_admin.py`: `database/static-roles/<servis>` (`username=hisar_svc_<servis>`,
   `rotation_period` services.toml'dan); geçici rol şablonları (`database/roles/*`) silinir. Politika:
   `database/static-creds/<servis>` okuma; `database/creds/*` ve `sys/leases/renew` kalkar.
   `tests/test_openbao_config.py` güncellenir.
3. **Kod.** `hisar_core/vault.py` `DbCredentials`: `static-creds` okur (kullanıcı, parola, bir sonraki döndürmeye
   kalan süre); döndürme zamanı geçtiyse `current()` yeniden okur; arka plan iş parçacığı döndürmeden hemen sonra
   okur (gerçek saatle); SQLAlchemy bağlantısında parola reddedilirse bir kez yeniden okuyup dener. Kira yenileme ve
   `recycle_s`'e bağlı havuz yenilemesi kalkar (havuz ayarları varsayılana döner, `pool_pre_ping` kalır). LangGraph
   checkpoint havuzu aynı kaynağı bağlantı başına okur. Birim testleri: okuma, döndürme sonrası yenileme, parola
   reddinde tek yeniden deneme, kasa yokken eldeki parola.
4. **Yerel doğrulama.** Döndürme aralığını yerelde birkaç dakikaya indirip en az üç döndürme boyunca: Postgres'te
   `permission denied` / parola hatası yok, portal girişi ve DBOS işleri çalışıyor, silinmiş kullanıcılı bağlantı yok;
   sonra 24 saate geri. Kanıt: günlük sayıları ve `pg_stat_activity`.
5. **Belgeler.** ADR-091 eki, docs/18 (kasa › veritabanı), docs/08 ve SG-F1 notları, mimari harita.

## 4. Sunucuya geçiş (TL koşar)

Kasa politikası ve rol yazımı kök belirteç ister (bugünkü düzen): çevrimdışı init.json → `make bao-root` →
`make db-module-roles` (süreç kullanıcıları) → `make bao-bootstrap` (sabit roller, politikalar; önce eski geçici rol
şablonları silinir, sabit rol aynı adı alamaz) → `update.sh --tam` → `make bao-root-revoke`.
**Sapma (uygulamada):** planda `bao-import` yazıyordu; politikayı ve veritabanı rollerini `bao-bootstrap` yazar.
Eski geçici kullanıcılar kiraları dolunca kasa tarafından silinir (≤ 1 saat). Kesinti: uygulama servislerinin yeniden
kurulumu kadar.

## 5. Doğrulama

ruff, pytest (pipefail), gerçek Postgres testleri; yerel döndürme denemesi (§3.4). E2E yalnızca TL isterse.

## 6. Uygulama (2026-11-22)

Commit'ler: adım 1 cf4d21ee · adım 2 9adb4428 (+ 48017c66: eski geçici rol şablonları sabit rollerden önce silinir;
yerel geçişte yakalandı) · adım 3 b3bbc921 · adım 5 belgeler.
Yerel doğrulama (§3.4): döndürme 2 dakikaya indirildi, 9 dakikalık trafik (giriş istekleri + DBOS işçileri);
10 servisin her biri 4 döndürmeyi okudu (`vault.db_password_rotated`), parola okuma hatası 0, Postgres `ERROR` /
`FATAL` 0; bütün oturumlar `hisar_svc_*` kullanıcılarıyla, silinmiş kullanıcılı oturum yok. Sonra 24 saate geri
(`make bao-bootstrap`), kök iptal. Sapma: ANAYASA §8 ve §15.28'de "geçici kullanıcı" ifadesi sabit role güncellendi
(planda yoktu, TL'ye raporlandı).
