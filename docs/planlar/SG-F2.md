# SG F2 — Kurum belirteci ve tek sunucuda sertleştirme (F1 ile birlikte sunucuya)

**Durum: tamamlandı (yerelde, 2026-11-19; sunucuya F1 ve YT1 ile birlikte tek güncellemede — TL: "hepsi bitince komple sunucuda büyük bir güncelleme yaparız"). Onay: TL, 2026-11-17: "uygundur commit et ve başla".** Kararlar (TL, 2026-11-17): K1–K6 önerileri uygun; yetki Keycloak'ta, kurum
başına realm (`docs/planlar/YT.md`, ölçüm §3). F2 ile YT0–YT1 aynı geçişte. TL (2026-11-17): "sunucuya f2 ile birlikte geçebilir miyiz? planı
yaz geliştirelim daha büyük geçelim". Üst plan: `docs/planlar/SG.md` (F2). F1 tamamlandı (`docs/planlar/SG-F1.md`).
Çalışma biçimi: plan → TL onayı → adımlar durmadan, adım başı commit, faz sonunda tek rapor; sapmada sorulur.

## 1. F1 sonrası durum: kurum bilgisine nereden güveniyoruz

| Yol | Kurumu kim söylüyor | Doğrulayan | Ele geçen bir serviste ne olur |
|---|---|---|---|
| Portal sohbeti → agent-service | portal-api'nin bastığı kısa ömürlü LiteLLM anahtarı (takım = kurum, gruplar anahtar metadata'sında) | agent-service, anahtarı LiteLLM'e sorarak | portal-api her kurum adına anahtar basabilir (geçit takımsız anahtarı engeller ama kurum seçimini değil); gruplar da portalın iddiası |
| Kurumun API'si → agent-service, rag-service, voice-service | müşterinin LiteLLM anahtarı | servis, anahtarı LiteLLM'e sorarak (F0.1) | anahtar olmadan başka kurum adına işlem yok — **bugün de sağlam** |
| agent-service, runs-worker → rag-service | çağıranın taşıdığı müşteri / sohbet anahtarı (F0.1) | rag-service, LiteLLM'e sorarak | sağlam (anahtar gerekiyor) |
| agent-service, runs-worker → sandbox-service | agent-service'in HS256 ile imzaladığı kurum bildirimi (F0.2) | sandbox-service, ortak anahtarla | ele geçen agent-service **her kurumun** sandbox'ını açabilir |
| Arka plan işleri (görev, koşu, toplu ses, alma hattı) | DBOS iş kaydı (veriyle aynı işlemde yazılmış) | yok, veritabanı kaydına güvenilir | işi yazan servis neyi yazdıysa |
| Veritabanı (RLS) | servisin kurduğu `app.tenant_id` | Postgres, ama değeri servis seçer | ele geçen servis kendi modül tablolarında **her kurumun** satırını okur (F1 tabloyu daralttı, kurumu daraltmadı) |

**Sonuç.** Kalan açıklar iki yerde: (a) portal trafiğinde kurum ve grup iddiasının kaynağı portal-api, (b) servis içinde
kiracı bağlamı servisin elinde. F2'nin hedefi (a)'yı kimlik sağlayıcının imzasına bağlamak; (b) ayrı karar (K5).

## 2. Hedef

- **Kurum belirteci:** Keycloak'un imzaladığı (RS256), kısa ömürlü (≤ 5 dk), hedef kitlesi iç servisler olan JWT
  (portalın oturumunun yenileme belirteciyle aldığı erişim belirteci, §10.3). İçerik: `sub` (kullanıcı), `iss` (kurum
  realm'i), `tenant_id`, `aud` (`hisar-internal` dahil), `exp`, `azp` = `hisar-portal`, `permissions` (izinler),
  `groups` (kurum realm'indeki gruplar; K7). `org` ve `purpose` talepleri uygulanmadı (§10.3).
- **İç uçlar** kurumu ve kullanıcıyı yalnızca belirteçten ya da müşteri anahtarından okur; gövdedeki kurum alanları
  kalkar. Doğrulama çevrimdışı: Keycloak'un JWKS'i önbellekte (`PyJWT` zaten yığında), istek başına Keycloak çağrısı yok.
- **sandbox-service:** HS256 kurum bildirimi kalkar; yerine bütün çağrılarda (kullanıcı trafiği dahil; TL kararı
  d5ccbade) kasada imzalı iş belirteci: agent-service `sandbox-agent`, runs-worker `sandbox-runs` anahtarıyla imzalar,
  sandbox servis belirtecinin sahibini imzalayanla eşleştirir. İmzalayabilen servis ele geçerse her kurum adına
  imzalayabilir (§6; F3, iş yükü kimliği).

## 3. Kararlar (TL)

**K1 — Belirteci kim üretir.** *(Güncellendi §10.3: değişim kaldırıldı; kurum belirteci, oturumun yenileme
belirteciyle Keycloak'tan alınan erişim belirtecidir — hedef kitle eşleyicisiyle doğrulayıcıdan aynen geçtiği için değişim
dar kapsam üretmiyordu.)* İlk öneri: **Keycloak standart belirteç değişimi** (RFC 8693, Keycloak 26.2'den beri
yerleşik, sürümümüz 26.7.5; ölçümde `TOKEN_EXCHANGE_STANDARD_V2` etkin). portal-api kullanıcının oturumundaki
erişim belirtecini **kullanıcının kurum realm'inde** `hisar-internal` hedef kitleli, dar kapsamlı belirteçle değiştirir. Bunun için portal oturumu yenileme belirtecini **saklamaya başlar** (bugün yalnızca
`id_token`); Redis'te transit'le şifreli (`call-keys` anahtarı, F1.7 deseni). Reddedilen: (b) belirteci portal-api
imzalar — F0.2 ile aynı zayıflık; (c) her istekte Keycloak'a gidip yeni belirteç — gecikme ve Keycloak yükü.

**K2 — Kurum belirtece nasıl girer (güncellendi: kurum başına realm).** Kurum, belirteci imzalayan realm'dir: `iss`
= `…/realms/t-<kısa ad>`. Servisler izinli realm listesini kurum dizininden (önbellekli, kısa ad → `tenant_id`)
alır, realm başına JWKS önbelleği tutar; ayrıca belirtece realm'in sabit `tenant_id` iddiası (realm düzeyi sabit
eşleyici) konur ki veritabanı olmayan sandbox-service kimliği doğrudan alsın, iki bilgi tutarsızsa belirteç
reddedilir. Organizasyon modeli kalkar (YT §4).

**K3 — Kullanıcısız trafik (kurum API'si, görevler, arka plan koşuları).** Öneri: **kurum belirteci yalnızca kullanıcı
trafiğinde.** Kurum API'sinde müşteri anahtarı zaten uçtan uca kanıt (bugünkü gibi, aşağı geçer). Arka plan işinde
kanıt DBOS iş kaydı; sandbox'a giden arka plan çağrısı için agent-service/runs-worker işin kurumuyla **kasadan
(transit `sign`) imzalanmış kısa iş belirteci** kullanır: imza anahtarı kasadan çıkmaz, imzalama kasanın denetim
kaydına düşer. *(Güncellendi: agent-service de kendi anahtarıyla — `sandbox-agent` — imzalar, çünkü müşteri API'si
ve gömme sohbetleri kodu eşzamanlı çalıştırır ve sandbox anahtarı doğrulayamaz; TL kararı d5ccbade, §6.)* Reddedilen: Keycloak'ta kurum başına istemci
(yönetim yükü, sırlar çoğalır, servis yine istediği kurumun istemcisini seçer).

**K4 — Geçiş biçimi.** Öneri: iki kip yok, **tek seferde** (TL: kesinti kabul, açık kullanan yok). Eski HS256 bildirim
ve gövdedeki kurum alanları aynı commit dizisinde kalkar; `SANDBOX_TENANT_KEY` emekliye.

**K5 — Veritabanında kiracı bağlamını kanıta bağlamak (SG F2 madde 3, "yüksek güvence").** Seçenekler:
- (a) **Şimdi yok** (öneri): her servisin modül alanı F1'de daraldı; RLS bağlamı servisin elinde kalır. Bunu banka
  kurulumuna (F4) bırakırız.
- (b) Postgres'te `SECURITY DEFINER` işlev, kasanın transit'le imzaladığı kısa "kiracı bileti"ni doğrulayıp
  `app.tenant_id`'yi kurar; uygulama `set_config`'i doğrudan çağıramaz. Postgres'in RS256 doğrulaması yok; transit
  HMAC anahtarını veritabanına vermek gerekir (anahtar kasadan çıkar — §7.16 ile çelişir) ya da her işlemde kasaya
  doğrulatma (gecikme). Arka plan işleri ve DBOS da bilet ister. Büyük iş; ayrı plan.

**K6 — Birlikte geçecek ek paketler ("daha büyük geçelim").** Öneri sırasıyla:
- **P1 — Tek sunucuda ağ ayrımı (SG B7, F3'ün ara adımı):** `default` ağı kalkar; postgres yalnızca veritabanı
  istemcilerinin ağında (`db`), redis yalnızca istemcilerinin ağında (`cache`), nesne deposu kendi ağında
  (`objects`), LiteLLM yalnızca model istemcilerinin ağında (`llm`). Her servis yalnızca ihtiyaç duyduğu ağa bağlı;
  compose testi "servis X yalnızca şu ağlarda" kuralını denetler. Uygulama kodu değişmez.
- **P2 — Belirteç örtüşmesi ve döndürme provası:** iç belirteçlerde eski / yeni birlikte geçerli (çağrılan iki
  değeri kabul eder; `make secret-rotate` önceki değeri bir süre `_PREVIOUS` olarak tutar). Sunucuda ilk döndürme
  provası kesintisiz yapılır.
- **P3 — Yeniden başlatma tatbikatı (geçişin kabul ölçütü):** koşu sürerken runs-worker ve agent-service yeniden
  başlatılır, koşu checkpoint'ten tamamlanır; kasa yeniden başlatılır, servisler kira süresince çalışır ve
  toparlanır. Betik: `make drill-restart` (yerelde ve sunucuda).
- **P4 (ertelenmesi önerilir) — üçüncü taraf sırları kasadan** (`make bao-render`: Postgres, Redis, Keycloak,
  LiteLLM, nesne deposu değerleri dağıtımda kasadan geçici dosyaya; `.env`'de sır kalmaz). Bileşenlerin kendi
  yeniden başlatma ve parola değişim akışları var; F3'te ESO ile doğal çözülür. Tek sunucuda yapmak bakım yükünü
  artırır.

**K7 — Belirteç kimlik ve Keycloak'ın verdiği yetkiyi taşır (güncellendi: TL "yetkilendirme Keycloak üzerinden").**
Belirteçte: kullanıcı (`sub`), kurum (`iss` realm'i + `tenant_id`), hedef kitle, süre, amaç; **izin rolleri**
(`resource_access.hisar-portal.roles`: bileşik rollerden açılmış ince izinler) ve **gruplar** (kurumun realm'indeki
gruplar; SSO'dan gelenler yalnızca eşlenmişse). Uygulama izni belirteçten okur, Keycloak'a sormaz; değişiklik en geç
belirteç ömründe (5 dk) geçerli olur. Belirtece **girmeyenler:** kaynak bağları (hangi asistan / koleksiyon kime
açık; uygulamada, kaydın yanında) ve rol tanımlarının kendisi. Ölçüldü: grup → bileşik rol → izin rolleri belirtece
giriyor, gruptan çıkınca sonraki belirteçte düşüyor (YT §3).

**K8 — Uygulamada netleşenler (2026-11-19).**
- **Ses (TL: "biletle taze belirteç"):** görüşme belirteçten (5 dk) uzun sürer (en çok 10 dk). Bilet görüşme süresince
  geçerli bir yenileme yetkisi taşır (portalda `sess:renew:<özet>` → oturum, şifreli); voice-agent belirteç bitmeden
  `/voice/agent/org-token`'dan (servis belirteci `PORTAL_TOKEN_VOICE_AGENT`) taze belirteç alır, portal onu kişinin
  oturumundan Keycloak'tan alır. Oturum kapanınca 401, görüşme biter.
- **Kullanıcısız portal işleri (K3):** değerlendirme koşusu ve toplu ses ayrı amaçlı anahtar basar (`portal-job`):
  belirteç istenmez, kimlik iş kaydından (görev anahtarı gibi).
- **Yönetici grupları:** portal yöneticinin grubunu asistanın koleksiyonlarına göre genişletir; belirteç
  `content.view_all` taşıyorsa anahtardaki genişletilmiş gruplar kabul edilir, üyede yalnızca belirteçteki gruplar.
- **Önbellek payı:** portal sohbet koşusunun üst süresinden (180 sn) uzun (200 sn): koşu sırasında aşağı akışa giden
  belirteç düşmez.

## 4. Adımlar (adım başı commit)

1. **ADR-092 + ANAYASA §7.** Kurum belirteci; §7'ye "iç uçlar kurumu yalnızca belirteçten ya da müşteri
   anahtarından okur" değişmezi; §8 satırı (Keycloak standart belirteç değişimi, PyJWT — ikisi de yığında).
2. **Kurum realm şablonu (YT1 ile ortak).** `infra/keycloak/tenant-realm.json`: `hisar-portal` (izin rolleri
   katalogdan, sistem bileşik rolleri), `hisar-internal` hedef kitle istemcisi, belirteç değişimi izni yalnızca
   portal istemcisine, `tenant_id` sabit eşleyicisi, grup eşleyicisi, ömür 5 dk, realm yönetim istemcisi; kurum
   kurulumu realm açar (`tenants.idp_realm`, göç); `make kc-sync-realms` (yeniden uygulanabilir), var olan kurumlar
   için taşıma aracı (YT §6; taşıma bitti, araç 2026-11-20'de kaldırıldı).
3. **portal-api.** Oturum yenileme belirtecini transit'le şifreli saklar; `InternalTokens` portu ve Keycloak
   bağdaştırıcısı (değişim, belirteç süresince önbellek, süre dolmadan yenileme); sohbet, önizleme, değerlendirme,
   ses bileti çağrıları belirteci taşır. Oturum düşünce belirteç de düşer.
4. **`hisar_core.org_token`.** Doğrulama (izinli realm listesi, realm başına JWKS önbelleği, `aud`, `iss`, `exp`,
   `azp` = portal, `tenant_id` = realm'in kurumu), izinler ve gruplar; `Principal.require(izin)`; FastAPI
   bağımlılığı. Servis belirteci (çift başına) ayrı başlıkta kalır — ikisi birlikte zorunlu.
4b. **YT0 + YT1 (ayrıntı `docs/planlar/YT.md`).** İzin kataloğu, CI kapısı, `require_role` → `require(izin)`,
   `users.role` kalkar, giriş akışı kurum bulma adımıyla (portal-screen akışı, ekran görüntüsü).
5. **agent-service.** Portal kanalında kurum ve kullanıcı belirteçten; sohbet anahtarı yalnızca model çağrısının
   faturalaması için kalır (takım = belirteçteki kurum olmalı, değilse 403). Gruplar ve izinler belirteçten.
6. **rag-service, voice-service iç uçları.** Belirteç ya da müşteri anahtarı; gövdedeki kurum / grup alanları kalkar.
7. **sandbox-service.** HS256 bildirimi kalkar: kullanıcı belirteci ya da iş belirteci (K3, transit `sign` /
   `verify`); `SANDBOX_TENANT_KEY` emekli (kasadan ve Kubernetes Secret'ından silinir).
8. **P1 ağ ayrımı.** compose ağları, servis → ağ tablosu ve test; Traefik ve izleme ağları aynen.
9. **P2 belirteç örtüşmesi.** `match_service_token` çoklu değer, `secret-rotate` önceki değeri tutar, `make
   secret-retire name=<AD>` eskisini siler.
10. **P3 tatbikat betiği** ve yerelde koşusu.
11. **Belge ve harita.** docs/07, docs/08 (geçiş sırası), docs/18, mimari harita ve artifact'ler, SG.md durum.

## 5. Sunucuya birlikte geçiş (F1 + F2)

Tek bakım penceresi; komut komut adımlar, kontrol noktaları ve geri dönüş: `SG-F2-sunucu.md`. Sıra:

1. Yedek (`make backup`) → `git pull --ff-only` → `make env-sync` (yeni sır: `PORTAL_TOKEN_VOICE_AGENT`) →
   `make check-env`.
2. Ağ ayarı değiştiği için (P1) yığın bütünüyle durdurulur: `docker compose --profile app --profile monitoring
   --profile observability down` (birimler kalır) → `make up`.
3. `make bao-init` → `make migrate` (0097–0101) → `make bao-bootstrap` (iş belirteci anahtarları `sandbox-agent`,
   `sandbox-runs` dahil) → `make bao-import` (şifreli veri okunur kalsın diye `.env`'deki mevcut değerler kasaya).
4. `make kc-provisioner` → kurum realm'lerine taşıma (yapıldı; araç 2026-11-20'de kaldırıldı, ANAYASA §15.29) →
   `make kc-sync-realms` (şablon: izin rolleri, hedef kitle ve izin eşleyicileri).
5. `make up-app` (sandbox-service'e iş belirteci açık anahtarları dahil) → `make up-obs` / `make up-mon` →
   `make crypto-rewrap` → `make crypto-rewrap check=1`. Kullanıcılar yeniden giriş yapar (oturumdaki izinler girişte
   alınır, eski oturumda kurum belirteci yok).
6. Kabul: `make drill-restart t=<kurum> a=<asistan>` (7/7); `make sandbox-check`; portalda sohbet, RAG, sandbox,
   ses (uzun görüşmede belirteç yenilenir), bağlantı akışı (ekran görüntüsü).
7. `make bao-env-prune` → `make bao-snapshot` → `make bao-seal-export` (çevrimdışına) → `make bao-restore-verify`.
8. `make bao-root-revoke`; `infra/secrets/openbao-init.json` çevrimdışına, sunucudan silinir.

Geri dönüş: 3. adımdan önce önceki commit'e dönmek yeterli. 3. adımdan sonra veritabanı yedeği + önceki commit ile
`.env` yedeği (kasa öncesi) birlikte geri yüklenir; geri dönüş komutu ekrana basılır (DP deseni).

## 6. Bilinçli sınırlar (F2)

- Kurum API'si ve arka plan işlerinde Keycloak belirteci yok (K3): kanıt müşteri anahtarı ve iş kaydı.
- Veritabanı kiracı bağlamı servisin elinde (K5 a).
- **portal-api yönetim düzlemidir (§10.2).** Ele geçen portal-api oturumu açık kullanıcılar adına belirteç alabilir;
  ayrıca `portal-client` imzası her kurum realm'inde `hisar-realm-admin` (manage-users) olarak geçtiğinden **her kurumda**
  kullanıcı açıp rol atayabilir, kullanıcısız iş anahtarı (`task`, `portal-job`) basabilir. F2'nin kapattığı: etkileşimli
  portal trafiğinde kişi / grup / izin iddiasının portaldan alınması (iç servisler Keycloak'ın imzasına bakar) ve
  sandbox'ın ortak sırrı. Kapatmadığı: portal-api'nin kendisinin ele geçmesi — yönetimi ayrı bir servise almak ve iş
  kanıtını ayrı imzalayıcıya bağlamak F3 / F4. Keycloak'u ele geçirmek ayrı tehdit (F4: HSM, ayrıcalıklı erişim).
- **Kullanıcısız portal işi (§10.1):** `portal-job` anahtarı belirteçsizdir, kişi / grup / yönetici iddiası portalın.
  agent-service'te yalnızca değerlendirme kanalında geçer (yazma kuru); rag-service ve voice-service bu anahtarla gelen
  isteği iddiadaki gruplarla okur (kanal denetimi yok) — ele geçen portal-api bu yolla kurumun dokümanlarını arayabilir.
- **Sandbox (TL kararı, d5ccbade):** kullanıcı trafiği dahil kurum bildirimi kasada imzalı iş belirteciyle; agent-service
  ve runs-worker kendi anahtarıyla imzalar, sandbox servis belirtecinin sahibini imzalayanla eşleştirir. İmzalayabilen
  servis ele geçerse her kurum adına imzalayabilir (F3, iş yükü kimliği); her imza kasanın denetim kaydında.
- **Kurum belirteci = yenilemeyle alınan erişim belirteci (§10.3):** ayrı dar kapsam yok; ses yenileme yetkisiyle alınan
  belirteç de kullanıcının olağan belirtecidir (kapsamı görüşmeyle sınırlı değil, ömrü oturuma bağlı).
- Üçüncü taraf sırları `.env`'de (P4 ertelenirse).

## 7. Doğrulama

- Birim: belirteç doğrulama (imza, süre, hedef kitle, `azp`, yanlış kurum), JWKS döndürmesi, değişim önbelleği ve
  yenileme, iş belirteci (transit), ağ tablosu testi, çoklu belirteç kabulü.
- Tümleşik (yerel): portal sohbetinde belirteç uçtan uca; başka kurumun belirteciyle rag / sandbox → 404; belirteçsiz
  iç çağrı → 401; arka plan görevinde sandbox iş belirteciyle; ağ ayrımında yasak bağlantı kurulamıyor
  (postgres'e redis istemcisinden vb.).
- Yerel yığında portal akışları ekran görüntüsüyle; ruff, pytest (pipefail), tsc -b, eslint, prettier, vitest;
  e2e yalnızca TL isterse (geçiş büyük olduğu için önerilir: ayrı soru).

## 8. Kurum içi yetkilendirmeyle uyum (YT)

- Yetkinin kaynağı Keycloak (kurum realm'i): roller, gruplar, atamalar, SSO eşlemesi. Uygulamada yetki matrisi yok;
  yalnızca kodda izin kataloğu ve kayıtlarda kaynak bağları.
- Belirteç izinleri ve grupları taşır (K7); servis `require(izin)` ile karar verir.
- Ajan kullanıcı adına çalışırken kullanıcının belirteci (izinler, gruplar) iletilir; YT3'te harness bilgi ve araç
  erişiminde bunu kaynak bağlarıyla uygular. Arka plan işinde kimlik iş kaydındaki görev sahibi; izinleri her koşuda
  Keycloak'tan (realm yönetim istemcisiyle) güncel okunur.
- API anahtarı yolunda F2 değişiklik yapmaz; YT4 anahtar kapsamını ekler.

## 9. Riskler

- **Keycloak kesintisi (§10.4, TL 2026-11-19):** izinler 5 dk'da bir Keycloak'tan tazelendiğinden Keycloak'a
  ulaşılamazsa portal ekranları durur. Telafi: `identity_outage_grace_s` (varsayılan 900 sn, 0–3600) boyunca son bilinen
  izinler geçerli; bedeli, kesinti sırasında geri alınan yetkinin en çok bu kadar geç düşmesi. Bitmiş Keycloak oturumu
  ek süre almaz; sohbet (kurum belirteci) Keycloak'sız basılamadığından kesintide yine durur.

- **Kurum bulma (§10, YT1.d):** `/auth/login?email=` girişsiz; kayıtlı adres kurumun realm'ine yönlenir, yani bir adresin
  müşteri hesabı olup olmadığını ve hangi kuruma ait olduğunu sızdırır. Telafi: IP başına hız sınırı. Kabul edilen risk
  (TL: "e-posta ile bul"); tek tip yanıt kurum seçimini bozar.

- ~~Kurum realm'inde standart belirteç değişiminin izinleri ve grupları hedef kitleli belirtece taşıması ölçülmeli.~~
  **Ölçüldü (2026-11-19, `t-yt-deneme`):** değişim, hedef kitle kullanıcının belirtecinde yoksa reddedilir
  ("Requested audience not available") → `hisar-portal`'a `hisar-internal` hedef kitle eşleyicisi. Değişen belirteçte
  `resource_access` boşalır (Keycloak rolleri hedef kitlenin rolleriyle sınırlar) → izinler ayrı `permissions` talebinde
  (istemci rolü eşleyicisi); gruplar, `tenant_id`, `azp` = `hisar-portal`, 5 dk ömür kalır. Yenileme belirteci her
  kullanımda yenisiyle döner.
- Kurum başına realm: giriş akışı değişir (kurum bulma), N realm'e şablon uygulama (`kc-sync-realms`), realm sayısı
  yüzleri aşarsa Keycloak kümesi parçalanır (YT §7).
- Yenileme belirtecini saklamak yeni bir sır sınıfı: Redis'te transit'le şifreli, oturumla aynı ömür; Keycloak'ta
  oturum kapatma ve iptal akışı test edilir.
- Ağ ayrımı (P1) bütün servislerin bağlantılarını değiştirir; bir eksik ağ servisi açılışta düşürür (test ve
  yerelde tam kurulumla yakalanır).

## 10. Teslim denetimi düzeltmeleri (2026-11-19; TL: "açık kalan konuları ele onları da düzelt")

Denetim (f2b0328e..0ae42e83, UYGUN DEĞİL) bulguları ve seçilen yol:

1. **portal-job anahtarı belirteçsiz kimlik taşıyordu.** Kullanıcısız portal işinin kanıtı iş kaydıdır (K3) ve portalın
   bastığı anahtarda durur; bu tek sunucuda kapatılamaz (ayrı imzalayıcı F3). Daraltma: agent-service `portal-job`
   anahtarını yalnızca değerlendirme kanalında (`hisar_channel=eval`; yazma kuru) kabul eder; toplu ses anahtarı iç
   servislere hiç gitmez (LiteLLM). Yönetici iddiası korunur (gruba kısıtlı asistanın değerlendirmesi bozulmasın; portal
   yetkiyi kuyruğa almadan denetler) — kalan risk (okumalar) §6'da açık.
2. **§6 sınır cümlesi yanlıştı.** portal-api'nin `portal-client` imzası her kurum realm'inde `hisar-realm-admin`
   (manage-users) olarak da geçer: ele geçen portal-api her kurumda kullanıcı açıp rol atayabilir (yönetim düzlemi). Doğru
   metin §6 ve ADR-092'ye; kurum başına anahtar portal-api tüm kurumları yönettiği için güvence katmaz (kasa politikası
   yine hepsine izin verir), daraltma F3 / F4 (ayrı yönetim servisi).
3. **Değişim fiilen dar kapsam üretmiyordu.** Hedef kitle eşleyicisiyle portalın erişim belirteci doğrulayıcıdan aynen
   geçiyor. Yol: değişim kaldırılır, kurum belirteci yenilemeyle alınan erişim belirtecidir (tek Keycloak çağrısı);
   `standard.token.exchange.enabled` kapatılır. K1 bu yönde güncellenir; `purpose` talebi uygulanmaz (plandan çıkar).
4. **Oturumdaki izinler 24 saat donuktu.** Portal her istekte izin kararını oturumdan verir; oturum izinleri en geç
   5 dakikada bir yenileme belirteciyle Keycloak'tan tazelenir (aynı çağrı kurum belirtecini de önbelleğe koyar);
   Keycloak oturumu bittiyse 401. K7'deki 5 dk sözü portal için de geçerli olur.

Küçükler: sandbox iş belirteci kararı (kullanıcı trafiği dahil, agent-service de imzalar) K3 / §6 / ADR-092'ye;
sandbox'ta servis belirteci ile iş belirtecinin imzalayanı eşleşmeli; `tenant_of` kancası bağlanmadığı için kaldırılır
(kurum = anahtarın takımı denetimi yerinde); `/auth/login?email=` kurum bulma riski §9'a; eski giriş yolları ANAYASA
§15.29'a kaldırma koşuluyla; temizlik: kullanılmayan `org_token_dependency`, realm ayrıştırma tek yerde, `background`
bayrağı yerine `job_key`, LoginService tür dallanması, adsız sabit, ses yenilemesi `expires_in` döner, voice-agent testi
iç alana dokunmaz.
