# YT — Kurum içi yetkilendirme: Keycloak'ta rol ve grup, kurum başına realm

**Durum: onaylandı (TL, 2026-11-17: "uygundur commit et ve başla"); YT0–YT1 SG-F2 ile birlikte, YT2–YT4 ayrı aşama.** TL (2026-11-17): "her fonksiyona her modüle herkes & her rol erişememeli …
grup-user-rol anlamında da bir uyarlama yapmadık" · "biz yetkilendirmeyi keycloak üzerinden yapmamız lazım" ·
"kurum başına realm daha güvenilirse bunu yapalım. Sen yine de yapmadan ölç getir." İlişkili:
`docs/planlar/SG-F2.md` (kurum belirteci; K7). Ölçüm: §3.

## 1. Bugün

- Roller sabit üç tane (`owner`, `admin`, `member`), **uygulama veritabanında** (`users.role`); kurum rol
  tanımlayamaz.
- 134 `require_role` çağrısı kodun içinde dağınık (124 "sahip ya da yönetici", 9 "yalnızca sahip"); üyenin
  yapabildikleri denetimsiz uçlardır, yazılı liste yok.
- Gruplar Keycloak'tan girişte kopyalanır (`users.groups`), yalnızca görünürlükte kullanılır (koleksiyon ACL'si,
  asistan erişimi); gruba rol verilemez.
- Bütün kurumlar tek realm'de (`hisar`), kurum Keycloak organizasyonu; operatör ayrı realm (`hisar-ops`).
- Kaynak düzeyi yönetim, API anahtarı kapsamı, "ajan kullanıcıyı aşmaz" denetimi yok.

## 2. Karar: yetkinin kaynağı Keycloak

| Ne | Nerede | Neden |
|---|---|---|
| Kim hangi rolde, hangi grupta, gruba hangi rol | **Keycloak** (tek kaynak) | Kimlik ve atama tek yerde; SSO grup eşlemesi Keycloak'ın kendi işi |
| İnce izinler | **Keycloak istemci rolleri** (`hisar-portal` istemcisinde, ör. `studio.assistant.publish`) | İzin = rol; belirteçte taşınır, uygulama Keycloak'a sormadan karar verir |
| Sistem rolleri ve kurum rolleri | **Keycloak bileşik rolleri** (`rol:sahip`, `rol:yonetici`, `rol:uye`, kurumun kendi `rol:*`'ları) | Kurum rolü = izin rollerinin kümesi; kurum yöneticisi portal ekranından tanımlar |
| Bir uç hangi izni ister | **Kodda** sabit liste (izin kataloğu) + `require(izin)` | Keycloak hangi ucun ne yaptığını bilemez; liste Keycloak'a rol olarak yüklenir, CI her ucu denetler |
| Bir asistanı / koleksiyonu kim görür, kullanır, yönetir | **Kaydın yanında** (veritabanı); özne Keycloak grubu ya da rolü | Arama süzgeci satır satır karar verir, her parça için Keycloak'a gidilemez |

Uygulamada **ayrı bir yetki matrisi tablosu ya da ekranı yok**; matris Keycloak'taki bileşik roller.

**Reddedilen:** Keycloak Authorization Services (politika motoru, UMA): her asistan / koleksiyon / bağlantıyı
Keycloak'a kaynak olarak eşitleme ve her kararda ağ çağrısı; arama süzgecinde kullanılamaz. Uygulama içi rol
tabloları (önceki taslak), Casbin, OpenFGA: Keycloak'ın yığında olan rol yeteneğini tekrar eder (§6).

## 3. Ölçüm (yerel Keycloak 26.7.5, 2026-11-17; geçici realm'ler kuruldu, ölçüldü, silindi)

**Tek realm + organizasyon grubu:**
- Organizasyon grubu kurulur, iki kurumda aynı ad ayrı kimlikle kalır (ad alanı kurum başına ✓).
- Gruba üye ve rol yalnızca Organization API'siyle yazılır (genel grup API'si reddeder ✓).
- **Ama organizasyon grubuna bağlanan rol kullanıcının etkin rollerine ve belirtecine geçmiyor** (`organization` ve
  `organization:acme` kapsamıyla denendi; etkin istemci rolleri boş). Kurum rolünü organizasyon grubuyla kurmak bu
  sürümde mümkün değil.
- Geriye kalan tek-realm yolu: rolleri ad önekiyle ayırmak (`org-acme:…`). Yalıtım tamamen bizim portal kodumuza
  kalır; Keycloak bir kurumun rolünü başka kurumun kullanıcısına atamayı engellemez.

**Kurum başına realm:**
- Realm içinde grup → bileşik rol → izin rolleri belirtece giriyor; kullanıcı gruptan çıkınca sonraki belirteçte
  roller düşüyor ✓. `iss` realm'e özgü ✓ (servisler kurumu imzalayan realm'den bilir).
- Realm kurma (istemci + 20 rol + kullanıcı): ortalama ~0,5 sn. Giriş (parola, belirteç): ~35–60 ms.
- 30 ek realm: Keycloak belleği +~10 MB; yeniden açılış 11 sn (ek realm yokken 12 sn) — fark ölçülemedi.
- Dış kaynaklar: resmî üst sınır yok; topluluk ve bir satıcı ölçümü "küme başına birkaç yüz realm, sonra parçala"
  diyor (yeniden açılış ve yönetim listesi realm sayısıyla doğrusal büyüyor). Bizim ölçeğimiz (onlarca, en çok
  birkaç yüz kurum) bunun içinde.

**Sonuç: kurum başına realm.** Yalıtım Keycloak'ın kendisinde (bir kurumun rolü, grubu, kullanıcısı, SSO'su başka
realm'e hiç görünmez; kurum yöneticisinin aracı yalnızca kendi realm'inde yetkili); rol ve grup modeli Keycloak'ın
standart davranışıyla çalışıyor.

## 4. Hedef yapı

```
Keycloak
  master                    (yalnızca Keycloak yönetimi; hiçbir servis kullanmaz)
  hisar-ops                 (operatör; değişmez)
  t-<kurum kısa adı>        (kurum başına realm, şablondan)
     istemci hisar-portal   izin rolleri (katalogdan) + bileşik roller (sistem + kurum)
     gruplar                portalda yönetilen gruplar + SSO'dan gelen gruplar (IdP eşleyicisi)
     kimlik sağlayıcı       kurumun SSO'su (varsa)
     istemci hisar-internal belirteç değişimi hedef kitlesi (SG-F2)
     istemci hisar-realm-admin  portalın bu realm'i yönetme kimliği (yalnızca bu realm, kullanıcı / grup / rol)
```

- **Kurum kurulumu:** realm şablondan (`infra/keycloak/tenant-realm.json` + izin kataloğu) açılır; realm adı
  `t-<kısa ad>`; `tenants.idp_realm` sütunu (göç). Organizasyon modeli kalkar.
- **Giriş:** portal önce kurumu bulur (e-posta alan adı → kurum, ya da kurumun adresi `acme.<portal>`), sonra o
  realm'e yönlendirir. Bir hesap tek kurumda (bugünkü kural aynen).
- **Doğrulama:** servisler belirtecin `iss`'inden realm'i, realm'den kurumu bilir; izinli realm listesi kurum
  dizininden (önbellekli), realm başına JWKS önbelleği.
- **Kurum yöneticisi:** rolleri, grupları ve atamaları portalın **Ayarlar › Roller** ekranından yönetir; portal
  Keycloak'a o realm'in yönetim istemcisiyle gider (Keycloak konsoluna kimse girmez). Kendini kilitleme yok: son
  `rol:sahip` kaldırılamaz; kimse kendi izinlerinden geniş rol tanımlayamaz / veremez.
- **Uygulamadaki kalanlar:** izin kataloğu (kodda) ve kaynak bağları (asistan / koleksiyon / bağlantı / görev
  kaydında: görme, kullanma, yönetme; özne grup ya da rol).
- **Ajan kullanıcıyı aşmaz:** harness bilgi ve araç erişiminde kullanıcının belirtecindeki izinleri ve gruplarını
  (kaynak bağlarıyla) uygular; görevde görev sahibinin güncel yetkisi (her koşuda yeniden).
- **API anahtarı:** anahtar oluşturanın izinleriyle sınırlı bir kapsam taşır (YT4).

## 5. Fazlar

- **YT0 — Envanter ve izin kataloğu (davranış değişmez).** Her uç → izin; denetimsiz uçlar listelenir ve kararı TL'ye
  gelir; katalog kodda; CI: her kurum ucu bir izne bağlı ya da açıkça "kurum üyesine açık".
  **Yapıldı (2026-11-17):** katalog tek dosyada (`backend/hisar_core/permissions.py`, kısıt kataloğu deseni; 37
  izin), 133 `require_role` ve 27 rol karşılaştırması izne çevrildi, sistem rollerinin varsayılanı bugünkü davranışla
  aynı (üyenin denetimli izni yok; yalnızca sahibe 6 izin), CI: katalog bütünlüğü, kullanılmayan izin, rol adıyla
  yetki yasağı (`tests/test_permissions.py`). **Uç düzeyi kapı (YT1.j):** erişim haritası
  (`apps/portal_api/api/platform/access_map.py`, 257 kurum ucu; ilk hâli API testleri koşarken her ucun koşulsuz
  istediği izinler ölçülerek), `current_principal` uygular, haritada olmayan uç reddedilir; CI
  `tests/test_access_map.py`. **Esneklik (TL 2026-11-18: "öneriler uygun … en baştan esnek bir kere yapalım"):**
  94 `MEMBER` uç kullanım / görme izinlerine bağlandı (`conversations.chat.use`, `studio.assistants.view`,
  `knowledge.collections.view`, `platform.catalog.view`, `harness.tasks.create`, `harness.memory.personal`,
  `voice.use`, `connections.links.own`; üye varsayılanı); rolsüz açık yalnızca 5 kimlik ucu. Kullanıcı, API anahtarı
  ve koruma kuralı listeleri yöneticide (`*.view`); yönetim alanlarına okuma izni (bağlantı, skill, değerlendirme,
  pazaryeri, sandbox, bildirim adresi) ve `IMPLIES` (yönetme okumayı kapsar). Kod ve arayüz rol adıyla karar vermez:
  izdüşüm kişinin rolleri ve etkin izinleri; sistem rolleri kurumca değiştirilmeyen şablon (`kc-sync-realms`
  katalogla eşitler), farklı ihtiyaca kurum kendi rolünü açar (YT2).
- **YT1 — Kurum başına realm ve rollerin Keycloak'a taşınması.** Realm şablonu, kurum kurulumu, giriş akışı (kurum
  bulma), realm başına doğrulama; sistem rolleri bileşik rol olarak; `users.role` Keycloak'ın izdüşümü olarak kalır
  (TL 2026-11-17: kaynak Keycloak, yalnızca UsersService yazar, `kc-sync-realms` uzlaştırır), `require_role` →
  `require(izin)`. Var olan kurumların taşınması (§6). SG-F2'yle aynı geçiş (belirteç zaten realm başına).
- **YT2 — Kurum rolleri ve gruba rol.** Ayarlar › Roller ekranı (rol tanımı, kullanıcıya / gruba atama, SSO grup
  eşlemesi, "neden yetkili" görünümü), denetim kaydı. **Yapıldı (2026-11-20, `docs/planlar/YT2.md`):** kurum rolü
  `hisar-portal`'da bileşik rol `rol:k-*`, gruplar Keycloak realm gruplarında (`users.groups` izdüşüm), gruba rol,
  SSO grup eşlemesi Keycloak IdP eşleyicisiyle, K4 yükseltme yasağı tek yerde (`domain/roles.py`), Ayarlar › Roller /
  Gruplar ve kişinin Erişim sekmesi, canlı senaryo `tests/live/test_roles_groups_live.py`. Kalan geçiş: ANAYASA §15.30.
- **YT3 — Kaynak düzeyi.** Asistan / koleksiyon / bağlantı / görev için görme, kullanma, yönetme; mevcut
  `allowed_groups` / `acl_groups` taşınır; harness'ta kullanıcıyı aşmama. **Yapıldı (2026-11-21,
  `docs/planlar/YT3.md`):** dört kademe kullanır < görür < düzenler < siler (asistan, koleksiyon; kurulu ajan, bağlantı,
  ses yalnızca kullanır), kural ve kayıt defteri `hisar_core/resource_access.py` (B6 katalog istisnası), göç 0104–0105,
  grup ağacı (Keycloak alt grupları, ad = yol, etkin gruplar), SSO öznitelik kuralı (gelişmiş grup eşleyicisi),
  koleksiyon arşivi ve doküman Silinenler'i, kademeyle kalıcı silmede dört göz (`resource_delete`), harness araç
  süzgeci, portal ekranları; görev kişisel kaldı (K10). Sapmalar YT3.md §9.
- **YT4 — API anahtarı kapsamı ve dört göz onaylayıcıları izinle.**

## 6. Var olan kurumların taşınması

**Tamamlandı (yerel ve sunucu, 2026-11); taşıma aracı 2026-11-20'de kaldırıldı.** Aşağısı tarihçedir.
Açık kullanan yok (TL); yerelde ve sunucuda deneme kurumları var. `make kc-migrate-realms [t=<kurum>]`: her kurum
için realm açar (yoksa), üyeleri **aynı kimlikle** (`sub`) taşır, rolü bileşik role eşler. **TL kararı (2026-11-17):
"kimliği koru", "parola belirleme e-postası".** Kimlik iki realm'de aynı anda olamadığı için hesap `hisar`
realm'inden okunur, yedeği `infra/backups/kc-migrate-<zaman>.jsonl`'a yazılır, silinir ve kısmi içe aktarmayla
(`id` korunur — ölçüldü) kurum realm'ine alınır; kişi kimliğini tutan tablolar (yaklaşık 20) değişmez. Parola özeti
taşınmaz: federe bağlantısı olmayan herkese parola belirleme e-postası. Federe bağlantı yalnızca sağlayıcı kurum
realm'indeyse taşınır. SSO kurum realm'inde (YT1.i): operatör onayı sağlayıcıyı kurumun realm'ine kurar, giriş
alan adına göre `kc_idp_hint` ile doğrudan sağlayıcıya; başvuru realm'inde canlı SSO'su olan kurum için taşıma
"SSO YENİDEN ONAY GEREKİR" der (OIDC sırrı saklanmadığından sağlayıcı kopyalanamaz). Yeniden uygulanabilir (taşınan atlanır); geri alma
`make kc-restore-realms f=<yedek>`. Kurumun `hisar` organizasyonu taşıma doğrulandıktan sonra silinir (TL onayıyla).

**Eski yolun kaldırılması — tamamlandı (2026-11-20; TL onayı, bütün kurumlar kurum realm'inde).** Kurulum yalnızca
kurum realm'i (organizasyon yolu ve `hisar-admin` kullanımı koddan çıktı; `tenants.idp_org_id` göç 0102 ile düştü);
oturum izinleri yalnızca belirteçten (rolden türetme geri dönüşü yok); SSO'da organizasyon dalı yok; başvuru
realm'iyle (`hisar`) giriş kurum oturumu açmaz, yalnızca başvuru; taşıma araçları (`kc-migrate-realms`,
`kc-restore-realms`) kaldırıldı — parola e-postasını yeniden gönderme (`make kc-setup-email`) kaldı; canlı testler
kurum realm'ine göre yenilendi ve kasasız koşar (2026-11-20): kurum ops-api CLI'ıyla onaylanır (`approve`,
`suspend`, `reactivate`), giriş yapan testler çalışan portal-api'ye Traefik üzerinden gider, realm master
yöneticisiyle silinir; süreç içi kod kasanın yalnızca yerel `live-tests` kimliğiyle alınan geçici veritabanı
kullanıcısıyla (`make test-live`, docs/04). `hisar-admin`
istemcisi realm dosyasından ve canlı Keycloak'tan kalktı (2026-11-20); `hisar` realm'indeki eski organizasyonlar
silindi ve organizasyon özelliği kapandı (TL onayıyla). Başvuru realm'inin giriş hatası realm başına metinle (`make kc-portal`) portalın e-posta
adımını gösterir: kurum üyesinin hesabı orada yok, "parola yanlış" yanıltıcıydı. `KC_ADMIN_CLIENT_SECRET` kasa
yapılandırmasından (`infra/openbao/services.toml`) ve `.env.example`'dan kalktı (2026-11-20; kasadaki kopya
`make bao-import`, `.env`'deki `make bao-env-prune` ile gider).

## 7. Riskler

- Realm şablonu değişince N realm'e uygulanmalı: `make kc-sync-realms` (yeniden uygulanabilir, kurum başına fark
  raporu); CI şablonu doğrular.
- Realm sayısı yüzlerin üstüne çıkarsa Keycloak kümesi parçalanır (F3; realm → küme eşlemesi kurum dizininde).
- Giriş akışı değişir (kurum bulma adımı); SSO'lu kurumda IdP yönlendirmesi realm'inde. Ön yüz ekranı (portal-screen
  akışı) ve e2e.
- Keycloak 26.7.5'te organizasyon grubu rolü çalışmıyor; ileriki sürümde çalışırsa bu karar yeniden açılmaz (realm
  yalıtımı daha güçlü), not olarak kalır.
