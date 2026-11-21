# YT3 — Kaynak düzeyinde yetki: ürün başına kullanır / görür / düzenler / siler, grup ağacı, SSO öznitelikten grup

**Durum: yapıldı (adım 1–9, 2026-11-21); onay TL, 2026-11-20: "uygundur başla"; kararlar 4–6 TL, 2026-11-21: "hepsi
uygundur".** Uygulamadaki sapmalar §9. TL (2026-11-20): "görmek asistanı kullanmak değil mi … bir asistan
create edilebilir, read edilebilir, edit edilebilir. Bir de üretilen ürünü kullanan insanlar olur" · "pazaryeri
içinde bunu ekle, ayrıca daha karmaşık organizasyonlar olacak, grup dışında departman vs … kullandırma senaryoları
için nasıl yapacağız" · "evet planı güncelle" · "silme kuralını da eklemek lazım sanki, ama bunu dikkatli yapmak
lazım". Üst plan `YT.md` (onaylı, 2026-11-17) §2 ("bir asistanı / koleksiyonu
kim görür, kullanır, yönetir: kaydın yanında, veritabanında; özne Keycloak grubu"), §4 ("ajan kullanıcıyı aşmaz"),
§5 YT3. YT0–YT2 bitti: izinler katalogda ve belirteçte, gruplar Keycloak realm gruplarında (düz liste), `users.groups`
izdüşüm, SSO grup eşlemesi Keycloak IdP eşleyicisiyle.

## 1. Bugün

- **Asistan:** `assistants.allowed_groups` (AY). Boş = kurumdaki herkes; dolu = yalnızca bu gruplar + `content.view_all`
  (yönetici). **Tek kademe:** kullanabilen tanımın tamamını da okur (`GET /assistants/{id}` talimat, araçlar,
  koleksiyonlar dahil döner). Bütün kanallar `studio.contract.can_use` kuralıyla (portal sohbeti, görev sahibi her
  koşuda, gömmede imzalı oturumun grubu, alt asistan, **sesli görüşme** — `/voice/agent/sessions` asistanı aynı
  servisten alır; API anahtarında kısıtlı asistan kapalı).
- **Koleksiyon:** `collections.allowed_groups`, aynı kural; parçalarda `chunks.acl_groups` kopyası (vektör süzgeci).
- **Düzenleme:** yalnızca modül izniyle, kurumun bütün kaynakları için (`studio.assistants.manage` 23 uç,
  `studio.assistants.publish`, `knowledge.collections.manage` 5 uç).
- **Silme:** asistanda iki aşama (AR, ADR-074): arşiv (geri alınır, `studio.assistants.manage`) → kalıcı silme
  yalnızca arşivden, yalnızca sahip (`studio.assistants.delete`), süren koşu / görev / onu alt asistan yapan asistan
  varsa engellenir, öncesinde etki ekranı. **Koleksiyon ve doküman ise tek adımda kalıcı** gider
  (`knowledge.collections.manage`; dokümanlar, parçalar, ham dosyalar aynı anda) — arşiv, geri alma, etki ekranı yok.
- **Grup kısıtı olmayanlar:** pazaryerinden kurulan ajan (`installations`), bağlantı (`mcp_connections`, MCP + REST),
  ses kütüphanesindeki sesler (`voice_profiles`; klonlanmış ses `voice.use` taşıyan herkese açık).
- **Gruplar düz liste** (`^[a-z0-9][a-z0-9_-]{0,40}$`); departman / birim / lokasyon ayrımı yok. SSO'da yalnızca
  grup talebinin değeri eşlenir (YT2 K7), departman gibi öznitelikler eşlenmez.
- **Ajan kullanıcıyı aşmaz:** koleksiyonda var (portal sohbeti ve görevde kullanıcının gruplarıyla daraltma); araçta
  (bağlantı) yok.

## 2. Hedef

**Ürün başına üç kademe** (gruba verilir):

| Kademe | Ne yapar |
|---|---|
| **Kullanır** | Ürünü kullanır: asistanla sohbet / sesli görüşme / görev, koleksiyona soru, ajan, bağlantının aracını ajana kullandırma, sesle okuma. Tanımı görmez: yalnızca vitrin (ad, açıklama, görünüm). |
| **Görür** | Yapan taraf, salt okunur: talimat, ayarlar, sürümler, değerlendirme; koleksiyonda doküman listesi ve içeriği. Kullanmayı kapsar (deneyebilsin). |
| **Düzenler** | Taslak, test, yayın, arşiv / arşivden çıkarma; koleksiyona doküman yükler, dokümanı **Silinenler**'e taşır (geri alınır). Görmeyi kapsar. |
| **Siler** | Arşivdeki kaynağı kalıcı siler (engeller ve etki ekranından sonra). Düzenlemeyi kapsar. Seyrek verilir. |

**Oluşturma ve erişimi (grupları) değiştirme** yalnızca modül izniyle (kimse kendini ya da başkasını
kaynak üzerinden genişletemez — YT2 K4'ün kaynak karşılığı). Modül izinleri (`*.manage`, `content.view_all`) bugünkü
gibi bütün kaynakları kapsar; kaynak bağı ek yetki verir, hiçbir zaman eksiltmez.

| Ürün | Kullanır | Görür | Düzenler | Siler |
|---|---|---|---|---|
| Asistan (sohbet, sesli, gömme, görev, alt asistan) | ✓ | ✓ | ✓ | ✓ |
| Koleksiyon | ✓ | ✓ | ✓ | ✓ |
| Pazaryeri kurulu ajanı | ✓ | – (mühürlü) | – (modül izni) | – (kaldırma modül izni) |
| Bağlantı (MCP / REST) | ✓ | – | – (sır taşır, modül izni) | – (modül izni) |
| Ses kütüphanesindeki ses | ✓ | – | – (modül izni) | – (rıza akışı, modül izni) |

**Organizasyon: tek dil grup, ağaç.** Departman, birim, lokasyon, proje ayrı kavram değil, iç içe grup:
`departman/finans/muhasebe`, `lokasyon/istanbul`, `proje/kule`. Üst gruba verilen kademe alt gruplara iner (Finans'a
açılan asistanı Muhasebe de kullanır). Kişi birden çok ağaçta olabilir.

**Üyelik kaynağı:** elle (Ayarlar › Gruplar) · SSO öznitelikten (departman = Finans → `departman/finans`) · ileride
gerekirse LDAP / AD federasyonu (Keycloak'ın kendi yeteneği; bu planda yok).

**Kullandırma senaryoları:**

| Senaryo | Nasıl |
|---|---|
| Ürünü belli gruplar kullanır | Kullanır grubu (alt gruplar dahil) |
| "Finans, stajyerler hariç" | Dışlama kuralı yok (hata ve sızıntı kaynağı); alt gruba açılır (`departman/finans/kadrolu`) |
| "İstanbul'daki satış müdürleri" | SSO öznitelik eşlemesi kişiyi gruplara koyar; ürün kesişen gruba açılır (bkz. K3) |
| Aynı asistan herkese farklı veri | Koleksiyon kişinin gruplarıyla daralır (var); bağlantıda kişi başına OAuth (var); YT3 araçta da daraltır |
| Asistan yalnızca belli kanalda | Asistanın kanal ayarları (var) |
| Gruba kullanım kotası, zamana bağlı erişim | Bu planda yok; talep gelirse ayrı iş |

## 3. Kararlar (TL onayı istenen)

| # | Konu | Öneri |
|---|---|---|
| K1 | Kademeler | Dört kademe, kapsayan sırayla: **siler ⊃ düzenler ⊃ görür ⊃ kullanır**. Asistan ve koleksiyonda dördü; kurulu ajan, bağlantı, seste yalnızca kullanır (§2 tablosu). |
| K2 | Özne | **Yalnızca grup** (ağaç). Rolü olanlara açmak gerekirse rol gruba verilir (YT2). Kişiye doğrudan açma yok (tek kişilik grup). |
| K3 | "VE" koşulu (İstanbul **ve** satış müdürü) | Kademe listesi **VEYA**'dır (listedeki gruplardan birinde olan). VE gerektiğinde kesişim grubu açılır (`satis/istanbul-mudurler`); SSO'da bu grup için eşleyici iki özniteliği birden ister (Keycloak gelişmiş talep eşleyicisi birden çok talebi VE ile ve düzenli ifadeyle denetler). Kaynak üzerinde öznitelik kuralı (ABAC) **önerilmez**: her kaynakta kural dili, arama süzgecinde satır başına değerlendirme ve yeni teknoloji (OPA / Cedar) gerektirir; gerekirse TL'ye seçenek olarak gelir. |
| K4 | Grup ağacı | Keycloak alt grupları. Belirteçte tam yol (`full.path=true`; bugün `false`), saklanan değer baştaki `/` olmadan yol (`departman/finans`). Kişinin etkin grupları **girişte üst yollarıyla açılır** (`departman/finans/muhasebe` → `departman`, `departman/finans`, `departman/finans/muhasebe`); kayıtlardaki `&&` karşılaştırması ve arama SQL'i değişmez. Var olan düz gruplar kök grup olarak kalır, taşınacak veri yok. Rol üst gruptan alt gruba Keycloak'ta zaten iner. Derinlik ve ad sınırı `limits.toml` (K11). **Grup yeniden adlandırma / taşıma yok** (yol kayıtlarda saklı); gerekirse yeni grup + üyeleri taşı + eskisini sil. |
| K5 | SSO öznitelikten grup | Ayarlar › Gruplar'da grup başına "SSO kuralı": YT2'deki değer eşlemesi + **öznitelik adı seçilebilir** (kurumun onaylı SSO'sunun gönderdiği talepler: `department`, `title`, `office` …), değer tam eşleşme ya da `*` jokeri, birden çok koşul VE. Keycloak'ın aynı eşleyicisi (`oidc-advanced-group-idp-mapper` / `saml-advanced-group-idp-mapper`), FORCE eşitleme: kişi departman değiştirince sonraki girişte grubu da değişir. Kendi kural motorumuz yok. |
| K6 | Saklama | **Kaydın yanında dizi sütunları**, ayrı bağ tablosu değil. Asistan ve koleksiyon: `allowed_groups` (kullanır, var olan, anlam aynen) + `view_groups` + `edit_groups` + `delete_groups`. Kurulu ajan, bağlantı, ses: `allowed_groups`. Hangi tablonun hangi sütunu tek kayıt defterinde (`hisar_core/resource_access.py` `RESOURCES`): grup silmede temizlik, kullanım sayısı ve kişinin Kaynaklar görünümü oradan; yeni ürün bir satır + göç. Ayrı tablo reddedildi: çok biçimli kaynak kimliği yabancı anahtar taşımaz (yetim bağ riski), arama süzgecine birleştirme ekler. |
| K7 | Kullanırın tanımı görmemesi | **Davranış değişikliği:** bugün asistanı kullanan tanımın tamamını okuyabiliyor. YT3'te kullanıcıya vitrin şeması (ad, açıklama, görünüm, açılış soruları); talimat, araçlar, koleksiyonlar, sürümler `görür`'den itibaren. Modül karşılığı: `studio.assistants.manage` (IMPLIES ile görür). Ön yüzde kullanıcı asistanı sohbet ekranından açar, Studio düzenleyicisi açılmaz. |
| K8 | Yayın | `düzenler` taslak + test + yayın. Kurumda dört göz açıksa (ADR-052) yayın isteği bugünkü gibi onaya düşer; onaylayıcı değişmez (YT4). |
| K9 | Bağlantı ve ajan | Gruplu bağlantı: grubu dışındaki kişinin sohbetinde / görevinde / sesli görüşmesinde o bağlantının araçları ajana verilmez (hiç görünmez); API anahtarı kanalında kapalı (K1 a kuralı); gömmede imzalı oturumun grubu. Alt asistan son kullanıcının anahtarıyla, aynı süzgeç. Studio bağımlılık uyarısı: asistanın kitlesi bağlantının (ya da kullandığı sesin) gruplarını aşıyorsa uyarı, engel değil. |
| K10 | Görev ve toplu ses işi | Kaynak bağı yok, kişisel kalır (sahip + `*.manage_all` / `view_all`). Görevde her koşuda sahibin güncel erişimi (asistan, bağlantı, ses) yeniden denetlenir (bugünkü desen). |
| K12 | Silme: iki aşama her yerde | **Hiçbir kaynak tek adımda kalıcı gitmez.** (a) Asistan: bugünkü arşiv → kalıcı silme akışı aynen; kalıcı silme `siler` kademesine ya da `studio.assistants.delete`'e (sahip) açılır. (b) **Koleksiyona arşiv eklenir** (asistanınkiyle aynı desen): arşivdeki koleksiyon aramada ve asistanlarda kullanılmaz, dokümanları durur, geri alınır; kalıcı silme yalnızca arşivden, etki ekranıyla (bağlı asistanlar, doküman sayısı, son 30 gün arama), yeni izin `knowledge.collections.delete` (sahip varsayılanı) ya da `siler` kademesi. (c) **Doküman silme Silinenler'e** (yumuşak silme): parçalar aramadan hemen çıkar, kayıt ve ham dosya `deleted_retention_days` (30) gün durur, geri alınır; süre dolunca süpürücü kalıcı siler. (d) Bağlı kullanım varken kalıcı silme engellenir (asistanda bugünkü engeller; koleksiyonda süren alım işi). |
| K13 | Silmenin güvenceleri | Kalıcı silmede ad yazarak onay (ön yüz), denetim kaydı (kim, ne, etki özeti); kurumda dört göz açıksa **kaynak düzeyinde verilen** kalıcı silme isteği onaya düşer (`change_requests` yeni tür `resource_delete`; modül izniyle silen sahip için bugünkü gibi doğrudan). Kişisel veri silme talebi (KVKK) için sahibin "hemen imha" yolu kalır: Silinenler'deki dokümanı ve arşivdeki kaynağı süre beklemeden kalıcı siler. |
| K11 | Sınırlar | `limits.toml` (parametrik, panelden): `resource_groups_max` (kaynak başına kademe başına, 20; 0–200; bugün kodda sabit), `group_depth_max` (4; 1–8), `group_sso_rules_max` (grup başına koşul, 5; 0–20), `deleted_retention_days` (Silinenler'de bekleme, 30; 1–365). Grup adı segment başına bugünkü desen, tam yol ≤ 200 karakter. |

## 4. Tasarım

**Kural tek yerde (saf):** `hisar_core/resource_access.py`
```
Level = USE < VIEW < EDIT < DELETE
effective(groups)                    = her yolun bütün üst yolları                    (girişte bir kez)
level(principal, res, module_perms)  = DELETE modül silme izni ya da groups ∩ delete
                                       EDIT  modül düzenleme izni ya da groups ∩ edit
                                       VIEW  modül görme izni ya da groups ∩ view
                                       USE   view_all ya da allowed boş ya da groups ∩ (allowed ∪ view ∪ edit ∪ delete)
                                       None  aksi
RESOURCES = {assistant: (assistants, allowed/view/edit), collection: (...), installation: (installations, allowed),
             connection: (mcp_connections, allowed), voice: (voice_profiles, allowed)}
```
Bugünkü `studio.contract.can_use`, `knowledge.contract.can_view`, harness `_may_use` bunu çağırır (imzalar korunur).
Boş `allowed` ama dolu `view` / `edit`: herkes kullanır, yalnızca o gruplar görür / düzenler.

**Etkin gruplar:** `users.groups` izdüşümü ve oturumdaki gruplar üst yollarla açılmış hâliyle (Principal,
`CallerKey.user_groups`, gömme oturumu); açma tek fonksiyon. Gömmede kurumun imzaladığı grup adları da aynı açmadan
geçer.

**Parça süzgeci:** `chunks.acl_groups` = `allowed ∪ view ∪ edit ∪ delete` (allowed boşsa boş). Yazan yer bugünkü gibi tek
(koleksiyon grubu değişince `UPDATE chunks`, alım işi). Arama SQL'i değişmez.

**Uç kapısı:** erişim haritasında kaynak kademesine açılan uçlar (asistan okuma / düzenleme / görünüm / gömme / yayın /
sürümler / arşiv; koleksiyon düzenleme, doküman listesi / yükleme / silme) modül `*.view` ister, kaynak başına karar
serviste: kullanamıyorsa **404** (varlık sızmaz), kullanıp kademesi yetmiyorsa **403**. Oluşturma, kalıcı silme,
erişim değiştirme `*.manage`'da kalır. CI (`test_access_map.py`): kaynak kademeli uçlar adıyla listede.

**Yanıtlar:** asistan ve koleksiyon çıktısında kişiye özel `access: "use" | "view" | "edit"` ve (yalnızca erişimi
değiştirebilene) `view_groups` / `edit_groups`. Kullanıcıya (`use`) asistan vitrin şeması (K7). Ön yüz düğmeleri
`access`'e göre; rol adına bakmaz.

**Grup ağacı (Keycloak):** `keycloak_realm_groups.py` alt grup açar (`POST /groups/{id}/children`), yolu çözer
(`GET /group-by-path/{path}`); şablon ve `kc-sync-realms`: grup üyelik eşleyicisinde `full.path=true`. Silmede
alt gruplar Keycloak'ta birlikte gider; kayıtlardaki yollar önekle temizlenir (`RESOURCES` üzerinden, tek işlemde).

**SSO kuralı:** `GroupsService.set_sso` YT2'deki eşleyiciyi genişletir: `claims` listesi `{ad, değer}` (VE), değerde
`*` → düzenli ifade (`are.claim.values.regex`), öznitelik adı onaylı SSO'nun bilinen talepleri ya da serbest (biçim
denetimli). SAML'da öznitelik adı aynı alanda. Eşleyici adı grup yolundan türetilir (bugünkü gibi); grup silinince
eşleyicileri de silinir.

**Silme akışı (K12, K13):** koleksiyon arşivi asistan arşivinin eşi (`archive`, `unarchive`, `archive-impact`,
`delete` uçları; arşivdeki koleksiyon `visible_collections` ve aramada yok, alım işi reddedilir). Doküman yumuşak
silme: `documents.deleted_at`, parçalar `is_active=false` (arama SQL'i zaten süzüyor), `GET
/collections/{id}/trash`, `POST /documents/{id}/restore`, `DELETE /documents/{id}?purge=true` (sahip); süpürücü
(bugünkü nesne deposu süpürücüsünün yanında, DBOS zamanlayıcısı) süresi dolanı kalıcı siler. Kalıcı silmenin
kendisi bugünkü kod (doküman / parça / ham dosya, olayla bağlar). Dört göz: `resource_delete` isteği onaylanınca aynı
servis çağrısı.

**Grup silme ve kullanım sayısı:** `RESOURCES` bütün tablolarda grup yolunu ve alt yollarını sayar / temizler.

**Denetim kaydı:** var olan `assistant.access` / koleksiyon kayıtları üç kademeyi yazar; kurulu ajan, bağlantı, ses
için `<tür>.access`; SSO kuralı değişikliği `group.sso`.

**Kişinin Erişim sekmesi (YT2):** "Kaynaklar" bölümü: kişinin (etkin) grupları üzerinden kullandığı / gördüğü /
düzenlediği ürünler ve hangi grup üzerinden.

## 5. Adımlar (adım başı commit)

1. **Kural + göç + kısıtlar.** `hisar_core/resource_access.py` (kademe kuralı, etkin gruplar, `RESOURCES`); göç 0104:
   `assistants.view_groups/edit_groups/delete_groups`, `collections.view_groups/edit_groups/delete_groups`,
   `collections.archived_at/archived_by`, `documents.deleted_at/deleted_by`, `installations.allowed_groups`,
   `mcp_connections.allowed_groups`, `voice_profiles.allowed_groups` (`text[] NOT NULL DEFAULT '{}'`, RLS aynen);
   `can_use` / `can_view` / `_may_use` kurala bağlanır; üç kısıt anahtarı (`limits.toml`, katalog, docs/11). Birim
   testleri (kural tablosu).
2. **Grup ağacı.** Keycloak adaptörü alt grup ve yol; grup adı = yol; `full.path=true` (şablon + `kc-sync-realms`,
   var olan düz gruplar kök olarak aynen); etkin grupların açılması (giriş, izdüşüm, harness anahtarı, gömme);
   grup silmede önekle temizlik; Gruplar API'si (`parent`), derinlik sınırı. Testler + yerel Keycloak'ta canlı.
3. **SSO öznitelik kuralı.** `set_sso` koşul listesi (VE, joker); OIDC + SAML eşleyici yapılandırması; API ve şema;
   canlı test (yerel Keycloak'ta eşleyici kurulur, okunur, silinir).
4. **Koleksiyon.** Depo, servis, şema: dört kademe; parça ACL birleşimi; doküman listesi `görür`, yükleme ve
   düzenleme `düzenler`; erişim haritası; API / DB testleri (çapraz kurum, grup dışı 404, kademe yetmezse 403, alt
   grup üyesi arar, arama süzgeci gerçek Postgres).
5. **Silme (K12, K13).** Koleksiyon arşivi + etki + kalıcı silme yalnızca arşivden; doküman Silinenler (geri al,
   süpürücü, sahibin hemen imhası); asistan kalıcı silmesi `siler` kademesine; `knowledge.collections.delete` izni
   (katalog, `kc-sync-realms`); dört göz `resource_delete`; denetim kaydı. Testler: arşivdeki koleksiyon aramada ve
   asistanda yok, geri alınca döner; Silinenler'deki doküman aramada yok, süre dolunca gider; `düzenler` kalıcı
   silemez; dört göz açıkken kaynak düzeyi silme onaya düşer.
6. **Asistan.** Depo, servis, şema: dört kademe, `access`, vitrin şeması (K7); okuma / düzenleme / yayın / arşiv /
   gömme / görünüm uçları kademeye; erişim uçları modül izninde; sesli oturum aynı kuraldan; API testleri.
7. **Kurulu ajan, bağlantı, ses + harness.** Üçüne `allowed_groups` (servis, şema, uç; yönetim modül izninde);
   pazaryeri çözümleyicisi kuralla; `mcp_bindings` süzgeci (portal, görev, gömme, ses, API anahtarı, alt asistan);
   ses kullanımında (`/voice/speech`, sesli asistanın sesi) kural; studio bağımlılık uyarısı; grup silmede sayım.
   Harness testleri: grup dışındaki kişinin koşusunda araç yok; görevde sahip gruptan çıkınca sonraki koşuda yok.
8. **Portal.** Ayarlar › Gruplar ağaç görünümü (alt grup aç, yol), grubun SSO kuralı (öznitelik + değer, VE);
   asistan Erişim paneli ve koleksiyon düzenleme: "Kullananlar / Görenler / Düzenleyenler / Silebilenler" (grup seçici, alt grupları
   kapsadığı notuyla); kurulu ajan, bağlantı, ses ayrıntısında "Kullananlar"; düğmeler `access`'e göre; kullanıcı
   asistanı vitrinden açar; kişinin Erişim sekmesinde Kaynaklar; koleksiyon arşivi ve etki ekranı, doküman Silinenler sekmesi, kalıcı silmede ad
   yazarak onay. Çeviri, OpenAPI + tipler; tarayıcıda ekran görüntüsü
   (masaüstü + mobil).
9. **Canlı senaryo + belge.** `tests/live/test_resource_access_live.py` (gerçek Keycloak: kişi alt gruba girer → üst
   gruba açık asistanı kullanır; `düzenler` grubunda düzenler; gruptan çıkınca sonraki belirteçte 404); docs/02, 03,
   07, 10, 18, ANAYASA ilgili madde, YT.md §5, `mimari-harita.md` + artifact.

## 6. Bilinçli sınırlar (YT3)

- Özne yalnızca grup (K2); dışlama kuralı yok; kaynak üzerinde öznitelik kuralı (ABAC) yok (K3).
- Grup yeniden adlandırma / taşıma yok (K4).
- Doküman düzeyi ACL yok (parçalar koleksiyonun kademelerini taşır).
- Gruba kota, zamana bağlı erişim, LDAP / AD federasyonu yok.
- Skill, değerlendirme seti, telaffuz sözlüğü, toplu ses işi modül izninde ya da kişisel.
- API anahtarı kapsamı ve dört göz onaylayıcıları YT4.

## 7. Doğrulama

- Birim: kademe kuralı (boş / dolu, kapsama sırası, modül izni), etkin grup açma (derinlik, çoklu ağaç), parça ACL
  birleşimi, araç süzgeci kanallara göre, K2/K4 sınırları (kaynak düzenleyicisi erişimi değiştiremez, silemez).
- API / DB: çapraz kurum 404, grup dışı 404, kademe yetmezse 403, kullanıcıya vitrin şeması, arama süzgeci (gerçek
  Postgres).
- Silme: §5 adım 5 testleri; kalıcı silmeden sonra doküman / parça / ham dosya / bağ kalmaz (bugünkü silme testleri).
- Canlı (yerel Keycloak): alt grup + yol belirteçte, SSO öznitelik eşleyicisi kurulur / okunur / silinir, §5 adım 9.
- ruff (backend + evals), pytest (pipefail), tsc -b, eslint, prettier, vitest; e2e yalnızca TL isterse.

## 8. Sunucu

Normal `update.sh`: göç 0104 (yalnızca sütun ekler; var olan doküman ve koleksiyonlar etkin kalır), yeni kısıt anahtarları → bütün uygulama servisleri yeniden
kurulur, `kc-sync-realms` grup eşleyicisini `full.path=true` yapar (var olan düz gruplarda belirteç değeri değişmez:
kök grubun yolu adıyla aynı, baştaki `/` atılır). Kasa değişmez. SSO öznitelik kuralı gerçek IdP'yle ilk SSO'lu
kurumda denenir (YT2'deki açık madde ile birlikte).

## 9. Uygulamadaki sapmalar ve notlar

- **Tek erişim kuralı** (§4 grup silme): bir kaynağın kullanır listesi yalnızca silinecek grubun (ve alt gruplarının)
  yollarından oluşuyorsa grup `force` ile de silinmez (`group_sole_access`): temizlik listeyi boşaltır, boş liste
  kurumdaki herkes demektir. Önce kaynağın erişimi değiştirilir. Bu denetim kullanım sayımından önce yapılır.
- **Grup silmede modül başına adaptör:** `RESOURCES` yalnızca kayıt defteri; sayım, temizlik ve Kaynaklar okuması her
  tabloda sahibi modülün `GroupReferences` adaptörüyle (`modules/<modül>/adapters/pg_group_refs.py`; B1), platformun
  işleminde. Koleksiyonda parça kopyası `VectorIndex` üzerinden.
- **`users.groups` açılmadan saklanır** (§4 "etkin gruplar"): izdüşüm doğrudan üyelikleri (yol) tutar; üst yollara
  açma denetim anında (`effective_groups`: Principal, harness anahtarı, görev sahibi, gömme oturumu).
- **SSO'da `values` kalır:** `PUT /settings/groups/{name}/sso` hem `rules` (eşlemenin tamamı) hem YT2'nin `values`
  biçimini alır; `values` yalnızca onaylı grup talebindeki tek koşullu kuralları değiştirir, öznitelik kurallarına
  dokunmaz. YT2'nin saklı eşleyicileri tek koşullu kural olarak okunur.
- **`group_sso_rules_max` kural başına koşul** (K11'de "grup başına koşul"): grup başına kural sayısı YT2'nin
  `group_sso_values_max`'ı (kural başına bir Keycloak eşleyicisi).
- **Arama süzgeci kademelerin birleşimiyle** (§4 "arama SQL'i değişmez"): parça ACL'i gibi koleksiyon ACL'i de arama
  ve harness süzgecinde dört kademenin birleşimi (görür / düzenler / siler grubu kullanır sayılır).
- **Yalnızca kullanan doküman listesini görmez:** doküman listesi ve içeriği görür kademesinden (K1 tablosunun
  sonucu; bugün kullanabilen listeyi görüyordu). Doküman içeriğinde parça süzmesi kalktı (doküman düzeyi ACL yok).
- **Arşiv alım sürerken engelli:** alım süren doküman varken koleksiyon arşivlenmez (`collection_busy`) ve kalıcı
  silinmez (`collection_delete_blocked`; K12 d yalnızca kalıcı silmeyi sayıyordu).
- **Etki ekranında `searches_30d: null`:** son 30 gün arama sayısı tutulmuyor (arama kaydı yok); alan boş döner,
  ekran göstermez.
- **Sihirbazda erişim alanı yok:** Temel adımındaki serbest metin "Kimler kullanabilir" kalktı; erişim oluşturduktan
  sonra asistanın Erişim panelinden (dört kademe, grup seçici).
- **Bağımlılık uyarısı grup adı vermez:** `connection_narrower_access` / `voice_narrower_access` bağlantının ya da
  sesin daha dar gruba açık olduğunu söyler, grup adlarını yazmaz; uyarı görür kademesine açık.
- **Kurulu ajan için portal ekranı yok:** erişim yalnızca API'de (`PUT /marketplace/installations/{slug}/access`);
  §5 adım 8'deki "kurulu ajan ayrıntısında Kullananlar" yapılmadı (bağlantı ve seste var).
- **Sözleşme paketleri** (400 satır sınırı): `modules/knowledge/contract` (core + records) ve
  `modules/evaluation/contract` (core + patterns) pakete ayrıldı; studio'da yaşam döngüsü uçları `lifecycle.py`,
  skill şemaları `skill_schemas.py`; SSO grup kuralları `domain/sso_groups.py`.
- **`voice.library.manage` kullanmayı kapsar:** ses kuralında (`may_use_voice`) modül izninin karşılığı düzenler
  (kullanır dahil); `content.view_all` kullanır. Portal ve voice-service aynı girdiyi verir.
- **Kısıtlı bağlantıya OAuth kapalı:** kullanamadığı bağlantıda `POST /mcp/oauth/start` 404 (varlık sızmaz), akış
  sürerken gruptan çıkılırsa geri dönüş tamamlanmaz; "Bağlı hesaplarım" listelemez. Kendi bağlı hesabını kaldırma
  açık kalır.
- **Erişim için ayrı ajan cümlesi:** erişimle düşen bağlantı varsa ortam bölümüne "erişim izni yok, yöneticiden
  istenebilir" cümlesi (ad vermeden); "ulaşılamıyor" cümlesi yalnızca erişimle düşmeyen bağlantılar için.
- **Kişinin grup sayısı kodda sabit** (`MAX_GROUPS` = 20); `resource_groups_max` yalnızca kaynağın kademe listesi.
- **Grup kısıtları `/tenants/me`'de:** `resource_groups_max`, `group_depth_max`, `group_sso_rules_max` ön yüze kurumun
  kısıtlarından (grup seçici, derinlik, SSO düzenleyicisi).
- **Silme izni düzenleme vermez** (karar 10, TL 2026-11-21): `studio.assistants.delete` /
  `knowledge.collections.delete` modül karşılığı siler değil görür; bütün kaynakları (arşivdekiler dahil) görür ve
  arşivdekini kalıcı siler, düzenleyemez, arşivden çıkaramaz. Kaynakta siler kademesi düzenlemeyi kapsamaya devam eder.
- **Arşiv görünürlüğü iki modülde aynı** (denetim 2026-11-21 bulgu 5, TL "Uygundur yap"): arşivdeki koleksiyon da
  asistan gibi görür ve üstüne listelenir (önce düzenler); silme izni için ayrı dal kalktı.
- **Vitrinde açılış soruları** (karar 11, K7): `example_questions` asistanın şablonundan; sohbet ekranı asistan
  seçilince bunları öneri olarak gösterir (şablonsuz asistanda boş).
- **`studio.assistants.publish` → görür:** yayın izni olan, kademesi olmasa da tanımı görür ve yayınlar / sürüme
  döner (K8); ön yüzde yayın düğmeleri düzenler ya da yayın izniyle.
