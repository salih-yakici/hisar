---
name: kurulum
description: Altyapı kurulumu, compose dosyaları, ortam taşıma, servis ekleme/kaldırma işlerinde kullan. Yerel kurulum, sunucuya geçiş ve temizlik akışlarını içerir.
---

# Kurulum ve ortam yönetimi

Tüm altyapı `infra/` altında, Docker Compose ile. Hiçbir servis elle `docker run`
ile başlatılmaz — her şey dosyada olsun ki tek komutla kurulabilsin ve kaldırılabilsin.

## Dosya düzeni

```
infra/
├── compose.yml              Sanal sunucu: çekirdek + profiller
├── models.toml              Model adları ve modeller — TEK kaynak (ADR-026)
├── compose.gpu.yml          GPU sunucusu: izleme
├── compose.gpu.models.yml   GPU sunucusu: vLLM servisleri (models.toml'dan üretilir)
├── .env.example             Tüm değişkenler, sırlar yer tutucu
├── Makefile                 Komutlar
├── observability/           İzleme (ADR-016): prometheus/ (kurallar + promtool testleri),
│                            loki/, alloy/, alertmanager/, grafana/ (veri kaynakları, panolar)
├── litellm/
│   ├── config.ollama.yaml   Yerel (Ollama)
│   └── config.vllm.yaml     Sunucu (vLLM)
└── postgres/init/           İlk açılışta koşan SQL
```

İki compose dosyası ASLA aynı makinede birlikte çalışmaz. GPU sunucusunda yalnızca
`compose.gpu.yml`, sanal sunucuda yalnızca `compose.yml`.

## Profiller

| Profil | İçerik | Ne zaman |
|---|---|---|
| (varsayılan) | postgres, redis (ACL), objectstore (RustFS, + objectstore-init), litellm, keycloak | Her zaman |
| `dev` | mailpit | Yalnızca yerel; `.env` içinde `COMPOSE_PROFILES=dev` |
| `app` | traefik, portal, portal-api, ops-api, agent-service, rag-service, ingest-worker | Uygulama konteynerleri (1.2c, 1.3); ops-api operatör konsolu (`ops.localhost`, ADR-029) — `make up-app` / `make down-app` |
| `observability` | langfuse, langfuse-worker, redis-langfuse, clickhouse | Yapay zekâ izleri (ADR-005) |
| `monitoring` | prometheus, loki, alloy, docker-api (salt okuma soket vekili), alertmanager, grafana, postgres-exporter, redis-exporter | Metrik, log, alarm (ADR-016) — `make up-mon` |

```bash
make up          # yalnızca çekirdek
make up-all      # hepsi
```

Profil dışı bırakılan servis hiç başlatılmaz; RAM ve başlangıç süresi harcamaz.
Langfuse ClickHouse + Redis + S3 bagajıyla geldiği için varsayılanda kapalı.

## Yerel kurulum

```bash
cd infra
make init                  # .env oluşturur (sırlar rastgele, izin 600), imajları çeker
# alan adı, SMTP, GPU değerlerini gözden geçir; 'degistir' kalırsa make up durur (check-env)
make up
make migrate
# demo kurumu: docs/04 › Yerel demo kurumu (kayıt → make tenant-approve → make eval-setup)
```

Modeller konteyner dışında, host'ta Ollama ile:
```bash
ollama pull qwen2.5:14b && ollama pull qwen2.5:7b && ollama pull bge-m3
```

Doğrulama: `curl localhost:4000/v1/models` üç model döndürmeli.

## Sunucuya geçiş

Tek değişken: `.env` içinde `MODEL_BACKEND=ollama` → `vllm`.

LiteLLM komutu `config.${MODEL_BACKEND}.yaml` dosyasını yükler. Uygulama kodunda
hiçbir değişiklik yok — takma adlar (`strong`, `medium`, `embedding`) aynı kalır.

GPU sunucusunda `compose.gpu.yml` çalışır: ağırlıklar `/data/models`'a elle indirilir, `.env.gpu`
hazırlanır, `make gpu-up`. Adım adım: `docs/08-dagitim.md` › GPU sunucusu (ADR-026).

**Donanım tek H200 (141 GB).** Bunun üç sonucu var:

1. `--tensor-parallel-size` kullanılmaz (TP=1)
2. Tek büyük model: `medium` ve `judge` takma adları `strong` ile aynı arka uca bağlanır
3. Bellek payları birlikte hesaplanır: LLM 0,70 + embedding 0,04 + reranker 0,04 + guard 0,13 = 0,91;
   kalan parçalanma payıdır. İlk kurulumda `make gpu-ps` ile ölçülüp güncellenir

vLLM payı TOPLAM bellekten alır, kalandan değil. Bu en sık yapılan hata:
ikinci örneğe 0,90 verip birincinin belleğini ezmek.

Model adları her katmanda `hisar-` önekli (`hisar-qwen3.8-27b`); tek kaynak `infra/models.toml` (önek, rol → model,
port, pay). `make models` LiteLLM model listesini ve `compose.gpu.models.yml`'i üretir; `make models-sync` kurum
takımlarının model iznini günceller. Üretilen dosyalar elle düzenlenmez (test denetler).

İkinci GPU geldiğinde `compose.gpu.yml`'e `vllm-medium` servisi eklenir ve
`litellm/config.vllm.yaml` içinde `medium` takma adının `api_base` değeri
değiştirilir. Uygulama kodunda hiçbir değişiklik olmaz.

## Ortam taşıma

Taşınabilirliği sağlayan dört kural:

1. **Host yolu yok.** Tüm kalıcı veri adlandırılmış volume'da. İstisnalar:
   `compose.gpu.yml` içindeki `/data/models` — model ağırlıkları zaten makineye ait;
   Alloy'un **salt okunur** sistem bağlamaları (Docker/containerd soketi, `/sys`,
   `/var/lib/docker`, yerelde Ollama log dizini) — veri değil, toplama kaynağı (ADR-016).
2. **Sır dosyada değil ortamda.** `.env` commit edilmez; `.env.example` edilir.
3. **Port yalnızca `127.0.0.1`'e bağlı.** Dışarı açılması gerekiyorsa ters proxy
   üzerinden. Compose dosyasını değiştirmeden ortam değişir.
4. **`COMPOSE_PROJECT_NAME` ile isim alanı.** Volume ve ağ adları çakışmaz,
   aynı makinede iki kopya çalışabilir.

Yeni ortama taşıma:
```bash
git clone <repo> && cd infra
make init                  # .env + rastgele sırlar (env_secrets.py), izin 600
make up && make migrate
```

Veri de taşınacaksa: `make backup` ile dump al, yeni ortamda geri yükle.

## Kaldırma

```bash
make down      # durdur, VERİ KORUNUR
make clean     # durdur + volume sil, VERİ GİDER
make nuke      # clean + yerel imajları sil
```

`make clean` geri alınamaz. Önce `make backup` çalıştır, `make backup-verify` ile geri yüklenebildiğini gör
(docs/08 › Yedekleme: Postgres + nesne deposu, şifreleme, zamanlama, canlıya geri yükleme adımları).

## Postgres rolleri (ADR-010, security Z5)

| Rol | Veritabanı | Kim |
|---|---|---|
| `hisar` (süper kullanıcı) | hepsi | yalnızca init ve bakım; hiçbir servis bununla bağlanmaz |
| `hisar_owner` / `hisar_app` | `hisar` | göçler / uygulama |
| `hisar_ops` | `hisar` (`tenant_directory`, `tenant_ops_stats()`) | operatör aracı (`make tenant-*`) ve ops-api |
| `hisar_ro` | `hisar` (tüm tablolar) | yalnızca kişisel hata ayıklama; servis kullanmaz |
| `kc_user` | `keycloak` | Keycloak |
| `litellm_user` | `litellm` | LiteLLM |
| `langfuse_user` | `langfuse` | Langfuse |
| `hisar_monitor` | `postgres` (yalnızca `pg_monitor` istatistikleri; `hisar`'a CONNECT yok) | postgres-exporter (ADR-016) |

Servis rolleri süper kullanıcı değil, yalnızca kendi veritabanına bağlanabilir;
`hisar` veritabanına `CONNECT` yalnızca `hisar_*` rollerinde. Var olan kurulumda
`make db-service-roles` (idempotent, sahipliği devreder, veri kaybı yok);
temiz kurulumda `postgres/init/02-service-roles.sh` otomatik.

## Nesne deposu kullanıcıları (security Z7) — RustFS (ADR-028)

Root kimliği (`OBJECTSTORE_ROOT_*`) yalnızca `objectstore-init` ve yedek içindir. Servisler
kovaya kısıtlı kullanıcıyla bağlanır; politika dosyaları `infra/objectstore/`:

| Kullanıcı | Bucket | Politika |
|---|---|---|
| `langfuse` | `langfuse` | `langfuse-policy.json` |
| `portal-docs` | `documents` | `documents-portal-policy.json` — yaz/sil (okuyamaz) |
| `ingest` | `documents` | `documents-ingest-policy.json` — oku/sil (yazamaz) |

`objectstore-init` (`rc admin`, RustFS CLI) idempotent: kova, kullanıcı (parola dahil) ve politika yeniden çalıştırmada güncellenir. Python istemcisi aiobotocore (`hisar_core/objectstore.py`).

## Redis kullanıcıları (security Z6)

Platform Redis'inde varsayılan kullanıcı kapalı. Her servisin kendi ACL kullanıcısı
var, yalnızca kendi anahtar önekleri ve gereken komut sınıfları:

| Kullanıcı | Anahtarlar | Kim |
|---|---|---|
| `portal` | `sess:*` `login:*` `rl:*` `chatkey:*` `embedsess:*` — yalnızca kullandığı komutlar (açık liste, Y10) | portal-api |
| `health` | — (yalnızca PING) | sağlık kontrolü |
| `agent` | `gate:*` (kiracı kapısı; kuyruk DBOS'ta) | agent-service, runs-worker |
| `monitor` | — (INFO, CONFIG GET, CLIENT LIST, SLOWLOG, LATENCY; anahtar okuyamaz) | redis-exporter (ADR-016) |
| `admin` | hepsi | yalnızca bakım (`docker exec ... redis-cli --user admin`); servise verilmez |

Redis kuyruk için kullanılmaz (H17): iş kuyruğu DBOS'ta, Postgres'te (`dbos` şeması). Yeni servis Redis
kullanacaksa (oturum, hız sınırı, kapı): `compose.yml` redis komutuna kendi `--user` satırı + `.env.example`'a
parolası; `-@dangerous` korunur.

## İş kuyruğu: DBOS (H17, ADR-056)

- Tablolar `hisar` veritabanında `dbos` şemasında. Şemayı `02-service-roles.sh` açar (sahibi `hisar_owner`; var olan
  kurulumda `make db-service-roles`), tabloları `make migrate` DBOS'un göç aracıyla kurar. Uygulama göç çalıştırmaz.
- İşçiler: ingest-worker (`hisar-ingest`), portal-api süreç içi (`hisar-portal`), webhook-worker (`hisar-webhook`),
  runs-worker (`hisar-runs`, yalnızca saklama işi). Her kopyaya ayrı `DBOS__VMID`.
- Sağlık: işçilerde iç `/metrics` (9464); kuyruk göstergeleri portal-api'de (`hisar_jobs_*`).
- Yük denemesi: `cd backend && uv run python -m scripts.load_jobs` (sentetik); gerçek doküman:
  `docker compose exec -T portal-api python - < ../backend/scripts/load_documents.py`. Langfuse ayrı
örnekte (`redis-langfuse`): ACL veritabanı numarasıyla ayrım yapamaz, anahtar
deseninde dışlama yoktur.

## Sandbox (ADR-042, M1)

Kod çalıştırma tek düğümlü k3s içinde agent-sandbox ile (`sandbox-k8s`, `app` profili); Docker soketi kullanılmaz.
`make up-app` kümeyi, imajları ve kümedeki sandbox-service + çıkış vekilini de kurar. Ayrıntı: `docs/08` › Sandbox.

```bash
make sandbox-cluster-up        # küme + imajlar + denetleyici patch'i + Prometheus belirteci (up-app çağırır)
make sandbox-cluster-service   # backend imajı + Secret'lar + sandbox-service / sandbox-egress (up-app çağırır)
make sandbox-check             # kaçış + ağ + kalıcı alan denemeleri (up-app sonrası; sunucuda gVisor ile)
make sandbox-cluster-down      # durdurur, durum kalır
```

Yerel macOS: gVisor yok → `RuntimeClass` boş, runc + aynı kısıtlar ("yalıtım zayıf"). Yerel bellek en az 12 GB.
Yeni Python paketi = `infra/sandbox/requirements.txt` + yeni imaj sürümü.

## Yeni servis ekleme

1. `compose.yml`'e servis bloğu ekle
2. Opsiyonelse `profiles:` ver — varsayılana ekleme
3. Kalıcı veri varsa adlandırılmış volume
4. Portu `127.0.0.1`'e bağla
5. `healthcheck` ekle (imajda kabuk yoksa — Loki, redis-exporter — Prometheus kazıması
   + `ServiceDown` alarmı yerine geçer; compose'da yorumla belirt)
6. Değişkenleri `.env.example`'a ekle (sır yerine yer tutucu)
7. `docs/08-dagitim.md` tablosunu güncelle

**Tetikleyici kuralı:** bileşen, `docs/09-yol-haritasi.md` içindeki tetikleyicisi
oluşmadan eklenmez. Erken eklenen bileşen zaman kazandırmaz, işletme yükünü
erken başlatır.

## Sık karşılaşılan sorunlar

| Belirti | Sebep |
|---|---|
| LiteLLM Ollama'ya ulaşamıyor | `extra_hosts: host.docker.internal:host-gateway` eksik (Linux) |
| `extension "vector" does not exist` | `pgvector/pgvector:pg16` yerine düz `postgres` imajı |
| vLLM sürekli yeniden başlıyor | `start_period` kısa; model yükleme dakikalar sürer |
| vLLM çöküyor | `ipc: host` eksik |
| Langfuse açılmıyor | ClickHouse hazır değil; `depends_on` ve sağlık kontrolü |
| `NOAUTH` / `NOPERM` Redis hatası | ACL: servis kendi kullanıcısıyla mı bağlanıyor (`REDIS_URL=redis://portal:...`), anahtar öneki izinli mi |
| Langfuse çok bellek yiyor | `clickhouse/low-memory.xml` (sistem günlük tabloları kapalı — `query_log` hariç: Langfuse v4 göçleri ister, 1 gün saklanır — 1 GB tavan) + `mem_limit` ve Node yığın sınırı; ölçüm: toplam ~2,3 GB ve büyüyen → ~1,3 GB sabit. Sınırlar `CLICKHOUSE_MAX_MEMORY`, `LANGFUSE_*_MEM_LIMIT`, `LANGFUSE_*_HEAP_MB` ile |
| Langfuse'ta iz yok | `make up-obs` çalışmıyor veya `LANGFUSE_PUBLIC_KEY/SECRET_KEY` LiteLLM'e geçmemiş; başsız kurulum yalnızca boş DB'de anahtar oluşturur. LiteLLM geri çağrısı `langfuse_otel` olmalı (eski `langfuse` SDK v2'dir, v4 reddeder) |
| Langfuse v4 arka plan göçü "failed chunk" | Nedeni worker logunda; düzeltince `background_migrations`'ta `failed_at` temizlenir ve `args`'a `retryFailed: true` eklenir, worker yeniden başlatılır (Langfuse'un kendi mekanizması) |
| Langfuse/LiteLLM göç hatası | İkisi aynı DB'yi paylaşıyor; Langfuse `langfuse`, LiteLLM `litellm` DB'sinde olmalı |
| Healthcheck `localhost`'ta "connection refused" | Konteynerde `localhost` → `::1`; `127.0.0.1` kullan |
| `rc` kullanıcı / kova oluşturmuyor | Ad 3–63 karakter olmalı (RustFS kuralı); `rc` 1.0 öncesi, imaj özetle sabit (ADR-028 eki) |
| Keycloak teması görünmüyor | Realm'de `loginTheme`/`emailTheme` = hisar değil: `make kc-portal`; tema `keycloak/themes/hisar` (ADR-027) |
| Keycloak realm değişikliği uygulanmadı | İçe aktarma `IGNORE_EXISTING`: realm varsa dosya okunmaz. Yerelde realm'i sil + yeniden başlat; sunucuda yönetim API'si |
| Keycloak sağlık kontrolü hep başarısız | İmajda curl yok; kontrol bash `/dev/tcp` ile yönetim portu 9000'e |
| ADR-010 rolleri yok | `postgres/init/` yalnızca boş volume'da çalışır; `make clean` sonrası yeniden init |
| Volume çakışması | `COMPOSE_PROJECT_NAME` ayarlanmamış |
| Konteyner portalında her giriş `invalid_login_state` | Giriş çerezi yolu `PORTAL_API_URL`'in önekini (`/api`) izlemiyor; `callback_cookie_path` |
| `Address already in use` (edge ağı) | Sabit IP dinamik aralıkta; `ip_range` alt yarı, traefik `.250` |
| `--profile app down` sonrası her şey durdu | `down` profildeki + varsayılan servisleri kaldırır; uygulama için `make down-app` |
| Hız sınırı herkes için birden doldu | portal-api istemci IP'si yerine traefik'i görüyor: traefik yalnızca `edge`'de mi, `FORWARDED_ALLOW_IPS` doğru mu |
| `ServiceDown traefik` | Prometheus `edge` ağında değil |
