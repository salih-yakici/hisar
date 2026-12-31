# 18 — Hesaplar ve parolalar

Bu doküman Hisar'daki **bütün kimlikleri** tek yerde toplar: kim, nerede oluşur, parolası nerede durur,
kaybolunca ne yapılır. Bölüm 1–6 **yerel ortamı**, bölüm 7 **üretimi** (kasa, ilk kurulum, dönüşüm takvimi,
ayrılış, felaket) anlatır.

Burada hiçbir gerçek değer yoktur; yalnızca değişken adları ve komutlar. Gerçek değerler `infra/.env`
dosyasındadır ve o dosya **asla commit edilmez**.

---

## 1. Üç tür kimlik

| Tür | Örnek | Parola / sır nerede | Kim bilir |
|---|---|---|---|
| **İnsan hesabı** | kurum sahibi, üye, operatör | Keycloak (yalnızca özeti; geri okunamaz) | yalnızca kişinin kendisi |
| **Sistem kullanıcısı** | `hisar_app` (Postgres), `portal` (Redis), `ingest` (nesne deposu) | `infra/.env` | servis konteyneri |
| **Anahtar / jeton** | LiteLLM `sk-…` anahtarları, Keycloak istemci sırları, `RAG_TOKEN_PORTAL` | `infra/.env` ya da LiteLLM veritabanı | servis veya müşterinin uygulaması |

İlke: **insan parolası hiçbir zaman bizde düz metin durmaz** (Keycloak saklar, ADR-013). Sistem sırları ise
tek dosyada (`infra/.env`) durur; her servise yalnızca kendi değişkenleri verilir (docs/08 › Sırlar — servis başına).

---

## 2. Tek kaynak: `infra/.env`

### Nasıl oluşur

```bash
cd infra && make init
```

`make init` → `infra/env_secrets.py init`:

1. `.env.example` → `.env` kopyalanır.
2. Her `degistir` yer tutucusu 64 karakterlik rastgele değerle doldurulur (önekler korunur: `sk-`, `pk-lf-`, `sk-lf-`).
3. Bağlantı dizelerindeki (`DATABASE_URL`, `REDIS_URL` …) parola, ilgili parola değişkeninden yerleştirilir.
4. Dosya izni `600` (yalnızca sahibi okur).

**Dikkat:** `.env` zaten varsa `make init` ona dokunmaz — yeniden üretmez, eksik değişken eklemez. Yeni bir servis sırrı `.env.example`'a eklendiğinde `make check-env` eksik anahtarı bildirir; `make env-sync` yalnızca eksik sırları rastgele değerle ekler (var olanlara dokunmaz, değer basmaz; M2).
`cp .env.example .env` ile elle kopyalamayın: yer tutucular kalır ve `make up` durur.

### Her açılışta denetim

`make up`, `up-mon`, `up-obs` önce `make check-env-core` (kasa kimliği dosyaları hariç), `up-app*` ve `up-all` önce
`make check-env` (tamamı) çalıştırır: `degistir` kalmışsa durur, izni 600'e çeker. `HISAR_ENV`
`local`/`test` değilse üretim kurallarını da denetler (HTTPS, güvenli çerez, yedek parolası, SMTP TLS … ADR-035).

### Bir değeri görmek

```bash
cd infra
grep -E '^(KC_BOOTSTRAP_ADMIN_USERNAME|KC_BOOTSTRAP_ADMIN_PASSWORD|LANGFUSE_ADMIN_EMAIL|LANGFUSE_ADMIN_PASSWORD|GRAFANA_ADMIN_PASSWORD)=' .env
```

Değeri sohbet, bilet ya da log'a yapıştırmayın.

### Uygulama servisleri sırlarını kasadan okur (SG F1, ADR-091)

`.env` üretim ve üçüncü taraf bileşenler (Postgres, Redis, Keycloak, LiteLLM, nesne deposu …) için **tohum** olarak
kalır. Uygulama servisleri (portal-api, ops-api, agent-service, runs-worker, rag-service, ingest-worker, webhook-worker,
api-bridge, voice-service, voice-worker, voice-agent, watermark) sırlarını artık compose'dan değil kasadan alır: her
servis yalnızca kendi `hisar/<servis>` sırrını, kendi AppRole kimliğiyle (`infra/secrets/approle/<servis>.json`, dizin
700) okur. voice-agent ve watermark kasaya kendileri gitmez (DZ3 C8): kimlik `secrets-voice-agent` /
`secrets-watermark` yan konteynerinde, sırlar bellekteki (tmpfs) birimde dosya, servis `<ALAN>_FILE`'ı açılışta okur
(docs/08 › Kasa okuyucu yan konteyner). Hangi servisin hangi alanı aldığı `infra/openbao/services.toml` › `env`
şablonlarında.

**Kasa asıl kaynak (TL 2026-11-17).** İki tür değer var:
- **Uygulamanın kendi sırları** (iç belirteçler `RAG_TOKEN_*`, `GUARD_TOKEN_*`, `LITELLM_ADMIN_TOKEN_*`, `API_BRIDGE_TOKEN_PORTAL`, `API_BRIDGE_SECRET`,
  pazaryeri mühür anahtarı, sistem indeksleme anahtarı): **yalnızca kasada** (`hisar/shared`), `.env`'de yok. `make bao-import`
  eksik olanı bir kez üretir, var olanı **asla** yeniden üretmez. Bilinçli değişim: `make secret-rotate name=<AD>`
  → `make up-app`. İç servis belirteçlerinde (`*_TOKEN_*`) döndürme kesintisizdir (SG F2 P2): eski değer
  `<AD>_PREVIOUS` olarak kalır, çağrılan servis ikisini de kabul eder; servisler yenisiyle açılınca
  `make secret-retire name=<AD>` → `make up-app` eskisini geçersiz kılar. Pazaryeri ve indeksleme anahtarını kendi komutları yazar (`make marketplace-keys`,
  `make ingest-key`; değer ekrana basılmaz).
- **Üçüncü taraf bileşenlerin değerleri** (Postgres, Redis, Keycloak, LiteLLM, nesne deposu, SMTP; kasa dışı
  tüketicisi olan sandbox belirteçleri; filigran ve voice-agent belirteçlerinin kaynağı — servislere kasadan gider,
  DZ3 C8): `.env`'de (F3'e kadar). Değişince `make bao-import` → ilgili servisler yeniden başlatılır.

Yazma kök belirteci gerektirmez: `infra/secrets/openbao-local.json`'daki **sır yazıcı** kimliği (`secrets-writer`;
servis sırlarını yazar ama okuyamaz, yalnızca `hisar/shared`'i okur; yalnızca kapsayıcının içinden) kullanılır.
Geçişte `make bao-env-prune` uygulama sırlarını `.env`'den siler (önce kasada olduklarını doğrular).

**Şifreleme anahtarları kasadan çıkmaz** (SG F1.7, transit `api-secrets`, `runs-key`, `voice-batch`, `call-keys`,
`webhook`). Eski SecretBox anahtarları `API_SECRETS_KEY` / `RUNS_KEY_SECRET` / `VOICE_BATCH_KEY_SECRET` artık kasaya
yazılmaz (2026-11-20): yalnızca **kasasız** kurulumda (CI, kasası kurulmamış yerel yığın; `.env`) okunur. Özellikler
değere değil şifreleme hizmetine bakar: kasa varsa açık, kasa da değer de yoksa kapalı. `hisar/shared`'de duran eski
değerler zararsızdır (servis sırlarına artık yazılmaz); `make bao-env-prune` `.env`'deki kopyaları siler.

**Canlı testlerin kimliği (`live-tests`, yalnızca yerel).** `make bao-bootstrap` yalnızca `.env`'de açıkça
`HISAR_ENV=local` ise kurar (sunucuda kurulmaz; varsa silinmez). Tek yetkisi portal-api'nin veritabanı
kullanıcısının güncel parolasını okumak (`database/static-creds/portal-api`; RLS'e tabi, süper kullanıcı değil) ve
kendi belirtecini iptal etmek; belirteç en çok 1 saat, `127.0.0.1`'e bağlı (yalnızca kapsayıcının içinden), denetim kaydında `live-tests`
rolüyle görünür. `make test-live` bu kimlikle parolayı okur, testleri `DATABASE_URL` ortamıyla çalıştırır (değer
basılmaz) ve bitince belirteci iptal eder. Kimlik `infra/secrets/openbao-local.json`'da.

İç servis belirteçleri **çağıran-çağrılan çifti başına** (SG F1.4): `RAG_TOKEN_PORTAL` / `_AGENT` / `_RUNS`,
`SANDBOX_TOKEN_AGENT` / `_RUNS`, `WATERMARK_TOKEN_PORTAL` / `_VOICE`, `API_BRIDGE_TOKEN_PORTAL`, `GUARD_TOKEN_PORTAL` /
`_OPS` / `_AGENT` / `_RUNS`, `DOCGEN_TOKEN_PORTAL` / `_AGENT` / `_RUNS`, `LITELLM_ADMIN_TOKEN_PORTAL` / `_GUARD`. Çağıranın ayar
alanı aynı adla kalır (`RAG_SERVICE_TOKEN` …), değeri kasada çiftin sırrıdır; çağrılan hepsini ayrı tutar ve
kimin çağırdığını bilir. Bir belirteç sızarsa yalnızca o çift döndürülür.
Kasadaki değeri görmek: `make bao-root` sonrası `docker compose exec -e BAO_TOKEN openbao bao kv get -mount=hisar <servis>`
(kök belirteci değişkende; iş bitince `make bao-root-revoke`). sandbox-service (k3s) henüz Kubernetes Secret'ından
okur (SG-F1 §5).

Uygulama servisleri veritabanına kendi kalıcı kullanıcılarıyla bağlanır (`hisar_svc_<servis>`; SR, docs/08 ›
Veritabanı kullanıcıları): kasadaki `DATABASE_URL`'de kullanıcı yoktur, `DATABASE_ROLE` kasanın sabit rolünü söyler;
parolayı kasa `db_rotation_period`'da bir döndürür (24 sa), kimse bilmez. **`hisar_app` giriş yapmaz**
(NOLOGIN, parolasız): yalnızca uygulamanın yetki şablonu (göçler ona verir, modül rolleri ondan kopyalar).
Operatör komutları (`make tenant-*`, `limits*`, `mcp-*`, `ingest-key`, `package-publish`, `assistant-export` …)
ops-api kapsayıcısında çalışır; denetim kaydına makinedeki kullanıcı yazılır. Biçim tek:
`operator:<kullanıcı>@<makine>` (`apps/ops_api/cli.py operator_identity`; `make` `HISAR_OPERATOR`'ı ops-api ayarına
verir, yoksa kapsayıcının kullanıcısı ve makine adı). DZ4 adım 6'dan önce `limits-set` / `limits-reset` `make`
dışında yalnızca kullanıcı adını yazıyordu; eski `audit_log` satırları geçmiş kayıt olarak yeniden yazılmaz. `hisar_vault`'un parolası `.env`'de
**yoktur**: kasa kurar ve döndürür.

---

## 3. İnsan hesapları — yerel akış

### Özet

| Hesap | Nerede | Nasıl oluşur | Parola kuralı | Unutulursa |
|---|---|---|---|---|
| Keycloak yöneticisi | Keycloak `master` realm'i | ilk açılışta `.env` `KC_BOOTSTRAP_ADMIN_*` | — | `.env`'den okunur |
| Operatör | Keycloak `hisar-ops` realm'i | `make kc-operator email=…` | 14+ karakter, TOTP zorunlu | yönetim ekranından geçici parola (aşağıda) |
| Kurum sahibi | Keycloak `hisar` realm'i | portalda kayıt + operatör onayı | 12+ karakter, yaygın parola kara listesi | giriş ekranında "parolamı unuttum" |
| Davet edilen yönetici / üye | `hisar` realm'i | portalda davet → e-posta | aynı | aynı |
| SSO kullanıcısı (ADR-034) | kurumun kendi IdP'si | ilk girişte otomatik, rolü `member` | kurumun kuralı | kurumun IdP'sinde |
| Langfuse yöneticisi | Langfuse | ilk açılışta `.env` `LANGFUSE_ADMIN_*` | — | `.env`'den okunur |
| Grafana yöneticisi | Grafana | `.env` `GRAFANA_ADMIN_PASSWORD` | — | yalnızca acil durum; normal giriş operatör hesabıyla |

> "İlk açılışta" yazanlar (Keycloak, Langfuse yöneticisi) yalnızca ilk kurulumda `.env`'den okunur. Sonradan
> arayüzden değiştirilirse `.env`'deki değer artık geçmez; `.env`'i de güncelleyin.

### Adres listesi (yerel)

| Ekran | Adres | Giriş |
|---|---|---|
| Portal | http://portal.localhost:8088 | kurum kullanıcısı |
| Operatör konsolu | http://ops.localhost:8088/ops | operatör (parola + TOTP) |
| Keycloak yönetimi | http://localhost:8180/admin | Keycloak yöneticisi |
| Grafana | http://localhost:3001 | operatör (Keycloak ile) |
| Langfuse | http://localhost:3000 | Langfuse yöneticisi |
| Mailpit (sahte e-posta) | http://localhost:8025 | yok — doğrulama ve davet e-postaları buraya düşer |

### Operatör hesabı açma

```bash
cd infra && make kc-operator email=ad.soyad@firma.com
```

1. Geçici parola **bir kez** ekrana basılır.
2. Operatör konsoluna girer; yeni parola (14+) ister, ardından doğrulayıcı uygulamayla TOTP kurdurur.
3. Aynı hesap Grafana'yı da açar (`platform-operator` rolü).

Komut var olan hesapta parolayı sıfırlamaz ("operatör zaten var" der).

**Katalog editörü (SK):** `make kc-operator email=… rol=catalog-editor` — aynı giriş (parola + TOTP), konsolda
yalnızca Şablonlar; kurum, kısıt, fiyat ve Grafana yok. Var olan hesaba rol ekler; rol değişikliği sonraki girişte
geçerli.

### Yerel test operatörü (yalnızca yerel; ANAYASA §13 › Ekran)

Operatör konsolu gibi erişimi yalnızca TL'de olan bir hesabın arkasındaki ekranlar, tarayıcı doğrulaması için yerel
yığında açılan bir test operatörüyle görülür:
- Hesap yalnızca `HISAR_ENV=local` olan ve Keycloak yönetim adresi `localhost` / `127.0.0.1` olan yığında açılır. İki
  koşuldan biri sağlanmazsa komut reddeder. Sunucuda test operatörü yoktur.
- Parola ve TOTP tohumu yerelde üretilir ve `infra/.env`'e yazılır (taranmaz, yazdırılmaz). TOTP kodu yerel araçla
  üretilir; hesap Keycloak'un kendi içe aktarmasıyla `otp` kimlik bilgisiyle kurulur.

```bash
cd infra && make kc-operator-test        # hesap: operator-test@hisar.local (platform-operator); her koşu yeniden üretir
python3 totp_code.py copy password       # parola panoya (pbcopy)
python3 totp_code.py copy code           # o anki 6 haneli kod panoya; ekranda yalnızca kalan saniye
```

1. Komut Keycloak konteynerinin kendi ortamına bakar: `HISAR_ENV` ve `KC_HOSTNAME`'in ana makinesi. Koşul
   sağlanmazsa `RET` yazar, çıkış 3; ne Keycloak'a ne `.env`'e dokunur.
2. Parola ve 20 karakterlik tohum yerelde üretilir. Hesap `POST /admin/realms/hisar-ops/partialImport` ile kalıcı
   parola ve `otp` kimlik bilgisiyle kurulur (`ifResourceExists: OVERWRITE`: var olan test hesabının yerine; gerekli
   eylem yok, CONFIGURE_TOTP ekranı açılmaz). Yönetici kimliği konteynerin ortamında kalır, makinede okunmaz.
   İçe aktarma gövdesi kcadm'ye stdin'den verilir (`-f -`); konteynerde dosyaya yazılmaz.
3. İçe aktarma başarılıysa `infra/.env`'e `KC_OPERATOR_TEST_PASSWORD` ve `KC_OPERATOR_TEST_TOTP_SECRET` yazılır
   (izin 600). Değerler ekrana basılmaz; `env_secrets.py value` ikisini de reddeder. Yazım atomiktir (aynı dizinde
   geçici dosya + `os.replace`): `.env`'in izni 600'e çekilir; `.env` sembolik bağlantıysa bağlantının yerine düz dosya
   yazılır.
4. Girişte kullanıcı adı yazılır, parola ve kod panodan yapıştırılır. Kod 30 sn geçerlidir; kalan süre azsa
   yeniden kopyala. Pano aracı yoksa komut değer basmadan durur. İş bitince panoyu boşalt (`printf '' | pbcopy`).
   **Pano uyarısı:** pano geçmişi tutan uygulamalar (Raycast, Alfred, Maccy vb.) kopyalanan parolayı saklar; bu
   uygulamalarda pano geçmişini kapat ya da hariç tut. macOS Universal Clipboard (Handoff) panoyu aynı Apple
   hesabındaki diğer cihazlara taşır; kopyalamadan önce Handoff'u kapat. Hesap yalnızca 127.0.0.1 bağında kullanılır.
5. Hesabı kaldırmak: Keycloak yönetiminde (`hisar-ops` › Users) silinir; `.env`'deki iki satır elle silinir.


### Kurum (müşteri) açma

1. Portalda **Kayıt ol** → Keycloak kayıt formu (e-posta = kullanıcı adı).
2. Doğrulama e-postası Mailpit'e düşer → bağlantıya tıklanır.
3. Portal kurum bilgilerini ister → başvuru `pending_approval` olur.
4. Operatör onaylar: konsolda **Başvurular** ya da
   ```bash
   cd infra && make tenant-approve s=<kurum-kisa-adi>
   ```
   Onay; kurumun Keycloak realm'ini (`t-<kısa ad>`) ve sahip hesabını, LiteLLM takımını kurar; sahibine parola
   belirleme ve onay e-postası gider.
5. Kurum sahibi (`owner`) portala girer; **Kullanıcılar** ekranından yönetici / üye davet eder.

### Davet

Davet edilen kişiye Keycloak e-postası gider (Mailpit). Kişi bağlantıyla e-postasını doğrular ve **kendi
parolasını kendisi koyar**; kimse onun parolasını görmez.

### Kurum içinde yetki: rol, grup, kaynak kademesi (YT2–YT3, ADR-092)

Rol, grup ve üyelik kurumun Keycloak realm'inde; uygulamada `users.role` / `users.permissions` / `users.groups`
izdüşüm. Ayrıntı ANAYASA §7.18, uçlar docs/03.

- **Modül izni** (`*.manage`, `*.delete`, `content.view_all` …): rolle gelir, kurumun **bütün** kaynaklarını kapsar.
- **Erişim geçmişi** (EG, TL 2026-11-22): verilen / alınan yetkilerin izi merkezi denetim kaydında (`audit_log`).
  "Kim ne yaptı" olaylarına (`role.granted`, `group.member_added` …) ek olarak kişinin etkin izin / grup farkı
  `user.access_changed`: rol / grup işlemleri, davet, kişi güncelleme, giriş (SSO eşleyicisi ve Keycloak konsolundaki
  elle değişiklik ilk girişte yakalanır) ve `kc-sync-realms` eşitlemesi. Okuma Ayarlar › Erişim geçmişi ve kişinin
  Geçmiş sekmesi (`GET /settings/access-history`). Saklama süresi ve kurcalanma kanıtı ayrı karar.
- **Hazır roller** (RS, TL 2026-11-21): her kurumda bir kez açılan yedi kurum rolü (`rol:k-<anahtar>`) — asistan
  tasarımcısı, ses editörü, bilgi tabanı yöneticisi, entegrasyon yöneticisi, kalite sorumlusu, görev operatörü,
  denetçi (salt okunur). Tanım `modules/platform/domain/default_roles.py`; silme, sahiplik ve `view_all` yok, sohbet
  hepsinde. Kurum onayında açılır; var olan kurumlarda bir kez `make kc-sync-realms`. Realm'e `hisar.default_roles`
  işareti yazılır: kurum rolü değiştirir ya da siler, eşitleme geri getirmez / ezmez; aynı adlı kurum rolüne
  dokunulmaz. Yeni izin hazır role kendiliğinden eklenmez. Kurumun rol (`tenant_roles_max`) ve rol başına izin
  (`role_permissions_max`) sınırlarına sığmayan açılmaz, eşitleme raporunda ve denetim kaydında görünür; bir daha
  denenmez. Denetçinin izinleri açık liste: yeni `.view` izni ona kendiliğinden girmez.
- **Kaynak kademesi** (YT3): asistan ve koleksiyonda gruba verilir, kapsayan sırayla **kullanır < görür < düzenler <
  siler**. Kullanır ürünü kullanır (vitrin; tanımı görmez), görür tanımı / dokümanları salt okunur görür, düzenler
  taslak, yayın, arşiv, yükleme, Silinenler'e taşıma yapar, siler arşivdekini kalıcı siler. Kurulu ajan, bağlantı ve
  seste yalnızca kullanır. Kullanır listesi boşsa kurumdaki herkes. Kural tek yerde: `hisar_core/resource_access.py`.
- **Kaynak bağı genişletir, eksiltmez:** kişinin kademesi modül izninin karşılığı ile grup kademesinin büyüğüdür.
  Oluşturma ve erişimi (grupları) değiştirme yalnızca modül izniyle; kaynak kademesiyle kimse kendini ya da başkasını
  genişletemez (YT2 K4'ün kaynak karşılığı).
- **Grup ağacı:** grup Keycloak alt grubudur; adı baştaki `/` olmadan tam yol (`departman/finans/muhasebe`), belirteçte
  `full.path=true`. Kişinin etkin grupları üst yollarıyla açılır (giriş, oturum, harness anahtarı, gömme, görev
  sahibi): üst gruba verilen rol ve kademe alt gruba iner. Yeniden adlandırma / taşıma yok; derinlik
  `group_depth_max`.
- **Tek erişim kuralı:** bir kaynağın kullanır listesi yalnızca silinecek grubun (ve alt gruplarının) yollarından
  oluşuyorsa grup silinmez, `force` ile de (`group_sole_access`): liste boşalınca kaynak herkese açılırdı. Önce kaynağın erişimi değiştirilir.
- **Kalıcı silme izni:** `studio.assistants.delete` ve `knowledge.collections.delete` (YT3; sahip varsayılanı) ya da
  siler kademesi. Silme izni tek başına düzenleme vermez: bütün kaynakları görür (arşivdekiler dahil) ve arşivdekini
  kalıcı siler (karar 10, TL 2026-11-21). Kademeyle silme kurumda dört göz açıksa onaya düşer (`resource_delete`).
- **SSO öznitelikten grup:** grubun SSO kuralı Keycloak'ın gelişmiş grup eşleyicisidir (OIDC / SAML; kural başına bir
  eşleyici, kuralın koşulları VE, kurallar VEYA, `*` joker). FORCE eşitleme: kişi sonraki SSO girişinde uymadığı
  gruptan çıkar. Kendi kural motorumuz yok.

### Parola kaybı

- **Kurum kullanıcısı:** giriş ekranında "Parolamı unuttum" → e-posta (Mailpit).
- **Operatör:** kendi kendine sıfırlama kapalı (güvenlik). Keycloak yönetiminden geçici parola verilir:
  ```bash
  cd infra && set -a && . ./.env && set +a && P=$(openssl rand -base64 18) && echo "geçici parola: $P"
  docker compose exec -T keycloak bash -c 'K=/opt/keycloak/bin/kcadm.sh; C="--config /tmp/kcadm.config"; $K config credentials $C --server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null && $K set-password $C -r hisar-ops --username "$1" --new-password "$2" --temporary && echo tamam' _ ad.soyad@firma.com "$P"
  ```
  Doğrulayıcı (telefon) da kaybolduysa: Keycloak yönetimi › `hisar-ops` › Users › kişi › Credentials › OTP
  satırını sil → sonraki girişte yeniden kurulur.
- **Keycloak / Langfuse / Grafana yöneticisi:** `.env`'den okunur (bölüm 2).

---

## 4. Sistem kullanıcıları

Bunlarla insan giriş yapmaz; servisler bağlanır. Parolaların hepsi `make init` ile üretilir ve `.env`'dedir.

### Postgres

| Rol | Parola değişkeni | Kim kullanır | Ne yapabilir |
|---|---|---|---|
| `hisar` | `POSTGRES_PASSWORD` | yalnızca kurulum, yedek, bakım | süper kullanıcı; hiçbir servis bununla bağlanmaz |
| `hisar_owner` | `HISAR_OWNER_PASSWORD` | `make migrate` | tablo sahibi; şema değiştirir |
| `hisar_app` | `HISAR_APP_PASSWORD` | portal-api, ops-api, agent-service, rag-service, ingest-worker | veri okur/yazar; **RLS'e tabidir** (ADR-010). `model_prices`'ı yalnızca okur (uzlaştırıcı, H18) |
| `hisar_ops` | `HISAR_OPS_PASSWORD` | ops-api, operatör komutları | yalnızca kurum dizini ve içeriksiz sayılar |
| `hisar_ro` | `HISAR_RO_PASSWORD` | yalnızca kişisel hata ayıklama | salt okuma: kurum ayarları, sayılar, bağlar. Sohbet, doküman metni, asistan tanımı ve değerlendirme içeriği kapalı; yeni tablo kapalı doğar (göç 0136). Hâlâ açık olan kişisel veri, şifreli bağlantı sırrı ve bazı kurum metinleri: ör. kullanıcı e-postası, dosya adı, denetim ayrıntısı (tam liste: `backend/tests/db/test_ro_grants.py`) |
| `hisar_monitor` | `MONITOR_DB_PASSWORD` | postgres-exporter | yalnızca ölçüm |
| `kc_user` | `KC_DB_PASSWORD` | Keycloak | yalnızca `keycloak` veritabanı |
| `litellm_user` | `LITELLM_DB_PASSWORD` | LiteLLM | yalnızca `litellm` veritabanı |
| `langfuse_user` | `LANGFUSE_DB_PASSWORD` | Langfuse | yalnızca `langfuse` veritabanı |

### Redis

| Kullanıcı | Parola değişkeni | Kim | Erişim |
|---|---|---|---|
| `portal` | `REDIS_PORTAL_PASSWORD` | portal-api | oturum, giriş, hız sınırı, kuyruk anahtarları |
| `agent` | `REDIS_AGENT_PASSWORD` | agent-service, runs-worker | yalnızca eşzamanlılık kapısı (`gate:*`, ADR-048) |
| `rag` | `REDIS_RAG_PASSWORD` | rag-service | yalnızca genel RAG API'sinin hız sayacı (`rag:rl:*`; INCR/EXPIRE, M2) |
| `voiceagent` | `REDIS_VOICE_AGENT_PASSWORD` | voice-agent | yalnızca görüşme bileti (`vt:*`, GETDEL) ve eşzamanlı görüşme sayacı (`vc:*`) |
| `guard` | `REDIS_GUARD_PASSWORD` | guard-service | yalnızca `guard:*` (akış durumu: yargılanmış önek uzunluğu ve özeti, metin yok; sayılmış bulgu kümesi `SADD`; yargıç anahtarı önbelleği, şifreli; KS) |
| `ops` | `REDIS_OPS_PASSWORD` | ops-api | yalnızca `ops:*` |
| `monitor` | `REDIS_MONITOR_PASSWORD` | redis-exporter | yalnızca bilgi okuma |
| `admin` | `REDIS_ADMIN_PASSWORD` | yalnızca bakım (insan) | hepsi |
| `health` | parolasız | sağlık kontrolü | yalnızca `PING` |
| `default` | — | — | kapalı |

Langfuse'un ayrı Redis'i: `LANGFUSE_REDIS_PASSWORD`.

### Nesne deposu (RustFS, ADR-028)

| Kullanıcı | Sır değişkeni | Kim | Erişim |
|---|---|---|---|
| root (`OBJECTSTORE_ROOT_USER`) | `OBJECTSTORE_ROOT_PASSWORD` | kurulum (`objectstore-init`), yedek | hepsi |
| `portal-docs` | `OBJECTSTORE_PORTAL_DOCS_SECRET` | portal-api | `documents` kovasına yükle / sil |
| `ingest` | `OBJECTSTORE_INGEST_SECRET` | ingest-worker | `documents` kovasından oku / sil |
| `langfuse` | `LANGFUSE_S3_SECRET_KEY` | Langfuse | yalnızca `langfuse` kovası |
| `portal-files` | `OBJECTSTORE_PORTAL_FILES_SECRET` | portal-api | `sandbox/attachments/*` yaz / sil (ham ek), `sandbox/generated/*` oku (indirme), `sandbox/workspaces/*` yalnızca sil (sohbet silinince dosyaları; CAK) — ADR-042 |
| `rag-docs` | `OBJECTSTORE_RAG_DOCS_SECRET` | rag-service | `documents` kovasına yaz / sil, okuma yok (portal-docs ile aynı politika; genel RAG API'si, M2) |
| `agent-files` | `OBJECTSTORE_AGENT_FILES_SECRET` | agent-service | `sandbox/attachments/*` oku, `sandbox/generated/*` yaz ve oku, `sandbox/workspaces/*` yaz ve oku (sohbet dosyaları; silme ve listeleme yok; CAK) — ADR-042 |
| `ingest` (ek politika) | — | ingest-worker | `sandbox` kovasında listele / sil (süpürücü) |
| `docgen` | `OBJECTSTORE_DOCGEN_SECRET` (kasada `DOCGEN_STORE_SECRET`) | docgen-service | yalnızca `docgen` kovasının `docgen/` önekine yaz / oku / sil, listeleme yok (SM, ADR-108); portal-api'de docgen kullanıcısı yok |
| `portal-images` | `OBJECTSTORE_PORTAL_IMAGES_SECRET` (kasada `IMAGES_STORE_SECRET`) | portal-api | `conversations/images/*` yaz / sil, yalnızca `images/` önekinde listele, okuma yok (sohbet resmi; GR, K8) |
| `agent-images` | `OBJECTSTORE_AGENT_IMAGES_SECRET` (kasada `IMAGES_STORE_SECRET`) | agent-service, runs-worker | `conversations/images/*` yalnızca oku (GR, K8) |
| `ingest` (ek politika) | — | ingest-worker | `conversations` kovasında listele / sil (resim süpürücüsü; GR) |

(H15'te değişken adları `MINIO_*` → `OBJECTSTORE_*`, doküman kovası adı `DOCUMENTS_BUCKET` oldu.)

### Keycloak istemcileri (servislerin Keycloak'a kendini tanıtması)

| İstemci | Realm | Sır değişkeni | Kim | Ne için |
|---|---|---|---|---|
| `hisar-portal` | hisar | `KC_PORTAL_CLIENT_SECRET` | portal-api | kullanıcı girişi |
| `hisar-realm-admin` | her kurum realm'i (`t-<kısa ad>`) | yok — kasada imzalı JWT (`portal-client` anahtarı) | portal-api | davet, sistem rolü, çıkarma (YT1); kurum rolü, grup, üyelik, gruba rol, SSO grup eşlemesi (YT2); alt grup, SSO öznitelik kuralı (YT3). Yalnızca o realm; `realm-management` rolleri `manage-users`, `view-users`, `query-users`, `query-groups`, `view-clients`, `manage-clients`, `manage-identity-providers` (`ADMIN_CLIENT_ROLES`, `kc-sync-realms` ekler; `realm-admin` yok); varsayılan kapsamı `kc-admin-api` (Keycloak 26.8 yönetim API'si ister, `kc-sync-realms` atar). Sağlayıcının kendisini operatör onayıyla ops-api (`hisar-provisioner`) kurar; portal yalnızca grup eşleyicisine yazar |
| ~~`hisar-admin`~~ | hisar | ~~`KC_ADMIN_CLIENT_SECRET`~~ | **kaldırıldı** (2026-11-20) | eski organizasyon yolu ve realm taşıması içindi. İstemci realm dosyasından ve Keycloak'tan, sır kasa yapılandırmasından (`services.toml`) ve `.env.example`'dan kalktı; `make bao-env-prune` `.env`'deki kopyayı siler |
| `hisar-ops-console` | hisar-ops | `KC_OPS_CLIENT_SECRET` | ops-api | operatör girişi |
| `hisar-grafana` | hisar-ops | `KC_GRAFANA_CLIENT_SECRET` | Grafana | operatör girişi |

### LiteLLM anahtarları

| Anahtar | Nerede | Kim | Not |
|---|---|---|---|
| Ana anahtar `LITELLM_MASTER_KEY` | `.env` (LiteLLM) → kasa | yalnızca litellm-admin (portalın yönetim geçidi), ops-api ve operatör komutları; portal-api'de YOK (SG F1.8) | her şeyi yapar; agent/rag/ingest servislerinde **yok** (test denetler) |
| Kurum takımı | LiteLLM DB | — | kurum başına bütçe, kota; askıya almada bütün anahtarlar kapanır |
| Müşteri API anahtarı (`sk-…`) | LiteLLM DB | müşterinin uygulaması | portalda **bir kez** gösterilir; yeni anahtar 256 bit (`sk-` + 43 karakter, `LENGTH_OF_LITELLM_GENERATED_KEY=32`, AKS), eski 25 karakterlik anahtarlar geçerli |
| Sohbet / gömülü pencere anahtarları | LiteLLM DB | portal | kısa ömürlü, otomatik |
| Sistem indeksleme anahtarı `SYSTEM_INGEST_KEY` | `.env` | ingest-worker, rag-service | yalnızca gömme modeli; `make ingest-key` bir kez basar, `.env`'e yazılır |

agent-service kendi anahtarını kullanmaz; müşterinin anahtarını aşağıya geçirir (ADR-009).

### Diğer

| Sır | Kim | Not |
|---|---|---|
| `RAG_TOKEN_PORTAL` / `RAG_TOKEN_AGENT` / `RAG_TOKEN_RUNS` | çağıran (portal-api / agent-service / runs-worker) ve rag-service | servisler arası başlık, çift başına (SG F1.4) |
| `SANDBOX_TOKEN_AGENT` / `SANDBOX_TOKEN_RUNS` | agent-service / runs-worker ve sandbox-service (kümede Secret `hisar-sandbox/sandbox-service`, anahtarlar `token-agent`, `token-runs`) | servisler arası başlık, çift başına (ADR-042, SG F1.4) |
| `SANDBOX_EGRESS_SECRET` | sandbox-service, sandbox-egress (kümede Secret'lar) | sandbox ağ çıkışı oturum belirtecinin HMAC anahtarı (ADR-053) |
| kasa `transit/keys/sandbox-agent`, `sandbox-runs` | imza: agent-service / runs-worker (kasa politikası); açık anahtar: sandbox-service (ConfigMap `hisar-sandbox/sandbox-service`, `job_jwks`) | iş belirtecinin imza anahtarı (RS256, özel anahtar kasadan çıkmaz; SG F2 K3) — `SANDBOX_TENANT_KEY`'in yerine |
| `PORTAL_TOKEN_VOICE_AGENT` | voice-agent ve portal-api | görüşmede kurum belirtecini yenileme ucu, çift başına (SG F2) |
| `WATERMARK_TOKEN_PORTAL` / `WATERMARK_TOKEN_VOICE` | portal-api / voice-service ve watermark | filigran servisinin servis belirteci, çift başına (SG F0.4, F1.4) |
| `VLLM_API_KEY` | LiteLLM, portal-api, voice-service (`.env`); GPU sunucusunda vLLM (`.env.gpu`, aynı değer) | vLLM `/v1` uçlarının anahtarı (SG F0.4); `/health`, `/metrics` anahtarsız |
| `SANDBOX_RUNTIME_CLASS` | sandbox-service (kümede ConfigMap) | sır değil; sunucuda `gvisor` zorunlu (`make check-env`), yerelde boş = runc (M1) |
| (Prometheus küme belirteci) | Prometheus | `.env`'de değil: kümenin salt okunur servis hesabı `hisar-monitoring/prometheus` (Secret `prometheus-token`); `make sandbox-cluster-up` `sandboxk8sscrape` volume'una yazar, değer basılmaz (M1 adım 6) |
| `RUNS_KEY_SECRET` | agent-service, runs-worker (yalnızca kasasız kurulumda) | kuyruktaki müşteri anahtarının şifresi (AES-GCM, ADR-048); en az 32 karakter. Kasa varken transit `runs-key`, değer kasaya yazılmaz |
| `MARKETPLACE_SEAL_KEY` | agent-service, runs-worker (MP adım 4'ten) | pazaryeri paketlerinin mühürünü açan gizli anahtar (X25519; MP MK2); `make marketplace-keys` üretir, ekrana yazmaz. portal-api ve operatör aracı bu değişkeni okumaz (mimari test) |
| `MARKETPLACE_SEAL_PUBLIC_KEY` | operatör aracı (`make package-publish`) | açık anahtar, **sır değil**: gizli anahtardan türetilir; yalnızca mühürler |
| `API_BRIDGE_SECRET` | portal-api, api-bridge | yalnızca LiteLLM → köprü bağlantı belirteçlerinin türetme anahtarı (HMAC, ADR-051) |
| `API_BRIDGE_TOKEN_PORTAL` | portal-api, api-bridge | portal → köprü servis belirteci (SG F1.4: eskiden `API_BRIDGE_SECRET`'in ikinci işiydi) |
| `GUARD_TOKEN_PORTAL` / `GUARD_TOKEN_OPS` | çağıran (portal-api / ops-api) ve guard-service | Koruma Servisi iç uçları (Dene ve durum, ops koruma modeli kartının durumu), çift başına (KS, SG F1.4); yalnızca kasada; çağıranın alanı `GUARD_SERVICE_TOKEN`. guard-service ikisi olmadan açılmaz. Koruma denetiminde agent-service / runs-worker'ın imzalı koruma belirteci (`guard-agent`, `guard-runs` transit anahtarı) geçitte doğrulanır (KS adım 24c) |
| `GUARD_TOKEN_AGENT` / `GUARD_TOKEN_RUNS` | çağıran (agent-service / runs-worker) ve guard-service | yalnızca maske uçları: web araması sorgusu (`/internal/mask`; WA, ADR-107) ve koşu ayrıntısı (`/internal/mask-batch`; KAY, ADR-112), çift başına iki ayrı değer; yalnızca kasada (`make bao-import` üretir); çağıranın alanı `GUARD_SERVICE_TOKEN`. guard-service `WEB_SEARCH_ENABLED=true` ya da `RUN_DETAIL_ENABLED=true` iken ikisi olmadan ya da ikisi aynıyken açılmaz; kapalıyken isteğe bağlı. Koşu ayrıntısı açıkken `make up-app` bunu servisleri kurmadan önce denetler (`make guard-check`) |
| `DOCGEN_TOKEN_PORTAL` / `DOCGEN_TOKEN_AGENT` / `DOCGEN_TOKEN_RUNS` | çağıran (portal-api / agent-service / runs-worker) ve docgen-service | sunum motoru iç uçları (SM, ADR-108): portal-api yalnızca şablon işleme ve silme, agent-service / runs-worker yalnızca çizim; çift başına üç ayrı değer, yalnızca kasada (`make bao-import` üretir); çağıranın alanı `DOCGEN_SERVICE_TOKEN`. docgen-service üçü olmadan ya da ikisi aynıyken açılmaz |
| kasa `transit/keys/docgen-portal`, `docgen-agent`, `docgen-runs` | imza: portal-api / agent-service / runs-worker, her biri yalnızca kendisininki; açık anahtar: docgen-service (`transit_public`) | sunum motoru iş belirtecinin imza anahtarı (RS256, `aud = docgen-service`; belirteçteki kurum işlenen / çizilen şablonun kurumudur; security koşul 5) |
| `BRAVE_API_KEY` | agent-service, runs-worker (kasa; `.env` tohumu) | platformun Brave Search API anahtarı (WA, ADR-107); başka süreçte yok. `WEB_SEARCH_ENABLED=true` iken `make check-env` ister; boşsa kasaya yazılmaz ve araç verilmez |
| `LITELLM_ADMIN_TOKEN_GUARD` | guard-service ve litellm-admin | guard-service → yönetim geçidi; yalnızca kurumun yargıç anahtarını üretip silebilir (KS 9a); yalnızca kasada |
| `GUARD_GATEWAY_SECRET` | LiteLLM (`.env`) ve guard-service (kasa) | LiteLLM → geçit koruma ucu `x-api-key` (KS, ADR-104) |
| kasa `transit/keys/guard-agent`, `guard-runs` | imza: agent-service / runs-worker (kasa politikası); açık anahtar: guard-service (`transit_public`) | koruma belirtecinin imza anahtarı (başlık `hisar-guard-token`; geçişte eski ad `x-hisar-guard-token` da okunur, kaldırma sonraki iş, ADR-104 Ek 5; RS256, `aud = guard-service`; KS) |
| `API_SECRETS_KEY` | portal-api, api-bridge (yalnızca kasasız kurulumda) | müşterinin REST API sırrının şifresi (AES-GCM, bağlam bağlantı kimliği; ADR-051); en az 32 karakter. Kasa varken transit `api-secrets`, değer kasaya yazılmaz |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | LiteLLM → Langfuse | iz gönderimi |
| `LANGFUSE_SALT`, `LANGFUSE_ENCRYPTION_KEY`, `NEXTAUTH_SECRET` | Langfuse | **değiştirilmez**; değişirse kayıtlı veri / anahtarlar okunamaz |
| `CLICKHOUSE_PASSWORD` | Langfuse | |
| `SMTP_USER` / `SMTP_PASSWORD` | Keycloak, portal-api, ops-api, Alertmanager | yerelde boş (Mailpit) |
| `BACKUP_PASSPHRASE` | `make backup` | yerelde boş → yedek şifresiz |

Oturum çerezleri için imzalama sırrı yoktur: çerezde rastgele bir değer, Redis'te onun özeti durur.

---

## 5. Değiştirme (sır dönüşümü)

| Ne | Bugün nasıl |
|---|---|
| `kc_user`, `litellm_user`, `langfuse_user`, `hisar_ops`, `hisar_monitor` | `.env`'de değiştir → `make db-service-roles` → ilgili servisi yeniden başlat |
| Redis kullanıcıları | `.env`'de değiştir → redis ve onu kullanan servisler yeniden başlatılır (ACL açılışta kurulur) |
| Keycloak istemci sırları | Keycloak'ta yeni sır üret → `.env` → servisi yeniden başlat (docs/08) |
| `SYSTEM_INGEST_KEY` | `make ingest-key` → `.env` → ingest-worker ve rag-service yeniden başlatılır |
| `hisar_app`, `hisar_owner`, `hisar_ro`, `hisar` | **komut yok, elle:** `ALTER ROLE … PASSWORD` → `.env` → uygulama servisleri yeniden başlatılır |
| `LITELLM_MASTER_KEY` | **komut yok, elle:** `.env` → `make bao-import` → litellm, litellm-admin, ops-api yeniden başlatılır |
| Nesne deposu kullanıcıları | **komut yok, elle:** `.env` → `objectstore-init` yeniden çalıştırılır → servis yeniden başlatılır |
| `RAG_TOKEN_*` | **elle:** `.env`'de çiftin satırı → `make bao-import` → çağıran ve rag-service yeniden başlatılır (`make up-app`) |
| `BRAVE_API_KEY` | **elle:** Brave panelinde yeni anahtar → `.env` → `make bao-import` → `make up-app` (agent-service, runs-worker); eski anahtar ikisi yeniden açıldıktan sonra Brave panelinde silinir |
| `GUARD_TOKEN_*`, `DOCGEN_TOKEN_*`, `LITELLM_ADMIN_TOKEN_GUARD` | `make secret-rotate name=<AD>` → `make up-app` → `make secret-retire name=<AD>` → `make up-app` (kesintisiz; çağrılan önceki değeri de kabul eder) |
| `GUARD_GATEWAY_SECRET` | **elle, sırayla** (LiteLLM yalnızca güncel değeri taşır; litellm yeniden başlaması sohbeti kısa keser → bakım penceresinde): 1) `.env`'de eski değeri `GUARD_GATEWAY_SECRET_PREVIOUS` satırına taşı, `GUARD_GATEWAY_SECRET`'e yeni değer → `make bao-import` → `docker compose restart guard-service` (yeni + önceki kabul); 2) `docker compose up -d litellm` (yeni değerle); 3) `GUARD_GATEWAY_SECRET_PREVIOUS` satırını sil → `make bao-import` → `docker compose restart guard-service` |
| `SANDBOX_TOKEN_*` | **elle:** `.env`'de çiftin satırı → `make bao-import` → `make up-app` (kümedeki Secret ve servis de yenilenir) |
| `SANDBOX_EGRESS_SECRET` | **elle:** `.env` → `make sandbox-cluster-service` (sandbox-service ve vekil birlikte); açık ağlı oturumların belirteci geçersiz olur (en çok oturum süresi kadar etki) |
| iş anahtarları (`sandbox-agent`, `sandbox-runs`) | kasada döndürülür (`transit/keys/<ad>/rotate`) → `make sandbox-cluster-service` (yeni açık anahtar; eskiler de JWKS'te kalır, uçuştaki belirteçler geçerli) |
| koruma belirteci anahtarları (`guard-agent`, `guard-runs`) | kasada döndürülür (`transit/keys/<ad>/rotate`) → **`docker compose restart guard-service`**: açık anahtarları yalnızca açılışta okur (bütün sürümler; eski imzalar geçerli kalır). Yeniden başlatmadan önce yeni sürümle imzalanan belirteç geçersiz sayılır (geçitte `guard.foreign_token` ve kurumun varsayılan profili; asistanın seçtiği profil uygulanmaz) — döndürme bakım penceresinde |
| `VLLM_API_KEY` | **elle:** önce uygulama sunucusu (`.env` → litellm, portal-api, voice-service yeniden başlatılır, `make models-sync`; anahtarsız vLLM fazla başlığı yok sayar), sonra GPU (`.env.gpu` → `make models && make gpu-up`) |
| `WATERMARK_TOKEN_*` | **elle:** `.env`'de çiftin satırı → `make bao-import` → yan konteyner `secrets-watermark` değeri en geç 60 sn'de tmpfs dosyasına yazar (hemen: `docker compose restart secrets-watermark`) → **watermark ve çağıran yeniden başlatılır** (`docker compose restart watermark <çağıran>`; watermark dosyayı yalnızca açılışta okur; arada seslendirme `watermark_unavailable`) |
| `PORTAL_TOKEN_VOICE_AGENT` | **elle:** `.env` → `make bao-import` → yan konteyner `secrets-voice-agent` en geç 60 sn'de dosyaya yazar (hemen: `docker compose restart secrets-voice-agent`) → **voice-agent ve portal-api yeniden başlatılır** (voice-agent dosyayı yalnızca açılışta okur; açık görüşmeler düşer) |
| `REDIS_VOICE_AGENT_PASSWORD` | Redis kullanıcıları satırı; ayrıca `make bao-import` (voice-agent'ın `REDIS_URL`'i kasada) → yan konteyner dosyayı yeniler → voice-agent yeniden başlatılır |
| `API_BRIDGE_TOKEN_PORTAL` | **elle:** `.env` → `make bao-import` → portal-api ve api-bridge yeniden başlatılır; LiteLLM'deki bağlantılar etkilenmez |
| Prometheus küme belirteci | `kubectl -n hisar-monitoring delete secret prometheus-token` → k3s yeniden uygular (auto-deploy) → `make sandbox-cluster-up` |
| `API_BRIDGE_SECRET` | **elle:** `.env` → portal-api ve api-bridge yeniden başlatılır; LiteLLM'deki API bağlantılarının belirteci eski kalır → bağlantılar yeniden kurulmalı (sonra: `make api-bridge-rekey`) |
| `API_SECRETS_KEY` (kasasız kurulum) | **elle:** değişirse kayıtlı müşteri sırları çözülemez (`api_secret_unreadable`); kurumlar REST API kimliklerini yeniden girer |
| `MARKETPLACE_SEAL_KEY` | **değiştirme:** yayımlanmış her paket sürümü bu anahtarla mühürlü; değişirse kurulu ajanlar açılamaz. Sızarsa: yeni anahtar (`make marketplace-keys` öncesi satırı sil) + bütün paketleri yeni sürümle yeniden yayımla + kurulumları yükselt |
| `RUNS_KEY_SECRET` (kasasız kurulum) | **elle:** kuyrukta koşu yokken değiştir (`runs` satırlarında `key_sealed` boş); agent-service ve runs-worker birlikte yeniden başlatılır. Kuyruktaki koşular yeni anahtarla açılamaz → `failed` |

Sır bir log'a ya da yanlış yere sızarsa: docs/08 › "Loga sır sızarsa".

---

## 6. Bilinen eksikler

Bu doküman yazılırken bulunanlar; ayrı işlerle kapatılacak.

1. ~~`make seed` çalışmıyor~~ **Kapandı (TB, 2026-10-24):** hedef kaldırıldı; yerel demo kurumu docs/04'teki
   akışla (kayıt → `make tenant-approve` → `make eval-setup`).
2. ~~Yerel `.env` eskimiş olabilir~~ **Kapandı (TB5.6):** `make env-sync` eksik sırları (rastgele) ve compose'un
   varsayılansız kullandığı ayarları (örnekteki değerle) ekler; `check-env` (her `make up*` öncesi) ikisinin de
   eksik adını yazıp durur. Sunucuda `update.sh` önce `sync`, sonra `check` çalıştırır.
   GH (2026-11-26): çekirdek hedefleri (`up`, `up-obs`, `up-mon`) `check-env-core` (kasa kimliği hariç),
   `up-app*` / `up-all` `check-env`; sunucuda `update.sh` `sync`'ten sonra `env_check` (`host/vault.sh`; kök varsa
   `check-core`, yoksa `check`).
3. ~~`realm-hisar.json` `hisar-grafana` istemcisini ve `platform-operator` rolünü içeriyor~~ **Kapandı (TB5.6):**
   ikisi de realm dosyasından kaldırıldı; temiz kurulumda müşteri realm'inde operatör izi yok. Var olan kurulumda
   bir kez `make kc-ops-cleanup` (idempotent).
4. **Yerel yedekler şifresiz — kabul (TB5.6):** `BACKUP_PASSPHRASE` yalnızca `HISAR_ENV=staging/prod`'da zorunlu
   (`check-env` durur); yerel yığında müşteri verisi yok, yedek geliştirici makinesinde kalır. Yerel yedeği makineden
   çıkaracaksan önce `.env`'e `BACKUP_PASSPHRASE` yaz.
5. **`owui_user` / `owui_demo`** — Open WebUI kurulmaz (ADR-008); hiçbir betik bunları oluşturmaz. Eski yerel
   veritabanında kaldıysa elle silinir (veri gider, yalnızca o demo):
   `docker compose exec postgres psql -U hisar -c 'DROP DATABASE IF EXISTS owui_demo' -c 'DROP ROLE IF EXISTS owui_user'`.
6. **Dönüşüm komutu olmayan sırlar** (bölüm 5'te "elle" yazanlar).
7. ~~`compose.yml` içinde anılan `make objectstore-migrate` hedefi yok~~ **Kapandı:** anış kaldırılmış.

---

## 7. Üretim

### 7.1 Kararlar

| Konu | Karar |
|---|---|
| Kimde | **İki kişi.** Her birinin kendi operatör hesabı ve kendi TOTP'si; hesap paylaşılmaz. Yönetici parolaları (Keycloak, Langfuse, Grafana) ikisinin erişebildiği kasada |
| Sır kasası | Kurumun parola yöneticisi var mı **belli değil** (BT'ye sorulacak). O zamana kadar: KeePassXC şifreli dosyası (7.2) |
| Dönüşüm | Kritik sırlar **90 günde**, diğerleri **yılda** bir; kişi ayrılınca ve sızıntı şüphesinde **hemen** (7.5) |
| Kurum açma | Bugünkü akış: **kayıt + operatör onayı** (7.4) |

### 7.2 Sır kasası

Sunucudaki `infra/.env` tek **çalışan** kopyadır. Kasada şunların **kopyası** durur:

- `infra/.env` dosyasının tamamı
- `BACKUP_PASSPHRASE` (ayrıca, ayrı kayıt olarak — yedekler onsuz açılmaz)
- Keycloak yöneticisi, Langfuse yöneticisi, Grafana yöneticisi parolaları

Kurallar:

- Sır e-posta, sohbet, bilet, ekran görüntüsü ya da log'a yazılmaz.
- `.env` her değiştiğinde (dönüşüm, `make ingest-key`, yeni değişken) kasadaki kopya **aynı gün** güncellenir.
- Kasaya iki kişi erişir; üçüncü kişi eklenmez.

Kasa seçimi:

- Kurumun parola yöneticisi varsa: içinde "Hisar üretim" kasası açılır, yalnızca iki kişi.
- **Geçici çözüm (şimdi):** KeePassXC şifreli dosyası. Bulut yok, veri yurt dışına çıkmaz. İki kopya:
  biri birinci kişinin bilgisayarında, öteki çevrimdışı (şifreli USB, fiziksel kasa). Ana parolayı iki kişi bilir.

### 7.3 İlk kurulum (bir kez, sırasıyla)

1. **`.env`:** sunucuda `.env` yoksa `cd infra && make init`. Ardından üretim geçiş betiği
   (docs/16 › Adım 1) üretim ayarlarını yazar, SMTP parolasını sorar, `BACKUP_PASSPHRASE` yoksa üretir ve
   `check-env` ile üretim kurallarını denetler (ADR-035).
2. **Kasaya kopyala:** `.env` ve `BACKUP_PASSPHRASE` kasaya.
3. **Keycloak yöneticisi** (`KC_BOOTSTRAP_ADMIN_*`): betikler (`make kc-*`) bu hesabı kullanır, silinmez.
   Parolası yalnızca `.env`'de ve kasada.
4. **Operatörler:** iki kişi için ayrı ayrı `make kc-operator email=…` (docs/16 › Adım 5). Geçici parola yüz yüze
   ya da kasa üzerinden verilir; ilk girişte yeni parola (14+) ve TOTP kurulur.
5. **Langfuse yöneticisi:** ilk girişten sonra arayüzden değiştirilir; yeni değer `.env`'e ve kasaya yazılır
   (`.env`'deki değer yalnızca ilk açılışta okunur, sonra eşleşmez).
6. **Grafana yöneticisi:** yalnızca acil durum. Parola kasada; günlük giriş operatör hesabıyla.
7. **Sistem indeksleme anahtarı:** `make ingest-key` → `.env` `SYSTEM_INGEST_KEY` → kasadaki kopya güncellenir.
8. **İlk yedek:** `make backup` ve `make backup-verify`; yedek dosyalarının şifreli olduğu görülür.

### 7.4 Günlük akışlar

**Kurum açma**

1. Müşteri portaldan kaydolur; gerçek e-postasına gelen bağlantıyla doğrular.
2. Başvuru operatör konsolunda **Başvurular**'a düşer; operatör inceler ve onaylar (ya da reddeder).
3. Onayla kurumun Keycloak realm'i, sahip hesabı ve LiteLLM takımı kurulur; sahibine parola belirleme e-postası gider.
4. Kurum sahibi kendi kullanıcılarını davet eder; her kişi kendi parolasını koyar.
5. Kurum SSO isterse sihirbazı doldurur, operatör onaylar (ADR-034); o kurumun kullanıcıları kendi
   sistemleriyle girer.

**Kayıp durumları**

| Ne kayboldu | Ne yapılır |
|---|---|
| Müşterinin parolası | Giriş ekranında "Parolamı unuttum". Operatör müşteri parolası görmez, sıfırlamaz |
| Müşterinin API anahtarı | Geri getirilmez. Kurum yöneticisi eskisini iptal eder, yenisini oluşturur |
| Operatörün parolası ya da telefonu (TOTP) | **Öteki operatör** Keycloak yönetiminden geçici parola verir ve OTP'yi siler (bölüm 3 › Parola kaybı). İki kişi olmasının nedeni budur |
| Yönetici parolaları (Keycloak, Langfuse, Grafana) | Kasadan okunur |

### 7.5 Dönüşüm takvimi

| Sıklık | Sırlar |
|---|---|
| **90 günde bir** | `LITELLM_MASTER_KEY`, Keycloak yönetici parolası, Grafana ve Langfuse yönetici parolaları |
| **Yılda bir** | Postgres servis rolleri, Redis kullanıcıları, nesne deposu kullanıcıları, öteki Keycloak istemci sırları, iç servis belirteçleri (`RAG_TOKEN_*`, `SANDBOX_TOKEN_*`, `WATERMARK_TOKEN_*`, `API_BRIDGE_TOKEN_PORTAL`, `GUARD_TOKEN_*`, `LITELLM_ADMIN_TOKEN_GUARD`, `GUARD_GATEWAY_SECRET`), `SYSTEM_INGEST_KEY`, `CLICKHOUSE_PASSWORD` |
| Kurumun kuralına göre | `SMTP_PASSWORD` (kurumun e-posta hesabı) |
| **Değiştirilmez** | `LANGFUSE_SALT`, `LANGFUSE_ENCRYPTION_KEY`, `NEXTAUTH_SECRET` — değişirse kayıtlı veri ve anahtarlar okunamaz |
| Dikkatle | `BACKUP_PASSPHRASE` — değişirse eski yedekler **eski** parolayla açılır; eski parola, o yedeklerin saklama süresi bitene kadar kasada kalır |

- **Kim:** iki operatörden biri; ortak takvime hatırlatıcı konur.
- **Nasıl:** bölüm 5. Komutu olmayanlar şimdilik elle (7.8).
- **Her dönüşümden sonra:** kasadaki `.env` kopyası güncellenir; ne zaman, kim, hangi sır not edilir (değer yazılmaz).

### 7.6 Kişi ayrılınca ya da sızıntı şüphesinde

1. **Hesabı kapat:** Keycloak yönetimi › `hisar-ops` › kişi: devre dışı bırak, `platform-operator` rolünü kaldır,
   oturumlarını sonlandır.
2. **Sırları döndür:** kişi sunucuya ya da kasaya eriştiyse **hepsini** (7.5'teki bütün satırlar, "değiştirilmez"
   olanlar hariç). Yalnızca konsolu kullandıysa sır dönüşümü gerekmez.
3. **Kasayı kapat:** kişinin kasa erişimini kaldır; KeePassXC'de ana parolayı değiştir.
4. **Yerine:** yeni ikinci kişi için `make kc-operator` (7.3 › 4).
5. Sızıntıda ayrıca docs/08 › "Loga sır sızarsa".

### 7.7 Felaket: sunucu kaybı

Kasadan `.env` ve `BACKUP_PASSPHRASE` alınır → yeni sunucu kurulur → yedekten geri dönülür (docs/08 › Yedekleme).
**Kasa yoksa yedek açılamaz** — kasanın ve iki kişinin şart olmasının asıl nedeni budur.

### 7.8 Sonraki işler (henüz yapılmadı)

- [ ] BT'ye sor: kurumsal parola yöneticisi var mı? Varsa KeePassXC'den taşın.
- [ ] Dönüşüm komutları: `hisar_app` / `hisar_owner` / `hisar_ro`, `LITELLM_MASTER_KEY`, nesne deposu kullanıcıları,
  iç servis belirteçleri (bugün elle).
- [x] `check-env`: eksik sır ve compose ayarı (bölüm 6 › 2, TB5.6).
- [x] `realm-hisar.json`'da operatör izi yok (bölüm 6 › 3, TB5.6).
- [ ] Keycloak `master` realm'indeki yöneticiye TOTP; önce `make kc-*` betikleriyle çakışmadığı denenir.

### Webhook imza sırları (ADR-048)

Kurumun webhook adresi başına `whsec_…` sırrı: oluşturma ve yenilemede **bir kez** gösterilir, `tenant_webhooks`
tablosunda durur (imza için ham hali gerekir; tablo RLS + FORCE, `hisar_ro` okuyamaz). Denetim kaydında sır yok.
Kurum portalda "Sırrı yenile" ile döndürür; eski sırla imzalı bildirim gelmez.
