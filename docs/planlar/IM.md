# IM — Gecelik güvenlik taramasında imaj açıkları: dış imajlar ve kendi imajlarımız

**Durum: sürüm 1 (2026-12-17), TL onayı bekliyor.** Dal `claude/im` (`origin/main` 97becb13). GGI K1'in ("dış
imajlar ayrı plan") karşılığı.

## Sayfa 1 — TL için

**TL'nin sözü:** "imaj planını başlat".

**Neden:** Gecelik taramanın iki imaj işi en az 30 Kasım'dan beri her gece kırmızı (17 Aralık elle koşu dahil).
Dış imajlarda 25 imajda 1055 yüksek, 36 kritik bulgu var. Kendi imajlarımızda (filigran, sandbox) tek bir Debian
paketi açığı kaldı (`shadow`, düzeltmesi 15 Aralık'ta çıktı).

**Ne değişir (bu plan):** 19 dış imaj en az iki haftalık yamaya geçer; 18'i sunucuda koşuyor, biri yalnız yerelde.
Bunlara LiteLLM, Postgres, Redis, nesne deposu, kasa ve izleme araçları dahil. Hiçbirinde ana sürüm atlaması yok;
dört izleme aracı, eski hattı artık yayın almadığı için bir küçük sürüm ilerler. Seçilen her
sürümün yayın tarihi 3 Aralık ya da öncesi. İki haftalık bir sürümde henüz bulunamayan düzeltmeler ise bitiş tarihli
istisnaya yazılır. Bu durum Go, OpenSSL, glibc ve `shadow` açıkları için geçerli. Sunucu kurulumu bakım penceresinde
yapılır.

**Kabul ölçütü:** (1) Kendi imajlarımızın gece işi yeşil olur. (2) Dış imaj işinde kalan bulgular yalnızca K1'de ayrılan
beş bileşende (altı imaj) olur. Öteki imajlar ya temiz çıkar ya da bitiş tarihli, gerekçeli istisnayla geçer. (3) Yerelde ve
sunucuda bütün servislerin sağlık kontrolü yeşil olur. Alarm kuralı testi ve sandbox denemeleri de geçer.

**Riskli alanlar:** güvenlik (tedarik zinciri; kasa, sandbox kümesi ve çıkış vekili imajlarında security bakar),
veri (Postgres, Redis, nesne deposu, kasa ve LiteLLM verisi yerinde yükseltilir; bizim göçümüz yok, yedek alınır),
dış API (LiteLLM geçidi; public-api-engineer bakar). Kiracı, yetki ve kalite veto alanı: yok.

**Kapsam dışı:** K1'deki beş bileşen. Gece taranmayan imajlar: portal, arka uç, voice-agent, model imajları.

**TL soruları:**
- **K1 — Kapsam: bu plan ne kadarını yapsın?** Öneri: **iki plan.** IM, aynı ana sürümde kalan 19 imajı ve
  istisnaları yapar. Veri göçü, anayasa metni ya da sunucu donanımı denetimi isteyen beş bileşen (altı imaj) IM2'ye kalır: Keycloak 26.8, Langfuse
  4.93 ile ClickHouse 26.8 (anayasa §8'de "ClickHouse 26.4" yazıyor), Python tabanı 3.12.16 ve GPU sürücüsüne bağlı
  dcgm-exporter. IM2, IM birleşince başlar. Gerekçe: kimlik sağlayıcı ile gözlem verisi kendi yedek ve geri dönüş
  planını istiyor. Kolay 19 imaj bu yüzden beklememeli. Bu bileşenlerin düzeltmesi kurulabilir durumda. Kural
  (ADR-079 ek 1) bu yüzden istisnaya izin vermiyor; dış imaj işi IM2 bitene kadar kırmızı kalır. Alternatif A:
  hepsi tek planda, tek bakım penceresinde (iş daha uzun sürer, anayasa eki gerekir). Alternatif B: yalnızca kritik
  bulgulu imajlar önce (11 imaj). Bu yolda yüksek bulgular kalır, ikinci bir sunucu penceresi gerekir.
- **K2 — Yerel doğrulama için onay.** Öneri: **iki onay birden.** (a) Yerelde değişen imajları indirip yığını yeni
  imajlarla kaldırmak: sağlık kontrolü, alarm testi, sandbox denemesi ve testlerin gerçek Redis / nesne deposu
  kapları için. (b) Dalı GitHub'a gönderip gece taramasını dalda elle koşturmak. Kalan bulguların kesin listesi
  ancak bu taramayla çıkar ve istisnalar bu listeye göre yazılır. Alternatif: yalnız (b). Bu durumda sağlık
  doğrulaması ilk kez sunucuda, bakım penceresinde yapılır.

**Adım → sahip:** 1, 6 test-engineer · 2, 3, 5 devops · 4 yönetici (gönderme ve tarama) · 7 LiteLLM sürüm notları:
integrations-engineer, platform-engineer, public-api-engineer, test-engineer · sunucu: TL onayıyla.
**Risk:** orta. 19 bileşen birden yükseliyor. Hepsi aynı ana sürümde, yayın notları adım 2'de okunur.

## Teknik ek — denetmen için

**Bugün (ölçüldü, 97becb13; koşu 50058682531, `gh run view 50058682531 --log-failed`):**
- `gh run list --workflow security-nightly.yml`: son 20 koşunun 20'si `failure` (2026-11-30 → 2026-12-17). `locks` ve
  `npm-audit` yeşil; `images` ve `own-images` kırmızı.
- Trivy 0.75.0, `--severity HIGH,CRITICAL --ignore-unfixed --ignorefile infra/security/trivyignore.yaml`. Dış imajlarda
  25 imajda 1055 HIGH ve 36 CRITICAL var (Trivy'nin paket × açık sayımı). Farklı açık sayısı 217.
- **Kendi imajlarımız:** `hisar-watermark:2` ve `hisar-sandbox:3` (debian 13.8) bulguları aynı: CVE-2026-150246,
  `login.defs` / `passwd`, 1:4.17.4-2 → 1:4.17.5-0+deb13u1. Kaynağı taban imaj değil, Debian paketi. DSA-6714-1
  2026-12-15'te yayımlandı (debian-security-announce msg00637), iki haftalık olduğu gün 2026-12-29.
  `APT_SNAPSHOT=20261125T120000Z` bu düzeltmeyi getirmiyor. `hisar-sandbox-browser:2` 0 bulgu veriyor; bunun nedeni
  GGI'nin 2026-12-31 bitişli istisnaları.
- **Yayın tarihi kaynağı:** Docker Hub `v2/repositories/<ad>/tags?name=` (`last_updated`, özet), GHCR / nvcr kayıt
  API'si (`HEAD /v2/.../manifests/<etiket>`), quay API'si, GitHub sürüm listesi (`gh release list`). İki hafta sınırı
  bugün − 14 = **2026-12-03**. İmaj çekilmedi.

| İmaj (compose satırı) | Profil / sunucu | H / C | Aday (yayın) | Tür | Not |
|---|---|---|---|---|---|
| `pgvector/pgvector:0.8.6-pg16` (compose.yml:61, 177) | çekirdek | 73 / 13 | `0.8.7-pg16` (11-12) | yama | perl, glibc, Go stdlib; 0.8.6 etiketi 08-13'ten beri yeniden basılmadı. `vector--0.8.6--0.8.7.sql` yalnız yorum satırı içeriyor, `ALTER EXTENSION` gerekmiyor |
| `redis:7.4.9-alpine` (:96, :445) | çekirdek, Langfuse | 10 / 0 | `7.4.12-alpine` (11-12) | yama | test fikstürü aynı satırı okur |
| `rustfs/rustfs:1.0.1` (:144) | çekirdek | 15 / 1 | `1.0.7` (11-26) | yama | brotli kritik; test fikstürü aynı satırı okur |
| `rustfs/rc:v0.1.36` (:162) | çekirdek init, ops | 15 / 0 | `v0.1.38` (11-18) | yama | 1.0 öncesi CLI (ADR-028 notu) |
| `openbao/openbao:2.7.1` (:238; `infra/openbao/verify.compose.yml:7`) | çekirdek (kasa) | 29 / 0 | `2.7.3` (11-19) | yama | docs/08:525 sürüm adı |
| `ghcr.io/berriai/litellm:v1.103.4` (:273) | çekirdek | 50 / 5 | `v1.103.11` (11-10, `d92b1ac7…`) | yama (stable/1.103.x) | v1.103.9 yayın notu: "image scans flagging brotli 1.2.0, the emSign ECC Root CA - G3" düzeltildi; v1.103.11 "No action needed to upgrade" (kendi veritabanında eksik indeksleri kurar); v1.103.8'de imza anahtarı değişti (depoda `cosign` kullanımı yok, `git grep -i cosign` boş) |
| `ubuntu/squid:6.6-24.04_edge` (:317, :849) | çekirdek, app | 6 / 0 | aynı etiket, yeni özet `d9c34c5a…` (11-18) | özet | `test_images_pinned.py:32` `CHANNEL_EXEMPT` anahtarı tam özettir |
| `traefik:v3.7.13` (:496) | app | 30 / 0 | `v3.7.20` (11-24) | yama | |
| `rancher/k3s:v1.35.5-k3s1` (:1265) | app (sandbox) | 159 / 4 | `v1.35.11-k3s1` (12-02) | yama | pion/dtls, grpc kritik |
| `prom/prometheus:v3.15.0` (:1357) | izleme | 30 / 0 | `v3.15.1` (10-21) | yama | |
| `grafana/loki:3.7.8` (:1380) | izleme | 16 / 0 | `3.7.11` (11-27) | yama | |
| `nginxinc/nginx-unprivileged:1.31.6-alpine` (:1400; gpu:50) | izleme, GPU | 32 / 1 | `1.31.7-alpine` (10-19) | yama | |
| `grafana/alloy:v1.20.1` (:1416; gpu:72) | izleme, GPU | 21 / 0 | `v1.22.0` (11-13) | küçük | 1.20 hattında 1.20.1'den sonra yayın yok |
| `prom/alertmanager:v0.34.1` (:1440) | izleme | 30 / 0 | `v0.34.2` (10-29) | yama | |
| `grafana/grafana:13.2.3` (:1472) | izleme | 227 / 1 | `13.2.7` (11-24) | yama | 13.2.8 (12-08) iki haftalık değil |
| `prometheuscommunity/postgres-exporter:v0.20.1` (:1526) | izleme | 27 / 0 | `v0.21.1` (11-18) | küçük | 0.20 hattında yeni yayın yok |
| `oliver006/redis_exporter:v1.93.0` (:1542) | izleme | 11 / 0 | `v1.99.0` (11-24) | küçük | yama hattı yok |
| `prom/node-exporter:v1.10.2` (:1557; gpu:23) | izleme, GPU | 52 / 1 | `v1.13.1` (11-19) | küçük | 1.10 hattında yeni yayın yok |
| `axllent/mailpit:v1.31.3` (:410) | yalnız `dev` | 28 / 0 | `v1.31.6` (10-15) | yama | sunucuda koşmaz |
| **IM2'ye ayrılanlar (K1)** | | | | | |
| `quay.io/keycloak/keycloak:26.7.5` (:346) | çekirdek | 19 / 2 | `26.8.2` yapısı `26.8.2-3` (11-19) | hat değişimi | 26.7 hattında 09-30'dan beri yayın yok; Keycloak açılışta kendi şemasını göçürür |
| `langfuse/langfuse(-worker):4.46.0` (:458, :477) | Langfuse | 96 / 7 | `4.93.0` (12-03) | 47 küçük sürüm | next.js, @sentry/nextjs, piscina kritik; Langfuse göçleri |
| `clickhouse/clickhouse-server:26.4.5.143-alpine` (:423) | Langfuse | 15 / 0 | `26.8.54.12-alpine` LTS (12-03) | hat değişimi | 26.4 hattında 08-06'dan beri yayın yok; ANAYASA §8 Gözlem satırı "ClickHouse 26.4" diyor (anayasa eki) |
| `python:3.12.15-slim` (:334, mcp-demo) | yalnız `dev` | 6 / 0 | `3.12.16-slim` (11-28) | yama, ortak taban | Beş Dockerfile ile aynı özet. `backend/Dockerfile` sahiplik matrisinde satırsız |
| `nvcr.io/nvidia/k8s/dcgm-exporter:4.5.2-4.8.1-ubuntu22.04` (gpu:36, `.env.gpu`) | GPU | 58 / 1 | `-ubuntu22.04` hattında yeni etiket yok; 4.7.0-4.9.0 → 4.10.0 (11-30) son eksiz | hat değişimi | sürüm sunucu GPU sürücüsüne göre seçilir (DZ3 C8) |

- **İki haftalık sürümde olamayacak düzeltmeler (beklenen kalıntı; kesin liste adım 4'te):**
  - Go stdlib: CVE-2026-97031, -97044, -97047, -97048, -97049, -97050, -97053. Düzeltmeleri Go 1.26.12 / 1.27.5'te,
    yayın 2026-12-08 (`gh api repos/golang/go/commits/go1.27.5`). Go ikilisi taşıyan 15 imajda görünüyor.
  - OpenSSL: CVE-2026-107494 ve CVE-2026-124709. Debian'da DSA-6682-1 (2026-12-04); Alpine paketi (3.5.10-r0) için
    tarih taramadan okunur.
  - glibc: CVE-2026-136270 (DSA-6693-1, 2026-12-08).
  - shadow: CVE-2026-150246 (2026-12-15).
  Bu açıkların hepsi ADR-079 ek 1'in "düzeltilmiş sürüm iki haftalık değil" durumu.

**Hazır çözüm notu (§6):**

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Dış imaj açıklarını kapatmak | üst akışın yeni yama sürümü / yeni özeti; dış imajı kendi Dockerfile'ımızla sarıp `apk` / `apt` yükseltmesi; başka imaj ailesi (distroless, Chainguard) | Üst akışın kendi sürümü, özetle (§7.14). Sarmalama dış bileşenin yayınını elle telafi eder ve iki hafta kuralını atlatır; yama (§1.1), reddedildi. Başka imaj ailesi §8 tablosunu değiştirir, bu işin kapsamı değil. |
| Adayın iki haftalık olduğunu doğrulamak | kayıt API'leri (Docker Hub, GHCR, quay, nvcr), GitHub sürümleri, `docker manifest inspect` | Kayıt API'si ve GitHub sürümleri (yukarıdaki tablo). İmaj çekmeden tarih ve özet verir. |
| Kalan bulguların kesin listesi | yerelde `trivy image` (imajı indirir), Trivy `--image-src remote` (katmanları yine indirir), dalda `workflow_dispatch` | Dalda `security-nightly.yml` (`workflow_dispatch` var). Aynı Trivy özeti ve aynı istisna dosyası kullanılır, yerelde indirme olmaz. Dalı göndermek K2 onayına bağlı. |
| İki haftalık olmayan düzeltmeler | `infra/security/trivyignore.yaml` (ADR-079 ek 1, mevcut); önem eşiğini düşürmek; imajı taramadan çıkarmak | Mevcut istisna dosyası: tek pakete daraltılmış, gerekçeli, en çok 45 günlük. Eşik ya da kapsam değişikliği ADR-079 ve docs/08'i değiştirir, reddedildi. |
| Kendi imajlarda `shadow` | `APT_SNAPSHOT`'ı bugün ileri almak; Python tabanı 3.12.16; istisna | İstisna. Kapanış GGI adım 7'nin anlık görüntüsüyle olur (≥ 20261216, 2026-12-29 sonrası). Anlık görüntüyü bugün ileri almak §7.14'ü çiğner. Python 3.12.16 (11-28) `shadow` düzeltmesini taşımaz. |
| Otomatik sürüm takibi | Renovate / Dependabot | Yığında yok (§8); TL isteğini aşar. Plana girmez. |

**Modül (§2) / sözleşme:** yok. Modül, tablo, şema, üretilen tip ve dış API sözleşmesi değişmez. LiteLLM geçidi
aynı sürüm hattında kalır.

**Etki haritası (§10, ADR-102 madde 4):** taşınan ya da adı değişen kod adı yok. Değişen, imaj sürümü ve özeti.
Tüketiciler `git grep` ile ölçüldü:
- `infra/compose.yml`, `infra/compose.gpu.yml` → bu dosyaları okuyan testler adım 2'nin hedefli koşusuna girer.
  Bunlar `backend/tests/test_{images_pinned,compose_hardening,compose_networks,compose_services,docker_firewall,egress_proxy,sandbox_compose_env,openbao_config,litellm_config,update_plan,gpu_targets,pip_audit_ignore}.py`.
- `backend/tests/fixtures/redis.py:14` ve `rustfs.py:17` imajı `compose.yml`'den okur. Bu yüzden
  `tests/core/test_objectstore.py`, `tests/modules/guard/test_redis_redirect_memory.py` ve Redis fikstürlü testler
  yeni imajla koşar (adım 3, yerelde indirme, K2).
- `infra/openbao/verify.compose.yml:7`: kasa imajının ikinci kopyası → adım 2, aynı commit.
- `backend/tests/test_images_pinned.py:32` `CHANNEL_EXEMPT` anahtarı squid'in tam özeti; sahibi test-engineer.
  Sıra ekle → dağıt → kaldır: adım 1, 2, 6.
- Belge: `docs/08-dagitim.md:525` (OpenBao "2.7.1") ve `docs/05-litellm-gateway.md:42` (v1.103.4 bilinen sınırı)
  → adım 2, devops. LiteLLM sürüm adını yazan öteki satırlar adım 7'de:
  - `backend/modules/connections/adapters/litellm_mcp.py:51`
  - `backend/tests/modules/connections/test_litellm_mcp.py:45`
  - `docs/02-veri-modeli.md:1534`
  - `backend/modules/inference/adapters/litellm_audio.py:4`
  - `docs/03-api-sozlesmesi.md:1870`
  - `backend/tests/live/test_mcp_server_idempotent_live.py:1`
- `infra/security/trivyignore.yaml` → `backend/tests/test_pip_audit_ignore.py` (adım 5).
- Dağıtım: `infra/host/affected.py:27, 36, 37`. `compose.yml` değişince uygulama, izleme ve Langfuse yeniden kurulur;
  çekirdek `make up` her güncellemede koşar.
- Değişmeyenler:
  - `docs/adr/README.md` ve `docs/guvenlik/2026-10-tarama.md` (tarihçe).
  - `.claude/agents/devops.md:49` (Prometheus pini örnek metin; `.claude` TL konusu).
  - `frontend/Dockerfile:21` (nginx 1.31.6 başka özetle; portal imajı gece taranmıyor, kapsam dışı).
  - `backend/tests/fixtures/db.py:42` hareketli `pgvector/pgvector:pg16` kullanıyor; bu yalnız gözlem olarak TL'ye
    raporlanır.

**Adımlar (sıra zorunlu; 6 ile 7 aynı aşamada paralel, dosyaları ayrı):**
1. **test-engineer** — `backend/tests/test_images_pinned.py`: `CHANNEL_EXEMPT`'e yeni squid özeti aynı gerekçeyle
   eklenir, eski satır kalır. Test: `uv run pytest -q tests/test_images_pinned.py`.
2. **devops** — `infra/compose.yml`, `infra/compose.gpu.yml`, `infra/openbao/verify.compose.yml`, `docs/08-dagitim.md`,
   `docs/05-litellm-gateway.md`.
   - Tablodaki 19 imaj adayına geçilir (etiket ve özet birlikte). IM2 satırlarına dokunulmaz.
   - Güncel günde aday yeniden ölçülür. Daha yeni ama yine ≤ bugün − 14 bir yama varsa o seçilir ve sapma olarak
     rapora yazılır.
   - Her imajda aradaki sürümlerin yayın notları okunur. Kırıcı değişiklik ve yapılandırma etkisi commit iletisine
     yazılır (§7.14).
   - Yapılandırma değişikliği gerekirse (ör. Alloy, Traefik, Prometheus kural sözdizimi) durulur, yönetici TL'ye
     sorar (tetik).
   - LiteLLM'in iki bilinen davranışı (MCP kaydında 400, TTS akışsız) için v1.103.5–11 notları okunur. Değişiklik
     yoksa docs/05 satırı yeni sürümle güncellenir; varsa tetik.
   - Test: etki haritasındaki compose testleri, `docker compose --env-file .env.example ... config --quiet` (indirme
     yok), `cd backend && uv run ruff check --config pyproject.toml ../infra`.
3. **devops (K2 (a) onayıyla)** — yerel doğrulama; commit yok.
   - Değişen imajlar indirilir. Ardından `make up`, `make up-app`, `make up-mon`, `make up-obs` koşulur ve bütün
     servislerin `docker compose ps` durumu `healthy` olmalı.
   - `make alarm-test` (promtool), `make sandbox-check` (k3s) ve `make backup-verify` (pgvector) koşulur.
   - Fikstür testleri yeni Redis / RustFS imajıyla koşulur.
   - Çıkış kodları ve özet satırları rapora yazılır.
4. **yönetici (K2 (b) onayıyla)** — dal `origin`'e gönderilir ve `gh workflow run security-nightly.yml --ref claude/im`
   koşulur. İki imaj işinin kalan bulgu listesi imaj, açık, paket, düzeltilmiş sürüm ve yayın tarihiyle rapora
   çıkarılır.
5. **devops** — `infra/security/trivyignore.yaml`, adım 4'ün listesine göre.
   - Satır yalnızca iki durumda girer: düzeltilmiş sürüm iki haftalık değil, ya da yukarı akış imajı henüz yok.
   - Her satırda `id`, en dar `purls` / `paths`, `statement` (neden, hangi sürümle kapanacağı) ve `expired_at` (en
     çok 45 gün) bulunur.
   - Kendi imajlar için `shadow` satırı girer; kapanışı GGI adım 7.
   - `hisar-sandbox`, `rancher/k3s` ve `openbao` satırları security danışmasıyla girer.
   - IM2 imajlarına satır yazılmaz (düzeltmeleri kurulabilir). Daraltılamayan satır çıkarsa durulur, TL'ye sorulur.
   - Test: `uv run pytest -q tests/test_pip_audit_ignore.py`. Ardından dalda `workflow_dispatch` yeniden koşulur:
     kendi imaj işi yeşil olmalı, dış imaj işinde bulgu yalnız IM2 imajlarında kalmalı.
6. **test-engineer** — `backend/tests/test_images_pinned.py`: eski squid satırı silinir. Test: aynı dosya.
7. **LiteLLM sürüm adı (yalnız metin, davranış aynı; adım 2'de notlar değişiklik göstermediyse):**
   a. integrations-engineer — `litellm_mcp.py:51`, `test_litellm_mcp.py:45`, `docs/02-veri-modeli.md:1534`.
      Test: `tests/modules/connections`.
   b. platform-engineer — `litellm_audio.py:4`. Test: `tests/modules/inference`.
   c. public-api-engineer — `docs/03-api-sozlesmesi.md:1870` (dış API bölümü, metin).
   d. test-engineer — `tests/live/test_mcp_server_idempotent_live.py:1` (docstring; canlı test yalnızca TL isterse).

**Doğrulama ve dağıtım:**
- Teslimden önce tek tam koşu: `backend-gates` kapı komutları ve iki ruff, çıkış kodlarıyla. E2E yok.
- Push TL isteyince yapılır. Ardından CI yeşil olmalı ve birleştirme yapılır.
- **Sunucu (TL onayıyla):** önce `preflight.sh`, sonra `update.sh --maintenance`. Bakım penceresi gerekçesi: çekirdek
  imajlar değişiyor (Postgres, Redis, kasa, nesne deposu, LiteLLM), bu servisler yeniden başlar. Yedek, update.sh
  adımında alınır. İmajları compose kendisi çeker. Elle `git pull` yapılmaz.
- Sunucudaki sağlık kontrolü: `docker compose ps` her serviste `healthy` göstermeli ve `make gpu-check` (LiteLLM
  üzerinden) geçmeli.
- GPU sunucusunda (node-exporter, nginx, alloy) `make gpu-up` TL onayıyla.
- Birleştirmeden sonra `main`'deki ilk gecelik koşu kabul ölçütü 1–2'nin kanıtıdır.

**Tetik ve risk:**
- Tetik: yapılandırma değişikliği gereken sürüm, IM2 dışında hat değişimi, daraltılamayan istisna ya da sağlık
  kontrolünde kırmızı → iş durur, TL'ye seçenek götürülür.
- Risk, süre: GGI'nin 2026-12-31 bitişli satırları (glibc, OpenSSL, tarayıcı imajı) 12-30 sonunda düşer. GGI adım
  7'nin 12-29–12-30 arasında anlık görüntü ≥ 20261216 ile koşması hem bu satırları hem IM'nin `shadow` satırını
  kapatır. Bu GGI'nin işi; teslimde TL'ye hatırlatılır.
- Risk, gürültü: Go ve OpenSSL'in her yeni açığı en az iki hafta istisna ister. İstisna dosyası bir çeyrek boyunca
  boşalmazsa ADR-079 ek 1'in geri dönüş koşulu işler (TL'ye yeniden sorulur).

**İzleme:**

| İstek | Madde |
|---|---|
| "imaj planını başlat" (GGI K1: dış imajlar ayrı plan) | Bu plan |
| İmaj başına düzeltme yolu, iki hafta kuralı, yayın tarihi | Bugün › imaj tablosu, adım 2 |
| Ana sürüm / hat değişimi ve düzeltmesiz açıklar ayrı | Tablo › IM2 satırları; beklenen kalıntı; adım 5 |
| Kapsam önerisi (tek iş / önce kritik) | K1 |
| Sunucu dağıtımı, bakım penceresi | Doğrulama ve dağıtım |
| Sahipler | Adım → sahip; adımlar |
| Yerel imaj indirme onayı | K2, adım 3–4 |
| Kabul: iki imaj işi ve sağlık | Sayfa 1 kabul ölçütü, adım 3, 5 |
| Etki haritası, test planı, §6 notu | Teknik ek ilgili bölümler |
