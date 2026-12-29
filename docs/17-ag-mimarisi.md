# Hisar ağ mimarisi ve erişim gereksinimleri

Ağ ekibi için: hangi sunucu ne iş yapar, kim nereye hangi portla erişir, dışarıya ne açılır, ne kapalı kalır.
Kapsam üretim; yazılım ayrıntısı yok. Sunucu tarafındaki geçiş adımları: `docs/16-production-cutoveri.md`,
genel dağıtım: `docs/08-dagitim.md`.

**Ölçüm:** Bölüm 5'teki portlar ve bölüm 4'teki "gözlenen" sütunu 2026-10-09'da iki sunucuda `ss` ve `tcpdump` ile
ölçüldü. "Koddan" işaretli satırlar yapılandırmadan çıkarılmıştır; gerçekleştiğinde ölçülerek doğrulanmalı.

## 1. Hisar nedir (ağ açısından)

Kurumların kendi dokümanlarıyla çalışan yapay zekâ asistanları; modeller ve veriler kendi veri merkezimizde.
Kullanıcılar web portalından, kurumların uygulamaları API'den, kurumların web siteleri gömülü pencereden gelir.
Bütün istekler uygulama sunucusundaki tek ters vekilden (Traefik) girer; modeller ayrı bir GPU sunucusunda çalışır
ve yalnızca uygulama sunucusundan çağrılır.

## 2. Sunucular

| Sunucu | IP | Rol | İşletim sistemi | Kaynak |
|---|---|---|---|---|
| Uygulama sunucusu (`yzapp`) | 172.16.225.10/24 | Web arayüzü, API, giriş (kimlik), veritabanı, dosya deposu, izleme | Ubuntu 24.04 (VMware sanal) | 16 çekirdek, 31 GB RAM, 500 GB SSD |
| GPU sunucusu (`yzgpu`) | 172.16.225.20/24 | Yapay zekâ modelleri (4 model) | Ubuntu 22.04 | NVIDIA H200 (141 GB), 31 GB RAM, 1 TB + 200 GB SSD |

İki sunucu aynı VLAN'da (172.16.225.0/24, ağ geçidi 172.16.225.1). Bütün servisler Docker konteyneri.
Konteynerlerin kendi iç ağları (172.17–172.30.x) yalnızca sunucu içindedir; ağ ekibini ilgilendirmez.

## 3. İnternete açılacak adresler

| Ad | Ne | Kim kullanır |
|---|---|---|
| `hisarportal.bulutpark.cloud` | Web portalı | Kurum çalışanları (tarayıcı) |
| `hisarapi.bulutpark.cloud` | OpenAI uyumlu API (`/v1/…`), Agent Protocol (`/agent/threads…`, H20) + web sitelerine gömülen asistan penceresi + görev olay tetiği (`/v1/tasks/…/trigger`, OT O2; imzalı ya da gizli adresli, portal-api'ye) | Kurumların uygulamaları, web siteleri ve dış sistemlerin webhook'ları (Jira vb.) |
| `hisargiris.bulutpark.cloud` | Giriş sayfaları (Keycloak) | Portal ve konsol kullanıcıları, giriş sırasında |
| `hisarops.bulutpark.cloud` | Operatör konsolu (VPN'siz; parola + doğrulama kodu zorunlu) | Platform operatörleri |

Dördü de WAF / yük dengeleyicinin tek genel IP'sine çözülür; uygulama sunucusundaki Traefik istekleri ada göre
ayırır. `hisargiris` ve `hisarops` adları öneri, onay bekliyor.

## 4. Trafik akışları

### 4.1 Gelen (izin verilecekler)

| # | Kaynak | Hedef | Port / protokol | Amaç | Durum (2026-10-09) |
|---|---|---|---|---|---|
| G1 | İnternet | WAF/LB genel IP | 443/TCP | Portal, API, giriş, konsol (HTTPS) | Henüz yok |
| G2 | İnternet | WAF/LB genel IP | 80/TCP | Yalnızca 443'e yönlendirme + Let's Encrypt doğrulaması | Henüz yok |
| G3 | WAF/LB iç IP'leri | 172.16.225.10 | 443/TCP, 80/TCP | Uygulama sunucusunun tek girişi (Traefik) | Traefik bugün yalnızca 127.0.0.1:8088'de — ağdan erişilemiyor |
| G4 | 172.16.225.10 | 172.16.225.20 | 8001, 8003, 8004, 8005, 8008/TCP (HTTP) | Model istekleri | Çalışıyor; 8001 ve 8005 beklemede (Q4: dinleyen servis yok, kural kalır), 8008 Qwen4 |
| G5 | 172.16.225.10 | 172.16.225.20 | 9100, 9400/TCP (HTTP) | GPU sunucusu ve GPU kartı metrikleri (Prometheus kazıması) | Çalışıyor |
| G6 | 172.16.225.20 | 172.16.225.10 | 3100/TCP (HTTP) | GPU sunucusunun logları (Loki) | **Çalışmıyor**: Loki bugün 127.0.0.1'de |
| G7 | Yönetim ağı / VPN | 172.16.225.10, .20 | 22/TCP (SSH) | Yönetim; yönetim araçlarına SSH tüneliyle erişim | Açık (0.0.0.0) — kaynak daraltılmalı |

Bunların dışında hiçbir gelen bağlantıya gerek yok. GPU sunucusuna uygulama sunucusu ve yönetim SSH'si dışında
kimse erişmemeli.

### 4.2 Giden

**Ölçüm:** İki sunucu da 15 dakikalık boşta gözlemde dışarıya hiç TCP bağlantısı açmadı ve hiç DNS sorgusu
yapmadı. Model geçidi (LiteLLM) yeniden başlatılırken de dışarıya ad sorgusu yapılmadı (açılışta dış bağlantı yok).
Aşağıdaki çıkışların hepsi olaya bağlıdır (biri giriş yaptığında, sertifika yenilendiğinde, bakımda).

| # | Kaynak | Hedef | Port / protokol | Amaç | Ne zaman | Kaynak bilgi |
|---|---|---|---|---|---|---|
| Ç1 | 172.16.225.10 | Kurum SMTP sunucusu | 587 (STARTTLS) ya da 465 (SSL)/TCP | Davet, onay, şifre sıfırlama, alarm e-postaları | Olay başına | Koddan |
| Ç2 | 172.16.225.10 | Let's Encrypt (`acme-v02.api.letsencrypt.org`) | 443/TCP | Sertifika alma / yenileme | ~60 günde bir | Koddan |
| Ç3 | 172.16.225.10 | Onaylı harici araç sunucuları (MCP) ve REST API'ler | 443/TCP | Kurumların bağladığı sistemler; yalnızca sunucu içindeki vekil (squid) üzerinden, onaylı adreslere. REST API'ler api-bridge'den aynı vekille (ADR-051) | Kullanıldıkça | Koddan |
| Ç4 | İki sunucu | GitHub, Docker imaj depoları (docker.io, ghcr.io, quay.io, registry.access.redhat.com), PyPI, npm | 443/TCP | Güncelleme ve kurulum | Bakım sırasında | Ölçüldü (deneme bağlantısı) |
| Ç5 | 172.16.225.20 | `huggingface.co` ve CDN'i | 443/TCP | Model indirme | Yalnızca model kurulumunda | Koddan; modeller çalışırken çevrimdışı (`HF_HUB_OFFLINE`) |
| Ç6 | İki sunucu | Kurum DNS, NTP | 53/UDP+TCP, 123/UDP | Ad çözümleme, saat | Sürekli | Ölçüldü (NTP eşitli) |
| Ç7 | 172.16.225.10 | Yedek hedefi (karar bekliyor) | — | Şifreli yedeğin sunucu dışına kopyası | Günlük | Karar bekliyor |
| Ç8 | 172.16.225.10 | Kurumların webhook adresleri | 443/TCP | Çalıştırma API'si bildirimleri (ADR-048); yalnızca sunucu içindeki ayrı vekil (webhook-egress, squid) üzerinden, iç / özel adresler reddedilir | Çalıştırma durumu değiştikçe | Koddan |
| Ç9 | 172.16.225.10 | Kurumların sandbox izin listesindeki alan adları | 443/TCP | Kod çalıştırma ve web tarayıcısında internet erişimi (ADR-053, ADR-078); yalnızca sunucu içindeki ayrı vekil (sandbox-egress) üzerinden, iç / özel adresler reddedilir | Kod çalıştıkça | Koddan |

Telemetri / dışarıya kullanım bildirimi kapalı: Langfuse, Grafana, Traefik, vLLM.

GPU sunucusunda model konteynerleri sunucu dışına yeni bağlantı açamaz; sunucunun kendisine erişim ufw INPUT
kurallarına bağlı. `hisar-models` köprüsünden dışarı yeni bağlantı sunucu içinde düşürülür (`make gpu-firewall`, VS)
ve dış ad çözümü kapalıdır. Gelen model istekleri (G4) ve yanıtları etkilenmez. Ç5 yalnızca sunucunun kendisi içindir
(model indirme, bakımda).

### 4.3 Sandbox (ADR-042)

Kod çalıştırma sandbox kümesinde (k3s + agent-sandbox, M1). Sandbox pod'ları varsayılan olarak **ağsızdır**
(NetworkPolicy: çıkış yok, giriş yalnızca sandbox-service'ten): ne iç servislere (Postgres, Redis, LiteLLM) ne
internete erişir. Kurum izin listesi tanımlarsa (ADR-053) ağlı oturumun tek çıkışı kümedeki `sandbox-egress`
vekilidir ve yalnızca listedeki alan adlarına 443/TCP açar (iç / özel adresler reddedilir, sandbox'ta DNS yok) — ağ
ekibi için Ç9. Küme dışarıya port açmaz: API yalnızca 127.0.0.1, sandbox-service yalnızca uygulama sunucusundaki iç
`sandboxk8s` Docker ağında (NodePort 30840).

## 5. Sunucularda dinleyen portlar (ölçüm, 2026-10-09)

### 5.1 Uygulama sunucusu (172.16.225.10)

| Port | Bileşen | Bağlı adres (bugün) | Üretim hedefi |
|---|---|---|---|
| 22/TCP | SSH | 0.0.0.0, [::] | Yalnızca yönetim ağı / VPN'den |
| 8088/TCP | Traefik (ters vekil) — portal, API, giriş, konsol | 127.0.0.1 | 80 + 443, 172.16.225.10, yalnızca WAF/LB'den |
| 3100/TCP | Loki (log) | 127.0.0.1 | 172.16.225.10, yalnızca GPU sunucusundan |
| 8180/TCP | Keycloak yönetim konsolu | 127.0.0.1 | Aynı kalır (yalnızca SSH tüneli) |
| 4000/TCP | LiteLLM (model geçidi yönetimi) | 127.0.0.1 | Aynı kalır |
| 5432/TCP | PostgreSQL | 127.0.0.1 | Aynı kalır |
| 6379/TCP | Redis | 127.0.0.1 | Aynı kalır |
| 9000/TCP | Dosya deposu (RustFS, S3 uyumlu) | 127.0.0.1 | Aynı kalır |
| 3000/TCP | Langfuse (yapay zekâ izleri) | 127.0.0.1 | Aynı kalır |
| 3001/TCP | Grafana | 127.0.0.1 | Aynı kalır |
| 9090, 9093, 12345/TCP | Prometheus, Alertmanager, Alloy | 127.0.0.1 | Aynı kalır |
| 1025, 8025/TCP | Mailpit (test e-posta kutusu) | 127.0.0.1 | Üretimde kapanır |
| 53/UDP+TCP | Yerel DNS çözücü (systemd-resolved) | 127.0.0.53, 127.0.0.54 | Aynı kalır |

Bugün ağdan erişilebilen tek port 22. Beklenmeyen bir servis yok.

### 5.2 GPU sunucusu (172.16.225.20)

| Port | Bileşen | Bağlı adres (bugün) | Üretim hedefi |
|---|---|---|---|
| 22/TCP | SSH | 0.0.0.0, [::] | Yalnızca yönetim ağı / VPN'den |
| 8001/TCP | Qwen 3.8 27B — beklemede (Q4: dinleyen servis yok) | 172.16.225.20 | Yalnızca 172.16.225.10'dan |
| 8003/TCP | Gömme modeli (bge-m3) | 172.16.225.20 | Yalnızca 172.16.225.10'dan |
| 8004/TCP | Sıralama modeli (reranker) | 172.16.225.20 | Yalnızca 172.16.225.10'dan |
| 8005/TCP | Koruma modeli (guard) — beklemede (Q4: dinleyen servis yok) | 172.16.225.20 | Yalnızca 172.16.225.10'dan |
| 8008/TCP | Ana model (Qwen4 35B-A3B, Q4 denemesi) | 172.16.225.20 | Yalnızca 172.16.225.10'dan (`make gpu-firewall`, `gpu-up`'tan önce) |
| 9100/TCP | Sunucu metrikleri (node-exporter) | 172.16.225.20 | Yalnızca 172.16.225.10'dan |
| 9400/TCP | GPU metrikleri (dcgm-exporter) | 172.16.225.20 | Yalnızca 172.16.225.10'dan |
| 53/UDP+TCP | Yerel DNS çözücü | 127.0.0.53 | Aynı kalır |

**Risk:** Model portlarında kimlik doğrulama yok ve bugün VLAN'daki herkese açık. Daraltma ağ katmanında
(VLAN ACL / güvenlik duvarı) yapılmalı. Beklenmeyen bir servis yok.

**Docker notu:** Docker konteyner portlarının kuralını işletim sistemi güvenlik duvarından (ufw) önce ekler;
sunucudaki ufw bu portları korumaz. Sunucu içi kısıt ancak Docker'ın `DOCKER-USER` zincirine yazılarak yapılır;
asıl koruma ağ katmanında olmalı.

## 6. WAF / yük dengeleyici gereksinimleri

- **TLS:** Sertifika Let's Encrypt'ten; uygulama sunucusundaki Traefik alır ve yeniler. WAF TLS'i sonlandıracaksa
  dış sertifika WAF'ta olur, WAF → sunucu bağlantısı yine HTTPS (443) olmalı.
- **Let's Encrypt doğrulaması:** 80'de `/.well-known/acme-challenge/` istekleri değiştirilmeden sunucuya geçmeli.
- **İstemcinin gerçek IP'si:** L7 ise `X-Forwarded-For`, L4 geçişse PROXY protokolü. WAF'ın sunucuya bağlandığı
  iç IP'ler bize bildirilmeli; yalnızca onlardan gelen başlığa güvenilir. Hız sınırları buna dayanır.
- **Akışlı cevaplar:** Asistan cevapları yazıldıkça gelir (Server-Sent Events, `text/event-stream`). WAF bu
  cevapları tamponlamamalı ve sıkıştırmamalı.
- **Zaman aşımı:** Okuma / boşta zaman aşımı (iki veri arasındaki süre) en az 300 sn; cevabın toplam süresine sınır
  konmamalı. Kod çalıştıran uzun koşu varsayılan ayarlarla 2.910 sn'ye kadar sürebilir. Portal sohbeti veri yokken
  15 sn'de bir yorum satırı yollar; API'de akışsız istek ve `/v1/runs` akışı bir kod çağrısında yaklaşık 4 dakika
  sessiz kalabilir.
- **İstek boyutu:** Doküman yükleme en çok 50 MB; gövde sınırı en az 55 MB.
- **Yöntemler ve başlıklar:** GET, POST, PUT, PATCH, DELETE; `Authorization` ve çerezler değiştirilmeden geçmeli.
- **Önbellek:** `/api`, `/v1` ve giriş sayfaları önbelleğe alınmamalı.
- **Gömülü pencere:** `hisarapi` altındaki pencere kurumların sitelerinde iframe'de açılır; WAF çerçeve engeli
  (`X-Frame-Options`) eklememeli.
- **İmza kuralları:** İstek gövdeleri uzun doğal dil metni ve doküman içerir; SQL/XSS imzalarında yanlış pozitif
  olabilir. İlk hafta izleme kipinde çalıştırılması önerilir.

## 7. DNS

Dört A kaydı → WAF/LB genel IP'si: `hisarportal`, `hisarapi`, `hisargiris`, `hisarops` (`.bulutpark.cloud`).
Kurumsal giriş (SSO) kullanan müşteriler kendi alanlarına `_hisar-sso.<alan>` TXT kaydı ekler; bizim DNS'imizi
etkilemez.

## 8. Güvenlik notları

- **Operatör konsolu internete açık.** Ayrı kimlik alanı, parola + doğrulama kodu (TOTP) zorunlu, 5 hatalı
  denemede hesap kilidi, başarısız girişlerde alarm. İstenirse WAF'ta coğrafi / IP kısıtı eklenebilir.
- **Giriş sunucusu (`hisargiris`):** yönetim konsolu (`/admin`) dışarıya kapalı; yalnızca giriş sayfaları açık.
- **API (`hisarapi`):** yalnızca `/v1` uçları ve gömülü pencere açık; model geçidinin yönetim arayüzü kapalı.
- **Yönetim araçları** (Grafana, Keycloak yönetimi, LiteLLM, Langfuse) yalnızca sunucu içinde; erişim SSH tüneliyle.
- **Harici araç bağlantıları (MCP):** sunucu içindeki vekil üzerinden ve yalnızca onaylı adreslere.

## 9. Ağ ekibine açık sorular

1. WAF TLS'i sonlandıracak mı (L7) yoksa geçiş mi (L4)? WAF'ın uygulama sunucusuna bağlandığı iç IP'ler?
2. Genel IP ve DNS kayıtlarını kim açacak?
3. Kurum SMTP sunucusu, port ve gönderici adresi?
4. Yedeğin sunucu dışı kopyası nereye (NFS, nesne deposu, başka sunucu)?
5. VLAN içinde GPU portlarını (8001, 8003–8005, 9100, 9400) yalnızca 172.16.225.10'a daraltan ACL mümkün mü?
6. SSH ve yönetim tüneli hangi VPN / yönetim ağından olacak (22'nin kaynağı)?
7. Sunucuların dışarı çıkışı bugün serbest mi? Değilse Ç1–Ç6'nın izin listesine alınması. (GPU model konteynerleri
   için sunucu içinde kapalı (VS); ağ katmanı sorusu sürer.)
