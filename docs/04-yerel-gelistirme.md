# Yerel geliştirme

Hedef: sunucu hazır olmadan tüm uygulama katmanını yazıp test edebilmek.
Yerelde Ollama, sunucuda vLLM — kod aynı kalır çünkü arada LiteLLM var.

## Önkoşullar

- Docker + Compose v2
- Python 3.12, `uv` (veya venv + pip)
- Node 20+
- Ollama (kurulu)

## Modeller

```bash
ollama pull qwen2.5:14b          # strong
ollama pull bge-m3               # embedding (çok dilli, Türkçe iyi)
```

Yerelde yeniden sıralayıcı yok (`RERANKER=none`): `rag-service` hibrit arama sonuçlarını RRF sırasıyla döndürür
ve açılışta logda uyarı yazar. Sunucuda `RERANKER=litellm` (docs/06 › Yeniden sıralama). Yeniden sıralayıcıyı
yerelden ölçmek: `RERANK_URL=<GPU vLLM adresi> make eval-search` (tünel ya da uygulama sunucusunda).

Ollama'nın Docker içinden erişilebilmesi için host adresini kullan:
`http://host.docker.internal:11434` (Linux'ta `--add-host=host.docker.internal:host-gateway`).

## Ayağa kaldırma

```bash
cd infra && make init        # .env'i üretir, sırları doldurur (elle kopyalamayın; docs/18) && make up && make up-obs    # obs: langfuse + clickhouse
make up-mon                                         # izleme: prometheus, loki, alloy, alertmanager, grafana (ADR-016)
make migrate && make ingest-key && make litellm-settings   # bir kez (make clean sonrası da): indeksleme anahtarı;
                                                           # LiteLLM'de elle anahtar değeri kapalı (AKS)
make up-app                                         # portal, portal-api, agent-service, rag-service, ingest-worker (http://portal.localhost:8088)
make eval-search                                    # arama ölçümü: Recall@8 / MRR (geçici Postgres, gerçek gömme)
cd backend && uv sync && alembic upgrade head
uv run uvicorn apps.portal_api.main:app --reload --port 8100
uv run uvicorn apps.rag_service.main:app --reload --port 8200
uv run uvicorn apps.agent_service.main:app --reload --port 8300
uv run python -m apps.ingest_worker.main
cd ../frontend && npm install && npm run dev
```

## İki çalışma biçimi

| | Konteyner (varsayılan, 1.2c) | Geliştirme (Vite + uvicorn host'ta) |
|---|---|---|
| Komut | `make up-app` | `npm run dev` + `uv run uvicorn …` |
| Portal | http://portal.localhost:8088 | http://localhost:5173 |
| Ne zaman | Uçtan uca deneme, izleme, E2E | Arayüz geliştirme (anında yenileme) |
| Loglar Loki'de / metrikler Prometheus'ta | ✅ | ❌ (host süreçleri toplanmaz) |
| Keycloak arka kanal çıkışı | ✅ (`portal-api:8100`) | ❌ — Keycloak tek adres kabul eder; portal çıkışı yine çalışır |

İkisi aynı anda çalışmaz (aynı veritabanı, aynı Keycloak istemcisi). Var olan
realm'e konteyner adresleri `make kc-portal` ile eklenir (idempotent).

## Servis adresleri

| Servis | Yerel adres |
|---|---|
| Portal (konteyner) | http://portal.localhost:8088 — `make up-app`; LiteLLM dışa yüzü http://api.localhost:8088/v1 |
| Portal (Vite) | http://localhost:5173 |
| portal-api | http://localhost:8100 |
| rag-service | http://localhost:8200 |
| agent-service | http://localhost:8300 |
| LiteLLM | http://localhost:4000 |
| Langfuse | http://localhost:3000 — giriş: `.env` içindeki `LANGFUSE_ADMIN_EMAIL` / `LANGFUSE_ADMIN_PASSWORD` |
| Grafana | http://localhost:3001 — giriş Keycloak ile, yalnızca `platform-operator` rolü (`make kc-operator email=…`) |
| Prometheus / Alertmanager | http://localhost:9090 / http://localhost:9093 — alarm e-postaları Mailpit'e düşer |
| Nesne deposu (RustFS) S3 | http://localhost:9000 (konsol varsayılan kapalı: `OBJECTSTORE_CONSOLE=true`) |
| Keycloak | http://localhost:8180 — yönetici: `.env` `KC_BOOTSTRAP_ADMIN_*` (master realm), uygulama realm'i `hisar` |
| Mailpit (yalnızca yerel) | http://localhost:8025 — doğrulama ve davet e-postaları |

## Yerel demo kurumu

Tohum betiği yok (TB, 2026-10-24: kaldırıldı); kurum gerçek akışla açılır, böylece kayıt, onay ve izolasyon da
denenmiş olur. Çok kiracı izolasyonunu görmek için iki kurum aç.

1. http://portal.localhost:8088 › **Hesap oluştur**; doğrulama e-postası Mailpit'te (http://localhost:8025).
2. Kurum başvurusunu gönder, sonra onayla:
   ```bash
   cd infra && make tenant-pending && make tenant-approve s=<kısa-ad>
   ```
3. Portala kurum yöneticisiyle gir: yeni kurum ilk kurulum ekranında açılır (docs/10 › Kurumun ilk kurulumu). Asistanın
   adını ve görevini yaz, öteki adımları doldur ya da geç, **Kurulumu bitir**; portalın öteki sayfaları bundan sonra açılır.
4. Örnek koleksiyon (İK yönetmelikleri), şablondan asistan ve API anahtarı:
   ```bash
   make eval-setup s=<kısa-ad> t=hr-policy
   ```
5. Diğer şablonlar portalın Katalog sayfasından (e-posta, iş takip, IT, finans asistanları; docs/demo/senaryo.md).

Otomatik yol: `npx playwright test e2e/journey.setup.ts` her koşuda yeni bir test kurumu açar (koşu sonunda askıya
alınır).

## Doğrulama

```bash
curl http://localhost:4000/v1/models                     # strong, medium, embedding
curl http://localhost:8100/health
curl -X POST http://localhost:8200/search \
  -H 'content-type: application/json' -H "x-hisar-service-token: $RAG_TOKEN_PORTAL" \
  -d '{"tenant_id":"...","collection_ids":["..."],"query":"deneme","user_groups":[]}'
```

## portal-api ile giriş denemesi

```bash
cd backend && uv run uvicorn apps.portal_api.main:app --reload --port 8100
open "http://localhost:8100/auth/login"     # Keycloak'a yönlenir; kayıt: /auth/register
```

Portal önce e-postayı sorar (`/auth/login?email=…`), kurumu bulur ve kurumun realm'ine (`t-<kısa ad>`) gider;
e-postasız giriş başvuru realm'idir (yalnızca kayıt / başvuru). Yerel e-postalar (doğrulama, davet)
http://localhost:8025.
Portal arayüzü 1.2'de; o zamana kadar callback sonrası `PORTAL_URL`'e yönlenir.

## Kiracı başvuruları (ADR-014)

```bash
cd infra && make tenant-pending                      # onay bekleyenler
cd infra && make tenant-approve s=<slug>             # kur: Keycloak org + LiteLLM takımı + e-posta
cd infra && make tenant-reject s=<slug> r="<gerekçe>"
cd infra && make tenant-resume s=<slug>              # yarıda kalan kurulumu tamamla
cd infra && make tenant-list st=active
cd infra && make tenant-suspend s=<slug> r="<gerekçe>"   # anahtarlar anında durur
cd infra && make tenant-reactivate s=<slug>
```

Başvuru akışı: `/auth/register` → Keycloak kayıt formu → Mailpit'teki doğrulama
bağlantısı → portal `POST /signup` → `make tenant-approve` → kullanıcı yeniden
giriş yapınca kendi kiracısına düşer.

## Portal (frontend)

```bash
cd frontend && npm install
npm run dev          # http://localhost:5173 — /api/* → portal-api (8100), aynı köken
npm test             # Vitest: birim + mimari/DNA kuralları
npm run lint         # ESLint
npm run format:check # Prettier (120 sütun); düzeltmek için npm run format
npm run gen:api      # portal-api openapi.json → src/lib/api-types.gen.ts (portal-api çalışıyor olmalı)
npm run e2e          # Playwright, gerçek yığına karşı (geliştirme biçimi)
E2E_BASE_URL=http://portal.localhost:8088 npm run e2e   # konteyner biçimi (make up-app)
```

**Uçtan uca (`npm run e2e`).** Önkoşul: `cd infra && make up` (Mailpit dahil) ve
sistemde Google Chrome (`channel: "chrome"`; Playwright tarayıcı indirmesi gerekmez).
portal-api ve Vite açık değilse kendisi başlatır. Her koşu:

1. Yeni bir hesapla Keycloak'ta kayıt olur, doğrulama bağlantısını Mailpit'ten alır,
   kurum başvurusu yapar, `apps.ops_api.cli approve` ile onaylar (setup).
2. Aynı oturumla 1440×900 ve 390×844'te genel bakış, anahtar ve kullanıcı akışlarını,
   hata/yükleniyor durumlarını ve klavyeyi dener; sonra çıkış.
3. Kiracıyı askıya alır (cleanup) — yoksa her koşu `active_tenants` (3) yerini kapar.

Kayıt sınırı (`signup_per_hour_per_ip`) yerel koşularda birikmesin diye setup sayaç
anahtarını bakım kullanıcısıyla sıfırlar; sınırın kendisi değişmez. Ekran görüntüleri:
`test-results/ekranlar/<proje>/`, rapor: `npx playwright show-report`.

## Testler

```bash
cd infra && make test        # birim + RLS (geçici Postgres konteyneri, canlı DB'ye dokunmaz)
cd infra && make test-live   # canlı yığına karşı uçtan uca (make up + make up-app + Ollama gerekir)
```

**Kod standardı ve tür denetimi (ADR-094).** Push öncesi CI'daki komutlar:

```bash
npm ci --prefix tools/pyright                 # bir kez (kilitli pyright 1.1.414); depo kökünden
cd backend
uv run ruff check . && uv run ruff check --config pyproject.toml ../evals ../infra
API_SECRETS_KEY= uv run pytest -q tests/test_type_checking.py   # pyright: tek kapı, tabanla tam eşitlik (~10 sn)
../tools/pyright/node_modules/.bin/pyright hisar_core/x.py      # tek dosyanın hatalarını görmek için (kapı değil)
```

- **Yeni `.py` dosyası** (`hisar_core`, `modules`, `apps`, `scripts` altında) `pyright_standard.json` tabanına
  giremez: `backend/pyproject.toml` `[tool.pyright]` `strict` listesindeki bir yolun altında olmalı; değilse yolu
  (dosya ya da modül dizini) `strict`'e ekle. Test bunu denetler.
- Tabandaki bir dosyanın hatasını düzelttiysen test "eskimiş" der: `backend/tests/baselines/pyright_errors.json`'dan o
  öğeyi sil (sayı yalnızca düşer). Yeni hata tabana yazılmaz, düzeltilir; `# type: ignore`, `# pyright: ignore` ve
  `# pyright: basic` yazılmaz.
- Ruff kod standardı ihlali yeni kodda düzeltilir; `noqa` eklemek `test_ruff_baseline.py`'yi kırar (taban tam
  eşitlik, izin girdisi yalnızca ADR eki ile).
- Ön yüzde aynı düzen: `npx vitest run src/architecture.test.ts src/code-standard.test.ts`; taban
  `frontend/src/baselines/*.json` (docs/10 › Kod standardı).

`test-live` gerçek bir kiracı anahtarı üretir, agent-service üzerinden çağırır ve
harcamanın o anahtara yazıldığını LiteLLM kayıtlarından doğrular (ADR-009).

**Canlı testler nasıl koşar (yalnızca yerel, `HISAR_ENV=local`).** Kasa konağa kapalıdır; testler kasaya hiç
gitmez:
- Kurum onayı, askı ve geri alma çalışan **ops-api** konteynerindeki CLI'la (`make tenant-approve` ile aynı komut);
  kurum realm'ini açan imza anahtarı kasada kalır. Giriş yapan testler çalışan **portal-api**'ye Traefik üzerinden
  gider (`127.0.0.1:8088`, `Host: portal.localhost`; callback `http://portal.localhost:8088/api/auth/callback`).
  Kurum realm'ine parola atama ve realm silme Keycloak master yöneticisiyle (`localhost:8180`).
- Süreç içinde koşan kod (agent-service, depolar) **uygulama veritabanı kullanıcısıyla**: `make test-live`, kasanın
  yalnızca yerelde kurulan `live-tests` kimliğiyle portal-api'nin veritabanı kullanıcısının parolasını okur (RLS'e
  tabi), testleri `DATABASE_URL` ortamıyla çalıştırır (değer basılmaz), bitince belirteci iptal eder. Kimlik
  `make bao-bootstrap` ile kurulur (kök gerekir): `make bao-root && make bao-bootstrap && make bao-root-revoke`.
  `hisar_owner` yalnızca tohum ve temizlik içindir.
- Yalıtım: her koşu benzersiz kısa ad (`canli-…`) ve `@canli.test` e-postası; her fikstür kurduğu kurumu, realm'i,
  LiteLLM takımını / anahtarlarını ve başvuru hesabını hata olsa da siler; oturum başında yarıda kalmış eski
  artıklar (yalnızca bu önekler) temizlenir. Giriş ve kayıt hız sınırı sayaçları (Traefik arkasında tek istemci
  adresi) her test öncesi bakım kullanıcısıyla sıfırlanır; sınırın kendisi değişmez.
- Koruma: `HISAR_ENV=local` değilse ya da adreslerden biri (Keycloak, LiteLLM, Postgres, Traefik, Mailpit) yerel
  değilse koşu başlamaz; `DATABASE_URL` kasadan gelmediyse (`uv run pytest -m live` doğrudan) "make test-live" der.

## Kısıtlar

```bash
cd infra && make limits t=<tenant_id>                                   # etkin değerler
cd infra && make limit-set t=<id> k=request_output_tokens v=4000 r="<metrik kanıtı>"
```

Platform varsayılanları `infra/limits.toml`'da; kurallar `docs/11-kisitlar.md`.

## Yerel ile sunucu farkları

| | Yerel | Sunucu |
|---|---|---|
| Model sunumu | Ollama | vLLM |
| Eşzamanlılık | Düşük (1-2 istek) | Yüksek (batch) |
| Yeniden sıralayıcı | Yok | Var |
| Bağlam penceresi | Modele göre kısıtlı | 32K+ |
| TLS | Yok | Ters proxy |

Yerelde performans testi yapma — Ollama tek istek işler, sonuçlar yanıltıcı olur.
Kapasite ölçümü sunucuda yapılır.

## Sık karşılaşılan sorunlar

**Ollama yavaş veya zaman aşımı:** 14B model VRAM'e sığmıyorsa CPU'ya taşar.
`ollama ps` ile kontrol et. Sığmıyorsa geliştirme sırasında `medium` kullan.

**pgvector uzantısı yok:** `pgvector/pgvector:pg16` imajını kullan, düz `postgres` değil.

**RLS hatası "unrecognized configuration parameter":** `SET LOCAL app.tenant_id`
çağrısı işlem içinde yapılmalı. Bağlantı havuzunda işlem dışı `SET` kaybolur.

**Türkçe tsvector boş dönüyor:** Postgres `turkish` dil yapılandırması varsayılan
gelmez; göç dosyasında kontrol et, yoksa `simple` ile başla.


## MCP geliştirme (1.10.8, ADR-021)

`.env` içinde `MCP_DEV_HOSTS=mcp-demo` ve `COMPOSE_PROFILES` içinde `dev`: demo MCP sunucusu (`infra/mcp-demo`,
"Kurum İK sistemi": `izin_bakiyesi` okuma, `izin_talebi_olustur` yazma; belirteç `demo-anahtar`) marketplace'te
görünür. Bağla → `make mcp-pending` → `make mcp-approve id=<id>` → Araçlar sayfasında okuma aracını aç → asistanın
③ adımında bağlı sistemi seç. Sunucuda `MCP_DEV_HOSTS` boş bırakılır (vekil `mcp-demo` adını yine de tanır ama
o adla konteyner yoktur).

## Kullanıcı başına OAuth denemesi (ADR-072)

`e2e/mcp-oauth.spec.ts` yerel Keycloak'ta geçici `kk-e2e` alanı açar (frontendUrl `host.docker.internal:8180`;
tarayıcıda `host.docker.internal → 127.0.0.1` eşlemesi) ve `uv run python -m scripts.dev_oauth_mcp` deneme ucunu
başlatır. `.env`: `MCP_DEV_HOSTS=mcp-demo,host.docker.internal` (localhost ekleme: birim testleri bozulur).
