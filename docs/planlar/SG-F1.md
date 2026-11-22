# SG F1 — Kasa, servis kimliği, dinamik veritabanı kullanıcıları, şifreleme hizmeti (tek sunucuda)

**Durum: onaylandı (TL, 2026-11-16: "hepsi uygundur başla"; K3 hvac, K6 DBOS istisnası kabul).** Üst plan: `docs/planlar/SG.md` (F1). Kararlar (TL, 2026-11-16): kasa OpenBao
("uygundur yap"); kilit **otomatik** açılır ("otomatik açılsın şimdilik"); LiteLLM ana anahtarı iç `litellm-admin`
servisinde ("B ile devam et"). Çalışma biçimi: adımlar durmadan, adım başı commit, faz sonunda tek rapor; sapmada
sorulur.

**Uygulama (2026-11-17): tamamlandı.** Commit'ler: F1.1 2dfade9d · F1.2 9447ed44, 5c9e3a13 · F1.3 2a25d2c7 · F1.4
7b1749e9, 4a4d92d3 · F1.5 20c9bc78 · F1.6 92a88155 · F1.7 7eeb5b91, ecf80b73 · ek (kasa asıl kaynak, `.env`'de uygulama
sırrı yok, `hisar_app` girişsiz, operatör komutları kapsayıcıda; TL "evet yap hepsini") 35c22617 · F1.8 5c8ec81e
(K8 güncellemesi) · F1.9 belgeler. Plandan sapmalar (TL'ye raporlandı): CI'da her süreç testinin kendi rolüyle
koşması yerine gerçek Postgres'te geçici kullanıcı kurma / erişim testi; iç belirteçlerde eski / yeni birlikte
geçerlilik ve yeniden başlatma tatbikatı yapılmadı (TL kesintiyi kabul etti); zamanlanmış ajanlarda kaçırılan tur
politikası ayrı iş.

**Sonraki değişiklik (2026-11-22, SR):** F1.6'nın geçici kullanıcıları, kiranın yenilenmeyen servis belirtecine bağlı
olması yüzünden saatte bir siliniyordu; kasanın sabit rol kipine geçildi (`docs/planlar/SR.md`, ADR-091 eki).

## 1. Bugün

- Sırlar `infra/.env`'de düz; aynı dosya bütün servislere yüklenir (yalnızca `Settings` sınıfı alanı sınırlar, Z4).
- 10 uygulama servisi veritabanına tek `hisar_app` rolüyle ve tek parolayla bağlanır (B1).
- Müşteri sırları uygulamada AES-GCM ile şifrelenir; anahtarlar `.env`'de (`API_SECRETS_KEY`, `RUNS_KEY_SECRET`,
  `VOICE_BATCH_KEY_SECRET`, `MARKETPLACE_SEAL_KEY`; `SecretBox` / `SealedBox`, 31 kullanım). Anahtar döndürmek
  bütün veriyi yeniden şifrelemek demek; bugün yolu yok (B5).
- LiteLLM ana anahtarı internete açık portal-api'de (B2); portal-api zamanlanmış yönetim işlerini de koşar.

## 2. Hedef (F1 sonunda)

| Konu | F1 sonrası |
|---|---|
| Sırların kaynağı | OpenBao (`hisar/` KV v2). `.env`'de uygulama sırrı kalmaz; yalnızca servis başına giriş kimliği dosyası ve üçüncü taraf bileşenlerin değerleri (§5 sınır) |
| Servis kimliği | Servis başına AppRole + politika (repo'da HCL, CI denetler): servis yalnızca kendi yolunu okur |
| Veritabanı | Servis başına **geçici** kullanıcı (OpenBao veritabanı motoru): yalnızca kullandığı modüllerin tabloları, kira süresince. `hisar_app` girişsiz kalır |
| Şifreleme | `Crypto` portu → OpenBao transit; anahtar kasadan çıkmaz, döndürme kasada. Eski şifreli veri göçle yeniden şifrelenir |
| LiteLLM ana anahtarı | Yalnızca `litellm-admin` (iç ağ) ve ops-api'de; portal-api'de LiteLLM yönetim kimliği yok |
| Denetim | Her sır okuma / şifreleme kasanın denetim kaydında → Loki (değer yok, HMAC'li) |

## 3. Bileşenler ve kararlar

**K1 — OpenBao kapsayıcısı.** `openbao/openbao` (en az 2 haftalık 2.x sürümü, özetle sabit; bugün 2.6.x/2.7.x
adayları ölçülür). Tek düğüm, gömülü depolama (raft; kümede aynı depolama çok düğüme çıkar), adlandırılmış volume
`baodata`. Ağ: yalnızca uygulama servislerinin ağı (`vault`), dışarı rota yok, port yalnızca `127.0.0.1`.

**K2 — Otomatik kilit açma (TL kararı).** OpenBao'nun yerleşik **static seal**'i (2.4.4+): kilit anahtarı
`infra/secrets/openbao-seal.key` (kök sahipli, 600, `.gitignore`'da, veri volume'undan ayrı), compose `secrets:` ile
salt okunur bağlanır. `make bao-init` ilk kurulumda üretir; kurtarma anahtarları ve ilk kök belirteci kök sahipli
dosyaya yazılır, ekrana basılmaz — TL çevrimdışı saklar, dosyayı siler. Kök belirteci önyüklemeden sonra iptal edilir.
Sınır (docs/08'e yazılır): sunucuda kök yetkisi alan kilit anahtarına da ulaşır; kazanç yedek / disk çalınmasına
karşı. HSM gelince yalnızca `seal` bloğu değişir (pkcs11 KMS eklentisi).

**K3 — İstemci kitaplığı (TL kararı gerekir, yeni bağımlılık).** Öneri: **hvac** (Apache-2.0, Vault API'sinin olgun
Python istemcisi; OpenBao aynı API). Alternatif: `httpx` ile kendi ince adaptörümüz (yalnızca kullandığımız ~8 uç).
§6 "önce olgun kütüphane" → hvac; §8 tablosuna satır. hvac eşzamanlıdır: açılışta ve arka plan yenilemesinde
iş parçacığında çağrılır (sıcak yolda kasa çağrısı yok; transit hariç, o da `httpx` ile değil hvac + `to_thread`).

**K4 — Uygulama sırrı nasıl okunur.** Kendi `pydantic-settings` kaynağımız (yığının yeteneği: özel ayar kaynağı):
`OpenBaoSettingsSource` servisin yolundaki anahtarları `Settings` alanlarına doldurur; ortam değişkeni yine
önceliklidir (yerel test, CI). Servis kodu değişmez, `Settings` sınıfları aynı. Kasa yoksa (CI, birim test) kaynak
devre dışı. Reddedilen: OpenBao Agent kenar kapsayıcısı (10 servis × ek kapsayıcı, ortam dosyası diskte kalır).

**K5 — Giriş kimliği.** Servis başına AppRole: `role_id` + `secret_id` dosyası (`infra/secrets/approle/<servis>`,
compose `secrets:`). `secret_id` ağ aralığına bağlı (`secret_id_bound_cidrs`: uygulama ağı), belirteç kısa ömürlü
ve yenilenir. Kümede (F3) bu dosya kalkar, servis hesabıyla giriş.

**K6 — Dinamik veritabanı kullanıcısı.**
- Modül rolleri (`hisar_m_<modül>`, NOLOGIN, NOBYPASSRLS): ANAYASA §2 tablosundan üretilen GRANT'lar (`make migrate`
  sonunda uzlaştırıcı; yeni tablo göçle gelir, yetki aynı komutla). RLS ve `app.tenant_id` aynen.
- Süreç → modül kümesi: süreç bileşiminin import grafiğinden **CI'da çıkarılır** (`test_modules.py` deseni) ve
  `infra/openbao/db-roles.toml`'a yazılır; elle liste yok, sapma CI'da kırılır.
- OpenBao veritabanı motoru, servis başına rol şablonu: `CREATE ROLE … LOGIN IN ROLE hisar_m_x, hisar_m_y VALID UNTIL`.
  Kira 1 sa, en çok 24 sa.
- `hisar_core.db`: motor `async_creator` ile her yeni bağlantıda güncel kimliği kullanır; `pool_recycle` kiranın
  yarısı; arka plan görevi kirayı yeniler, dolmadan yenisini alır. DBOS: `DBOSConfig.system_database_engine` ile aynı
  kimlik kaynağı (ölçülür; olmazsa DBOS için **statik rol + döndürme**, sapma TL'ye).
- Göçler `hisar_owner` ile kalır (kasadan statik rol). `hisar_app` geçişte modül rollerinin birleşimi, sonra NOLOGIN.

**K7 — Şifreleme hizmeti.** `hisar_core` `Crypto` portu (`seal(plain, aad)`, `open(token, aad)`), transit adaptörü
(anahtar başına amaç: `runs-key`, `voice-batch`, `api-secrets`, `webhook`; bağlam = bugünkü `aad`). Şifreli metin
`bao:v1:…`; okuma iki biçimi de tanır (`v1.` eski). `make crypto-rewrap` eski metinleri yeni biçime çevirir; bitince
eski anahtarlar ve `SecretBox` okuma yolu kalkar. Webhook imza sırları ve Redis'teki kısa ömürlü anahtarlar da
şifreli (B8). `MARKETPLACE_SEAL_KEY` (asimetrik mühür) özel anahtarı kasada KV'de; mühürleme kodu aynı.

**K8 — `litellm-admin`.** Yeni süreç `apps/litellm_admin` (FastAPI, iç ağ, Traefik'te rota yok). Ana anahtar
yalnızca burada ve ops-api'de. portal-api'nin bugünkü LiteLLM portları (anahtar üret / sil / listele, MCP sunucusu,
koruma, kullanım, takım bilgisi) **niyet uçlarına** dönüşür: "kurum X için sohbet anahtarı üret" gibi; kurum ↔ takım
eşlemesini, sabit parametreleri, izinli işlem listesini servis zorlar. Çağıran kimliği: servis belirteci + F0.2'nin
imzalı kurum bildirimi (`hisar_core.tenant_assertion`). portal-api'deki zamanlanmış yönetim işleri (model, koruma
uzlaştırma, MCP araç tazeleme) ops-api'ye taşınır. portal-api tarafında portlar aynı kalır, yalnızca adaptör değişir.

> **K8 güncellemesi (TL, 2026-11-17).** (1) Niyet uçları yerine **kural denetimli ara geçit**: `litellm-admin`,
> LiteLLM yönetim API'sinin önünde portalın belirtecini doğrular, yalnızca portalın kullandığı işlemleri geçirir ve
> gövdeyi denetler (anahtar yalnızca takıma bağlı; yönetici anahtarı, `allowed_routes`, `user_role`, model listesi
> yok; takıma yalnızca katalog müşteri modelleri; model kaydı yalnızca `models.toml` dağıtımıyla birebir; MCP
> ucunda yalnızca araç listeleme), ana anahtarı kendisi ekler. portal-api bağdaştırıcıları aynı kaldı. Gerekçe:
> kurum bildirimini portal-api imzaladığı için portal ele geçirilince koruma sağlamaz; asıl tehdit ana anahtarla
> yetki yükseltme (F0.3). (2) Zamanlanmış yönetim işleri **portal-api'de kalır**, geçitten çalışır (ops-api'ye
> taşınmaz).

## 4. Adımlar (adım başı commit)

1. **ANAYASA + ADR-091 + §8.** §8'e OpenBao (platform) ve hvac (kütüphane) satırları; §5'e "uygulama sırrı yalnızca
   kasadan", "servis yalnızca kendi kasa yolu ve kendi DB rolü"; §7'ye değişmez "şifreleme anahtarı uygulamaya
   girmez". ADR-091: kasa seçimi (Vault BSL, Infisical, Conjur neden değil), static seal sınırı.
2. **OpenBao kapsayıcısı + önyükleme.** compose servisi, `infra/openbao/` (yapılandırma, politikalar HCL,
   `bootstrap.sh` — idempotent: KV, transit, veritabanı motoru, AppRole'ler, denetim kaydı stdout → Alloy → Loki),
   `make bao-init` / `bao-bootstrap` / `bao-status`, yedek (`make backup`'a raft anlık görüntüsü), sağlık kontrolü,
   docs/08, docs/18.
3. **`Secrets` ve `Crypto` portları + OpenBao adaptörü** (`hisar_core`), `OpenBaoSettingsSource`, belirteç yenileme.
   Birim test + yerel kasaya karşı tümleşik test (`live` işaretli).
4. **Sırların taşınması.** `make bao-import`: `.env`'deki uygulama sırları kasaya (servis başına yol); iç belirteçler
   çağıran-çağrılan çifti başına ayrılır; `API_BRIDGE_SECRET`'in iki işi ayrılır; `env-sync` artık kasaya yazar.
   Servisler AppRole dosyasıyla açılır; `.env`'den uygulama sırları silinir (`make check-env` kalanı yakalar).
5. **Modül rolleri + süreç → modül kümesi.** Uzlaştırıcı, CI testi (`db-roles.toml` kodla uyumlu), göç sonrası GRANT.
6. **Dinamik veritabanı kullanıcıları.** Veritabanı motoru rol şablonları, `hisar_core.db` kimlik kaynağı ve
   yenileme, DBOS motoru; CI her sürecin testlerini kendi modül rolüyle koşar (izinsiz tabloya erişim kırılır).
   Sonda `hisar_app` NOLOGIN.
7. **Şifreleme hizmetine geçiş.** Transit adaptörü, kullanım yerleri porta, iki biçimli okuma, `make crypto-rewrap`,
   webhook imza sırları ve Redis anahtarları şifreli; sonra eski anahtarlar `.env`'den kalkar.
8. **`litellm-admin`.** Süreç, niyet uçları, portal-api adaptörleri, zamanlanmış işler ops-api'ye, compose (iç ağ),
   portal-api'den `LITELLM_MASTER_KEY` kalkar. Testler: portal-api'de ana anahtar yok; geçit yetki yükseltmeyi ve katalog dışı modeli reddeder (K8 güncellemesi).
9. **Belge ve harita.** docs/08 (kasa işletimi: kilit, yedek, kurtarma, döndürme), docs/18 (sır tablosu kasaya göre),
   docs/02 (roller), mimari harita + artifact'ler (OpenBao süreç akışlarında), SG.md durum.

## 5. Bilinçli sınırlar (F1)

- Üçüncü taraf bileşenler (LiteLLM'in kendi DB parolası, Keycloak, Langfuse, Grafana, MinIO kök) değerlerini hâlâ
  ortamdan okur; değerin kaynağı kasa, `make bao-render` dağıtımda yazar. Kendi dinamik kimlikleri F3'te (ESO / CSI).
- k3s'teki sandbox-service sırları Kubernetes Secret'ında (kasadan `make` ile); kasaya Kubernetes kimliğiyle giriş F3.
- Kilit anahtarı aynı sunucuda (K2 sınırı). Kasa tek düğüm: kasa düşerse yeni kira alınamaz; açık bağlantılar kira
  süresince çalışır, servisler kasa dönünce toparlanır (alarm: `OpenBaoSealed`, `OpenBaoDown`).

## 6. Doğrulama

- Birim: ayar kaynağı (öncelik, eksik yol), belirteç ve kira yenileme, iki biçimli şifre çözme, niyet uçlarında
  kurum zorlaması, politika HCL'lerinin servis yollarıyla uyumu (CI).
- Tümleşik (yerel kasa): servis kendi yolu dışını okuyamaz (403); geçici DB kullanıcısı başka modülün tablosuna
  erişemez; kira dolunca yenisiyle devam; kasa yeniden başlayınca kendiliğinden açılır; rewrap sonrası eski veri okunur.
- Yerel yığın: `make up` → `make bao-init` → `make bao-bootstrap` → `make bao-import` → `make up-app`; portal'da sohbet,
  RAG, sandbox, ses, bağlantı akışları (ekran görüntüsü).
- ruff, pytest (pipefail), tsc -b, eslint, prettier, vitest; e2e yalnızca TL isterse.
