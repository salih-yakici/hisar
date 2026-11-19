# SG — Servis güvenliği: sır kasası, servis kimliği, en az yetki, kurum belirteci

TL (2026-11-16): "bu yapıyı şimdiden anayasamıza uygun olarak ekleyelim, ilerde ölçeklenme geldiğinde hızlıca
ölçekleriz o yüzden bu yapıyı mümkün oldukça geliştirelim tek sunucuda olsak ta bu yapı çalışsın." · "beğendim …
SG planını yeniden yaz."
Durum: **F0, F1 ve F2 tamamlandı (2026-11-16/17/19; `SG-F1.md`, `SG-F2.md`; F1 + F2 sunucuya birlikte); F3–F4 plan.** Dönüşüm dönemi: tek onaycı TL; plan → onay → adım başı commit.
İlişkili: ölçeklenme planı ve mimari harita artifact'lerinin "Servis güvenliği" bölümleri (akış ve yetki matrisi),
ANAYASA §7 değişmezleri (sır kodda değil, kiracı süzgeci + RLS, müşteri anahtarı aşağıya geçer).

## 1. Hedef

Bir servisin kodu ya da sırrı ele geçerse hasar **o servisin işiyle ve o anda elinde geçerli yetkisi olan kurumla**
sınırlı kalsın. Hiçbir servisten bütün kurumların verisine, model geçidinin yönetimine ya da başka servislerin
sırlarına ulaşılamasın; her erişim kimlikli, kısa ömürlü ve kayıtlı olsun. Yapı **bugün tek sunucuda** çalışsın;
kümeye geçişte uygulama kodu değişmeden yalnızca giriş yöntemi ve ağ katmanı güçlensin.

## 2. Dayandığı standartlar

NIST SP 800-207 (sıfır güven), NIST SP 800-204 A/B (mikroservis ve servis ağı güvenliği), PCI DSS 4.0 · 8.6 (uygulama
hesapları, kodda parola yok, döndürme), BDDK bilgi sistemleri yönetmeliği (ayrıcalıklı erişim, en az yetki, anahtar
yönetimi, iz kaydı), OWASP ASVS (sır yönetimi), ISO 27001 Ek A. Bankalardaki CyberArk / Conjur pratiği: her servis ayrı
kimlik, kimliğe politikayla yalnızca kendi sırları, her erişim kayıtlı. Bu plan bunun üstüne dinamik sır, şifreleme
hizmeti ve imzalı kurum belirteci ekler.

## 3. Bulgular (koddan doğrulandı)

| # | Bulgu | Yer |
|---|---|---|
| B1 | 10 uygulama servisi tek `hisar_app` rolü ve tek parolayla; kiracı bağlamını istemci kurduğu için ele geçen servis bütün kurumlara erişir | `infra/compose.yml` (473, 557, 616, 666, 709, 742, 785, 822, 858, 997) |
| B2 | LiteLLM ana anahtarı internete açık portal-api'de (ayrıca ops-api) | `infra/compose.yml:477`, `apps/portal_api/dependencies.py`, `wiring/*` |
| B3 | rag-service iç `/search`: kurum ve gruplar gövdeden | `backend/modules/knowledge/api/search.py:14` |
| B4 | sandbox-service: kurum gövde / sorgudan | `backend/modules/sandbox/api/sessions.py:96-162` |
| B5 | Paylaşılan statik sırlar `.env`'de düz; `API_BRIDGE_SECRET` iki işte; `API_SECRETS_KEY` bütün müşteri sırlarını çözer | compose, `.env.example` |
| B6 | Kimliksiz bileşenler: vLLM portları, filigran, sandboxd, metrik / Loki / Alertmanager, Squid | envanter |
| B7 | Düz `default` ağı; operatör IP listesi WAF arkasında fiilen açık | `infra/traefik/dynamic.yml:31-36` |
| B8 | Redis'te düz kısa ömürlü anahtarlar; webhook imza sırları veritabanında düz | `redis_call_keys`, göç 0041 |

## 4. Kavramlar

| Kavram | Bu planda |
|---|---|
| Kasa | OpenBao: sırlar, servis başına politika, her erişimin kaydı |
| Kasaya giriş | Tek sunucuda AppRole (servis başına kimlik + gizli değer); kümede servis hesabı belirteci / SPIFFE kimliği |
| Dinamik sır | Kasanın veritabanı motoru: servis istedikçe Postgres'te kısa ömürlü kullanıcı açar, süresi dolunca siler |
| Şifreleme hizmeti | Kasanın transit motoru: uygulama anahtarı görmez, "şifrele / çöz" ister |
| Kurum belirteci | Keycloak belirteç değişimiyle (RFC 8693) üretilen, dakikalık, imzalı "bu istek kurum A'nın" bileti |
| mTLS, NetworkPolicy | Servislerin sertifikayla tanışması ve varsayılan kapalı ağ (kümede) |

## 5. Mimari kurallar (anayasaya eklenecek)

1. **Kasa port arkasında.** Uygulama kodu OpenBao API'sini doğrudan çağırmaz: `hisar_core` içinde iki port —
   `Secrets` (sır oku, dinamik veritabanı bağlantı bilgisi) ve `Crypto` (şifrele / çöz). Adaptör bugün OpenBao;
   müşterinin CyberArk / Conjur'una bağlanmak ya da kasayı değiştirmek adaptör ve yapılandırma işidir.
2. **Sır kasada ve kısa ömürlü.** "Sır kodda değil" değişmezi güçlenir: üretim sırları `.env`'de durmaz; tek istisna
   tek sunucuda servis başına kasa giriş değeri (AppRole gizli değeri), dosya izinleri kısıtlı ve döndürülebilir.
3. **Servis başına kimlik ve rol.** Her dağıtım birimi kendi kasa kimliği, kendi veritabanı rolü (yalnızca kendi
   modüllerinin tabloları, §2 tablo sahipliği) ve kendi kasa politikasıyla çalışır.
4. **Kurum yalnızca imzalı belirteçten.** İç uçlar kurum ve kullanıcıyı istek gövdesinden okumaz; kurum belirtecini
   (geçişte müşteri anahtarını) doğrular. Gövdedeki kurumla uyuşmazlık 404.
5. **Kimliksiz bileşen yok.** Her iç uç kimlik ister (belirteç, API anahtarı ya da mTLS); ağ konumu tek başına yetki değildir.

## 6. Fazlar

Her faz kendi ayrıntılı planıyla ve TL onayıyla başlar; her adım ayrı commit, yapılan kısmın testi. F0–F2 bugünkü tek
sunucuda; F3 kümeyle.

### F0 — Acil kapatmalar (yeni teknoloji yok)
1. **B3:** rag `/search` kurumu ve grupları çağıranın anahtarından (LiteLLM `/key/info`, anahtarın kendisiyle;
   agent-service'in çözümlemesi tek kaynakta); gövdeyle uyuşmazlık 404.
2. **B4:** sandbox-service kurumu agent-service'in imzalı, kısa ömürlü **kurum bildiriminden** okur (JWT HS256,
   `x-hisar-tenant`, 5 dk, hedef `sandbox-service`; anahtar `SANDBOX_TENANT_KEY`, servis belirtecinden ayrı); gövde /
   sorgudaki `tenant_id` yalnızca eşleşme denetimi, çelişki 404. TL kararı (2026-11-16, "B ile devam et"): plandaki
   anahtar yolu sandbox'a veritabanı ve LiteLLM erişimi açacağı için seçilmedi; F2'de bildirimin yerini kurum
   belirteci alır.
3. **B2 hazırlık:** LiteLLM açık kaynak rol modeli araştırması (enterprise yok); sonuç TL'ye seçeneklerle.
4. **B6/B7 hızlı:** vLLM `--api-key`, filigrana servis belirteci, operatör IP listesine `ipStrategy` + dar liste (sunucu
   değeri ve WAF kuralı TL ile doğrulanır).

### F1 — Kasa, dinamik veritabanı kullanıcıları, şifreleme hizmeti (tek sunucuda)
1. **OpenBao kapsayıcısı** (Compose, ayrı profil değil çekirdek): kalıcı depolama, kilit açma anahtarı yönetimi
   (TL ile; otomatik kilit açma seçeneği), yedek, denetim kaydı Loki'ye, sağlık kontrolü, `make` hedefleri, docs/08.
2. **`Secrets` ve `Crypto` portları** (`hisar_core`), OpenBao adaptörü, yerel geliştirme için aynı kasa.
3. **Servis başına AppRole ve politika:** dağıtım birimi başına kimlik; politikalar repo'da (kod olarak), CI'da
   denetlenir (her servis yalnızca kendi yolları).
4. **Servis başına veritabanı rolü (B1):** modül rolleri (NOLOGIN, tablo sahipliğinden) + kasanın veritabanı
   motorunda servis başına rol şablonu; servis bağlantı bilgisini kasadan alır, süre dolmadan yeniler (SQLAlchemy
   havuzunda bağlantı ömrü kira süresinin altında). Göçler sahip rolüyle kalır. `hisar_app` geçişte birleşim grubu,
   sonra girişsiz. CI her servisin testlerini kendi rolüyle koşar.
5. **Sırların taşınması (B5):** `.env`'deki sırlar kasaya; iç belirteçler çağıran-çağrılan çifti başına ayrılır,
   `API_BRIDGE_SECRET`'in iki işi ayrılır; env-sync kasaya yazar.
6. **Şifreleme hizmetine geçiş (B5, B8):** `API_SECRETS_KEY`, `RUNS_KEY_SECRET`, `VOICE_BATCH_KEY_SECRET`,
   `MARKETPLACE_SEAL_KEY` ile yapılan şifreleme `Crypto` portuna; webhook imza sırları ve Redis'teki kısa ömürlü
   anahtarlar şifreli. Var olan şifreli veriler için yeniden şifreleme göçü (iki anahtarla okuma dönemi).
7. **LiteLLM ana anahtarı (B2):** ana anahtar yalnızca internete kapalı ince bir iç serviste (`litellm-admin`) ve
   ops-api'de; kasada. portal-api ona niyet çağrısı yapar ("X kurumuna sohbet anahtarı üret"); kurum ↔ takım eşlemesini,
   sabit parametreleri ve izinli işlem listesini servis zorlar; portal-api'deki zamanlanmış yönetim işleri (model,
   koruma, MCP araç tazeleme) oraya ya da ops-api'ye taşınır. TL kararı (2026-11-16, "B ile devam et").
   F0.3 bulgusu (v1.103.4 kaynağı): `allowed_routes` OSS'te uygulanır ama MCP / koruma yazımı yönetici sahipli anahtar
   ister ve böyle bir anahtar izinli `/key/generate` ile kısıtsız anahtar üretebilir; takım yöneticisi lisanslı
   (enterprise yasak). Dar anahtar ele geçirilmeye karşı korumaz.

### F2 — Kurum belirteci (tek sunucuda)
1. Keycloak belirteç değişimi (RFC 8693) yapılandırması: portal oturumundan ve müşteri anahtarından kısa ömürlü kurum
   belirteci (kurum, kullanıcı, gruplar, amaç; dakikalar).
2. İç uçlar (agent-service iç uçları, rag-service, sandbox-service, voice-service iç ucu) belirteci doğrular, kurumu
   yalnızca ondan okur; F0'daki anahtar doğrulaması belirtece geçer.
3. İsteğe bağlı yüksek güvence (ayrı karar): veritabanı kiracı bağlamını belirteç imzasını doğrulayarak kurar.

### F3 — Kümeyle: kimlik ve ağ
Kasaya giriş AppRole'den servis hesabı belirtecine / SPIFFE kimliğine geçer (dosyada sır kalmaz); servisler arası mTLS;
varsayılan ret NetworkPolicy; sırlar pod'a ESO / CSI ile (uygulama kodu değişmez); OpenBao yüksek erişilebilir.
Tek sunucuda ara adım: Docker ağlarını ayırmak (veritabanı, Redis, kasa yalnızca istemcilerinin ağında).

### F4 — Banka kurulumları ve sürekli güvence
Müşteri kasası adaptörleri (CyberArk / Conjur; ESO sağlayıcısı) ve kurulum denemesi; SIEM dışa aktarımı; ayrıcalıklı
insan erişimi (kasa üzerinden, süreli, kayıtlı; cam kır prosedürü); yıllık sızma testi, BDDK / ISO kanıt paketi.

## 7. Yetki matrisi (hedef)

| Servis | Veritabanı rolü | Kasadan okuduğu | Şifreleme hizmeti | Kurumu nereden okur |
|---|---|---|---|---|
| portal-api | `hisar_portal`: platform, studio, conversations, evaluation; connections / knowledge / inference yönetim tabloları | kendi sırları, Keycloak istemci sırrı, dar LiteLLM anahtarı | müşteri bağlantı sırları (yaz) | Keycloak oturumu; kurum belirtecini o üretir |
| ops-api | `hisar_ops` + `hisar_ops_app` | LiteLLM yönetimi, Keycloak yönetici sırrı | — | operatör oturumu (ayrı realm) |
| agent-service, runs-worker | `hisar_agent`: harness + kullandığı modüllerin tabloları (CI'da çıkarılır), DBOS | — | koşu anahtarı, mühürlü paket | kurum belirteci / müşteri anahtarı |
| rag-service | `hisar_rag`: knowledge | — | — | kurum belirteci |
| ingest-worker | `hisar_ingest`: knowledge, gömme tabloları, DBOS | gömme anahtarı | — | iş kaydındaki kurum (DBOS, veriyle aynı işlem) |
| webhook-worker | `hisar_webhook`: webhook tabloları, DBOS | — | imza sırları (çöz) | iş kaydındaki kurum |
| api-bridge | `hisar_bridge`: connections | — | müşteri REST sırları (çöz) | bağlantı belirteci |
| voice-service, voice-worker | `hisar_voice`: voice, DBOS | — | toplu iş anahtarı | kurum belirteci / müşteri anahtarı |
| voice-agent | yok | Redis bilet kullanıcısı | — | biletteki kurum belirteci |
| sandbox-service | yok | sandbox çıkış sırrı | — | kurum belirteci |
| LiteLLM | `litellm` (dinamik) | ana anahtar, Langfuse anahtarları | — | müşteri anahtarı (takım = kurum) |
| Keycloak | `keycloak` (dinamik) | istemci sırları | — | belirteç değişimini o yapar |

Giriş yöntemi: tek sunucuda servis başına AppRole; kümede servis hesabı belirteci / SPIFFE. Redis ve nesne deposu
kullanıcıları bugünkü gibi servis başına; parolaları kasada.

## 8. TL kararları

| Karar | Seçenekler (ilk satır önerilen) |
|---|---|
| Kasa | **OpenBao** (MPL-2.0) · Conjur Open Source (LGPL) · HashiCorp Vault (BSL; yönetilen hizmet satışında lisans riski) |
| Kasanın kilit açılması | Otomatik kilit açma (anahtar ayrı makinede / HSM) · elle açma (yeniden başlamada operatör) |
| İş yükü kimliği (F3) | **SPIFFE / SPIRE** (OpenShift'te Zero Trust Workload Identity Manager) · yalnızca servis hesabı belirteci |
| mTLS (F3) | Servis ağı (OpenShift Service Mesh) · SPIFFE yardımcısıyla uygulama düzeyi |
| Kurum belirteci üreticisi | **Keycloak belirteç değişimi** · kendi küçük üreticimiz |
| Müşteri kasası bağlantısı (F4) | **External Secrets Operator** · Secrets Store CSI |
| Veritabanında imza doğrulamalı kiracı bağlamı | Sonra karar (maliyet ölçülür) |

Onayla birlikte: ANAYASA §8 yığın tablosuna OpenBao satırı, §5 kuralları, §7 değişmezinin güncellenmesi ve yeni ADR.

## 9. Doğrulama

- Kurumlar arası testler: A'nın anahtarı / belirteciyle B'nin aramasına, sandbox'ına, çalışma alanına → 404.
- Rol testleri: her servis rolüyle başka modülün tablosuna → `permission denied`; uygulama testleri kendi rolüyle.
- Kasa testleri: politika dosyaları CI'da (her servis yalnızca kendi yolları); süresi dolan veritabanı kullanıcısıyla
  bağlantı yenilenir; kasa kapalıyken servis açılmaz, net hata verir.
- Şifreleme: eski anahtarla şifreli veri geçiş döneminde okunur, yeniden şifrelenir.
- e2e yalnızca TL isterse.

## Kaynaklar

- Conjur Open Source: https://cyberark.github.io/conjur · Secretless Broker: https://www.conjur.org/secretless
- OpenBao PostgreSQL dinamik kimlik bilgisi: https://openbao.org/docs/secrets/databases/postgresql/
- ESO + OpenBao (OpenShift): https://kifarunix.com/external-secrets-operator-with-openbao-on-openshift-no-sidecars/ · ESO + Conjur: https://www.cncf.io/blog/2024/09/12/enhancing-kubernetes-security-and-flexibility-with-the-cyberark-conjur-and-eso-integration/
- Zero Trust Workload Identity Manager: https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html/security_and_compliance/zero-trust-workload-identity-manager
- OAuth Transaction Tokens: https://www.ietf.org/archive/id/draft-ietf-oauth-transaction-tokens-07.txt
