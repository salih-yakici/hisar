# Dönüşüm planı: H15–H20, HS, M1–M6, F1

Durum: **onaylı yol haritası** (TL, 2026-10-12; denetmen ŞARTLI UYGUN, şartlar işlendi). "Tasarım kapısı: evet" olan
her aşama kodlamadan önce kendi sözleşme taslağıyla (`contract.py` Protocol'leri, olaylar, docs/02, docs/03;
ANAYASA §10 adım 2) ayrıca kapıdan geçer.

TL kararları (2026-10-12):
- Anayasa onaylandı (`3330d25`).
- Eval **ayrı modül**, anayasaya uygun, kendi süreciyle.
- `deepagents` kalkar; ajan katmanı LangChain v1 + LangGraph çekirdek yetenekleriyle (§6.1).
- MinIO **tamamen** kalkar (istemci, `mc`, eski servis, eski volume, adlar).
- Langfuse sürümü yükselir (v4).
- inference modülü: frontier modeller **kapalı**, mimari **kurum bazında açılmaya** hazır.
- Kuyruk: **DBOS Transact**. Başka alternatif değerlendirilmez; RabbitMQ yalnızca §16 tetikleyicisi olarak kalır.
  Uygulama **DBOS'un async yapısına göre** yapılır; ileride darboğaz yaratmamalı (H17 "darboğaz önlemleri").
- Açık noktalar önerildiği gibi kabul edildi:
  1. Kuyruk (DBOS) tabloları: platform, `dbos` şemasında; §2'ye "altyapı tablosu" istisnası, yükte yalnızca kimlik.
  2. `STORE_MODEL_IN_DB`: `models-sync` uzlaştırıcı (b); kalan risk ADR-057'de, security görüşüyle.
  3. evaluation: kodu `backend`, set ve eşik `ai-quality`, veto `ai-quality`.
  4. Git'ten çıkan ölçüm JSON'ları yerine ADR kanıtı olarak kısa `.md` özeti yeterli.

Sıra: küçük altyapı işleri önce (H15, H16). Kuyruk (H17) harness'tan önce gelir; dayanıklı çalıştırma ona dayanır.
Sözleşme katmanı (HS) H19 ve H20'den önce gelir; ikisi de başka modülleri yalnızca sözleşmeyle kullanır. Eval
modülü (H19) harness yeniden yapısından (H20 adım 2) önce gelir; harness değişikliği önce/sonra ölçülmeden yapılmaz.
Modül taşımaları (M1–M6) küçük yapraktan (sandbox) herkesin bağlı olduğu platforma doğru ilerler.

| Aşama | İş | ADR | Tasarım kapısı |
|---|---|---|---|
| H15 | MinIO'nun tamamen kaldırılması | ADR-028 eki | hayır (port içi adaptör değişimi) |
| H16 | Langfuse v4 | ADR-005 eki | hayır (sürüm) |
| H17 | Kuyruk ve dayanıklı iş: `Queue` portu + DBOS Transact (async) | ADR-056 | **evet** |
| H18 | inference modülü + frontier ön koşulları (kapalı, kurum bazında açılabilir) | ADR-057 | **evet** |
| HS | Sözleşme katmanı: platform, knowledge, studio, connections, sandbox `contract.py`; dört göz platforma | ADR-060 | **evet** |
| H19 | evaluation modülü (bağımsız) | ADR-058 | **evet** |
| H20 | harness: 1) `deepagents` çıkar (davranış birebir), 2) çekirdek yeniden yapı (§15.8) | ADR-059 | **evet** |
| M1 | sandbox modülü (ilk `apps/` bileşimi) | — | **evet** |
| M2 | knowledge modülü + genel RAGaaS API'si | ADR-061 | **evet** |
| M3 | connections modülü (+ api-bridge) | — | **evet** |
| M4 | studio modülü | — | **evet** |
| M5 | conversations modülü | — | **evet** |
| M6 | platform modülü + `apps/portal_api`, `apps/ops_api` bileşimi; tek UoW ve paylaşılan dosyalar kalkar | — | **evet** |
| F1 | ön yüz yeniden yapısı (arka uçla paralel) | — | hayır |

Tablodaki sıra uygulama sırasıdır; F1 arka uçla paralel yürür. §15'in on iki maddesinin aşama
karşılığı "§15 eşlemesi" bölümündedir; plan bittiğinde §15 boşalır.

E2E yalnızca TL isterse ya da aşama çok büyükse (H20 adım 2). Her aşama: birim + API + DB testleri, ruff, mandal
testleri, denetmen teslim kapısı, TL onayıyla commit.

---

## H15 — MinIO'nun tamamen kaldırılması

Veri zaten RustFS'te (`objectstore`, ADR-028). Kalanlar:

| Kalıntı | Yerine |
|---|---|
| `minio` Python istemcisi (`portal_api/adapters/minio_store.py`, `sandbox_files.py`, `ingest_worker/adapters/minio_store.py`, `agent_service/adapters/file_store.py`, üç `dependencies.py`) | `ObjectStore` portunun arkasında resmî AWS S3 istemcisi. Kısa deneme: **aiobotocore** (async, yerel) ya da **boto3** (eşzamanlı, iş parçacığında — bugünkü gibi). Port ve davranış değişmez; dosyalar `s3_store.py` |
| `infra/mc-image` (`mc` ile kullanıcı / politika / kova kurulumu) | RustFS'in resmî istemcisi `rc` (resmî yayın ve sürüm sabitleme doğrulanırsa). Olmazsa RustFS yönetim API'sini kullanan başka resmî bir araç aranır (§6.2); son çare kısa `objectstore-init` betiği. İmaj özetle sabit (§7.14) |
| `infra/minio/` politika dosyaları | `infra/objectstore/` |
| `MINIO_*` ortam değişkenleri | `OBJECTSTORE_ENDPOINT`, `OBJECTSTORE_ACCESS_KEY`, `OBJECTSTORE_SECRET_KEY`, `OBJECTSTORE_SECURE`; `.env.example`, docs/18 |
| `minio-eski` servisi, `hisar-minio` yerel imajı | silinir |
| `miniodata` volume | yedek alınır (tar), sonra silinir. **Silme komutundan hemen önce TL'ye son kez sorulur** |

Anayasa ve belgeler: §3 B5 (satıcı tipi örneği), §8 nesne deposu satırı, §15.12'den `minio` maddesi; `kurulum`
skill'i (MinIO kullanıcıları, `mc` sorunu), docs/08, docs/18, ADR-028 eki.

Doğrulama: nesne deposu adaptör testleri (testcontainers RustFS), yükleme → alma → indirme, sandbox çalışma alanı geri
yükleme, Langfuse olay yükleme (S3); `grep -ri minio` yalnızca ADR tarihçesinde kalır.

### H15 eki — mandal ve altyapı hijyeni (tam kod taraması, 2026-10-12)
Risksiz küçük işler; sonraki taşımalardan önce cırcırı sıkıştırır.
- **Mandal delikleri:** `tests/test_architecture.py` `FRAMEWORKS` listesine redis, arq, minio, simpleeval, yaml, PIL
  (bugün `agent_service/domain/calculator.py` domain'den `simpleeval` import ediyor, yakalanmıyor → adaptöre);
  süreç kökündeki dosyalar (`portal_api/eval_worker.py`, `cli.py`, `ops_main.py`, `agent_service/runs_worker.py`,
  `sandbox_service/egress.py`) katman denetimine; `evals/` import denetimine.
- **Ön yüz boyut tabanı:** vitest'e 400 satır cırcırı (bugün 12 dosya taban listesinde).
- **Tedarik zinciri (§7.14, §15.11):** `infra/sandbox/requirements.txt` hash kilidi (`uv pip compile
  --generate-hashes`, `pip install --require-hashes`); backend/frontend Dockerfile taban imajları özetle; squid
  `edge` → kararlı etiket.
- **Altyapı (§13):** eksik healthcheck'ler (`langfuse-worker`, `loki`, `redis-exporter`, GPU dosyasındakiler).
- **Ölü kod (§4.2.8):** `agent_service/domain/policy.py` `apply_hooks`, `agent_service/ports.py` `Gate`,
  `hisar_core/skills.py` `render_skill_md`, `pyproject.toml` `known-first-party`'deki `harness`, boş
  `backend/modules/knowledge/`.
- **Hata kodları (§13):** `assistant_conflict`, `capacity_full` → docs/03 ve `frontend/src/lib/errors.ts`;
  `errors.test` koddaki `AppError` kodlarını da tarar.
- **Geniş yakalama (§4.2.6):** `status_probe.py:26`, `sandbox_service/services/sessions.py:219` → log + dar istisna.
- **§15.12 simpleeval:** security + devops kısa değerlendirmesi (bakım durumu, alternatif).

---

## H16 — Langfuse v4

Bugün: `langfuse:3.225.11`, ClickHouse `24.10`. v4 ClickHouse ≥ 25.12 ister (26.4 önerilen); veri modeli yeni geniş
tabloya geçer, yükseltme yalnızca imaj değişikliği değildir.

1. Volume yedekleri (ClickHouse, Langfuse Postgres DB) alınmadan başlanmaz.
2. ClickHouse 24.10 → 26.4 (v3 bununla da çalışır; önce bu, ayrı doğrulama).
3. Langfuse v4 imajı (özetle sabit), `dual` yazma kipi, geriye doldurma, sonra `events_only`.
4. **LiteLLM geri çağrısı:** bugün `success_callback: ["langfuse"]` eski SDK yolunu kullanıyor; v4 sonrası eski SDK'nın
   400 aldığı raporlanıyor → `langfuse_otel` (§8: yeni izleme kodu OTel).
5. **İçerik kapalı (§7.7) otomatik testle kanıtlanır:** yerel çağrı → Langfuse API'den iz örneği → girdi/çıktı alanı
   boş, `run_id` etiketi var.

Postgres ≥ 15 ve Redis ≥ 7 şartları zaten sağlanıyor. Belgeler: ADR-005 eki, docs/08.

---

## H17 — Kuyruk ve dayanıklı iş: DBOS Transact, async (ADR-056, tasarım kapısı)

### Sorun
Arq bakım kipinde. Asıl sorun mimari: iş kaydı Postgres'te, kuyruk Redis'te. "Satırı yaz → Redis'e at" arasında süreç
ölürse iş kaybolur; bunu süpürücüler, kira ve elle tekrar kodu kapatıyor (`ingest_worker/services/sweeper.py`, belge
outbox'ı, koşu süpürücüsü). Bu §1.4'ün yasakladığı yama örüntüsü.

### Karar: DBOS Transact (MIT)
Postgres üzerinde kuyruk + adım adım dayanıklı iş akışı + zamanlanmış iş. Seçim TL kararı; alternatifler
değerlendirilmez. RabbitMQ §16'da tetikleyiciyle kalır (çok dilli / ayrı dağıtım birimli çok tüketicili olay yayını
ya da ölçülen sınır); o gün aynı `Queue` portuna adaptör eklenir.

**"Yarın DB değişirse" esnekliği** kuyruğun Postgres dışında olmasından değil **`Queue` portundan** gelir (§1.3, B5).
RabbitMQ'da da outbox tablosu uygulama DB'sinde durmak zorundadır. Ölçüt (ADR-056'ya girer):
- Port imzası async: `await queue.enqueue(job, *, uow)`; iş kimliği deterministik (§5 Idempotency).
- İmzaya satıcı tipi (DBOS bağlamı, `WorkflowHandle`, `Queue`) sızmaz; DBOS yalnızca adaptörlerde ve iş akışı
  tanımlarında (`apps/*` ve modülün `adapters/`).
- **Aynı sözleşme testi** bellek içi sahteye ve DBOS adaptörüne karşı koşar (§9).

### Async uygulama (doğrulanan DBOS yetenekleri)
- **İş akışları ve adımlar `async def`.** Yalnızca async API'ler: `DBOS.start_workflow_async`,
  `queue.enqueue_async` / `DBOSClient.enqueue_async`, `DBOS.sleep_async`, `get_event_async`, `set_event_async`,
  `*_async` yönetim çağrıları. Kuyruk özelliklerine eşzamanlı erişim (olay döngüsünü bloklar, DBOS uyarır) yok —
  async getter'lar.
- **Veriyle aynı işlemde kuyruklama:** `DBOSClient.enqueue_in_transaction` eşzamanlı ve bağlantının DBOS sistem
  veritabanına bakmasını şart koşuyor. Bu yüzden:
  - **DBOS sistem tabloları uygulama veritabanında (`hisar`), `dbos` şemasında.** Ayrı DB yok.
  - Port adaptörü UoW'nin `AsyncSession`'ından `AsyncConnection` alır ve
    `await conn.run_sync(lambda c: client.enqueue_in_transaction(c, options, *ids))` çağırır. SQLAlchemy bunu asyncpg
    üzerinde greenlet köprüsüyle yürütür: **iş parçacığı yok, olay döngüsü bloklanmaz**, işlem bizim UoW'mizin
    işlemidir (commit/rollback birlikte).
  - Sürücü değişimi gerekmez (asyncpg kalır).
- **İş akışı içindeki veritabanı işi:** bizim UoW'miz (READ COMMITTED, RLS, `hisar_app`) `@DBOS.step()` async
  adımı içinde. DBOS datasource `@transaction` kullanılmaz (varsayılanı SERIALIZABLE, kendi oturumu bizim kiracı
  bağlamımızı kurmaz). Adım idempotent yazılır (deterministik kimlik, `ON CONFLICT`); DBOS adımı yeniden çalıştırsa da
  sonuç değişmez.

### Darboğaz önlemleri (ADR-056'da sayılarla)
1. **Adım çıktısı küçük:** adımlar yalnızca kimlik / sayı döner (DBOS her adım çıktısını sistem tablosuna yazar).
   Doküman metni, gömme vektörü, model cevabı adım çıktısı olmaz; bu ayrıca §7.7 (içerik yok) gereği. Mandal testi:
   iş akışı ve adım dönüş tipleri yalnızca kimlik/sayı içeren dataclass'lar.
2. **Ayrı bağlantı havuzu:** DBOS sistem DB motoru kendi küçük havuzuyla (`sys_db_pool_size`); uygulama havuzunu
   tüketmez. Havuz boyutları ve Postgres `max_connections` bütçesi ADR'de.
3. **Kiracı adaleti:** kuyruklar `partition_queue` ile kiracı başına bölümlü; bölüm başına eşzamanlılık
   (`limits.toml`'dan, §7.9), işçi başına eşzamanlılık (`worker_concurrency`), gerekirse hız sınırı (`limiter`).
   Bir kiracının 10.000 dokümanı diğerlerini bekletmez.
4. **Kuyruk başına iş türü:** `ingest`, `eval`, `webhook`, `runs`, `maintenance` ayrı kuyruklar; uzun ajan koşusu kısa
   webhook teslimini bekletmez. Her süreç yalnızca kendi kuyruklarını dinler.
5. **Yatay ölçek:** aynı kuyruğu dinleyen işçi kopyaları çoğaltılabilir; DBOS kurtarma yalnızca ölü işçinin işlerini
   devralır (`executor_id`). Zamanlanmış işler tekil (DBOS zamanlayıcısı, birden çok kopyada bir kez).
6. **Sistem tablosu büyümesi:** tamamlanan iş akışlarının saklama süresi (`limits.toml`), DBOS'un hazır temizlik
   yöntemiyle zamanlanmış iş; `dbos` tabloları için otovakum ayarı.
7. **Ölçüm:** kuyruk derinliği, bekleme süresi p95, başarısız/ölü iş, adım süresi → Prometheus (async getter'larla
   toplanan gösterge). Alarm kuralları kod olarak. RabbitMQ tetikleyicisi bu ölçümlere bağlanır.
8. **Yük denemesi** teslim kapısından önce: 10 kiracı × 1.000 alma işi, p95 bekleme ve DB CPU payı raporlanır.

### Altyapı tablosu ve güvenlik
- `dbos` şeması: sahibi `hisar_owner` (göçle, `DBOS` migrate Alembic göçünden çağrılır; çalışma anında
  `run_migrations` kapalı), `hisar_app`'e gereken yetkiler. Modül sahibi platform (§2 "altyapı tablosu" istisnası).
- Kiracı verisi tutmaz: yükte **yalnızca kimlik** (tenant_id, kaynak kimliği); mandal testi iş argüman tiplerini
  denetler. §7.2 istisna notu.
- `Lease`: DBOS kurtarması ve bölüm eşzamanlılığı kira ihtiyacını karşılıyorsa ayrı yazılmaz. Redis kiracı kapısı
  (`agent_service/adapters/redis_gate.py`, canlı sohbet eşzamanlılığı — kuyruk dışı) kalır; ADR'de açıkça yazılır.

### Kapsam
- Alma (ingest), değerlendirme (eval-worker), webhook teslimi DBOS iş akışı olur. Bugünkü kendi yeniden deneme /
  süpürme / kira kodu silinir (silinen satır sayısı teslimde raporlanır).
- **runs-worker yalnızca adaptör değişimiyle** taşınır (H20 adım 2 yeniden yazıyor; çift iş yok).
- **Süpürücüler:** her modül kendi süpürmesini kendi DBOS zamanlanmış işi olarak yapar; ingest-worker başka modülün
  tablosuna dokunmaz. `test_modules.py` taban listesinden §15.2 satırları silinir.
- **Outbox:** DBOS outbox'ın yerini tutar (olay = veriyle aynı işlemde kuyruklanan iş akışı). İlk gerçek tüketici
  H18'deki `model_access.revoked`; ayrı aktarıcı yazılmaz.
- Arq, Arq Redis ACL kullanıcıları ve `kurulum` skill'indeki Arq anlatımı kalkar. Redis oturum, hız sınırı ve önbellek
  için kalır.
- Yeni bağımlılık: `dbos` (sürüm sabit, lockfile, §7.14).
- **İş → sahip modül** (ingest-worker'dan çıkan işler; modül taşınana kadar geçici süreç):

  | İş | Sahip | Geçici süreç |
  |---|---|---|
  | Araç kataloğu gömme + yenileme (`ingest_worker/services/tool_catalog.py`, `portal_api/eval_worker.py` `refresh_tool_catalogs`) | connections | ingest-worker |
  | Soru konuları (`question_topics.py`, `pg_questions.py`) | conversations | ingest-worker |
  | Koşu, checkpoint, üretilen dosya, webhook teslim süpürmesi | harness | runs-worker |
  | Konuşma ve ek süpürmesi | conversations | ingest-worker |
  | Idempotency anahtarı ve denetim kaydı saklama | platform | portal-api işçisi |
- **Bildirimler kuyruğa (§5, B4):** e-posta bugün istek içinde, geniş yakalamayla gidiyor; SMTP düşükse kayboluyor
  (`signup_service.py`, `provisioning_service.py`, `change_requests_service.py`, `assistants_service.py`,
  `api/change_requests.py`'deki router içi gönderim). `notify` iş akışı veriyle aynı işlemde kuyruklanır.
- **`webhook_retention_days` uygulanır** (bugün tanımlı ama `webhook_deliveries` hiç silinmiyor).

### Anayasa güncellemeleri
§2 süreç listesi ve **altyapı tablosu istisnası**; §7.2 istisna notu; §3 B4 ("dağıtıcı Redis/Arq" → DBOS);
§5 Outbox/Saga satırları (DBOS iş akışı) ve "Kullanılmayanlar"daki genel iş akışı çatısı maddesi; §6 madde 1
("Redis / Arq"); §8 kuyruk satırı ve Redis/outbox maddeleri; §15.2; §16 (RabbitMQ satırı).

---

## H18 — inference modülü ve frontier ön koşulları (ADR-057, tasarım kapısı)

Hedef: hiçbir dış model açılmaz; ama yarın OpenAI / Anthropic / Google modeli eklemek **yapılandırma + kurum onayı**
olur, kod değişikliği olmaz. "Kapalı" disiplinle değil **mekanizmayla** korunur.

### Modül kapsamı (ilk taşınan modül, §15.9)
Yalnızca platform'a bağımlı yaprak modül; §15.9 testlerini devreye almak için düşük riskli.
`backend/modules/inference/` içine taşınanlar:
- `hisar_core/models.py` → `ModelCatalog` sözleşmesi; `hisar_core/embeddings.py` → model geçidi adaptörü.
- `portal_api/services/pricing_service.py`, `domain/pricing.py` (`model_prices` sahipliği).
- `portal_api/adapters/litellm_admin.py`, `litellm_models.py`.
- `api/ops.py`'deki fiyat ve model uçları (inference router'ı olarak ops-api'ye bağlanır).
- `cli.py`'deki `models-sync`.

**`ModelGateway` portu** B5 gereği tüketen modülün `ports.py`'sinde durur; inference sözleşme ve adaptör sağlar.

### Ön koşullar (§15.10)
- **a. Sağlayıcı kayıt defteri:** `models.toml`'a `[providers.<ad>]` (tür `local | external`, anahtarın ortam
  başvurusu, maliyet ve para birimi). Üreticideki arka uç `if/else` yerine Strategy. Dış sağlayıcı örneği koda ya da
  yapılandırmaya yorum olarak değil **docs/05'te** durur (§4.2).
- **b. Kurum bazında erişim:** **"yerel = varsayılan açık"**; yeni tablo `tenant_model_access` yalnızca dış modellerin
  izin listesidir (tenant_id, model, durum, isteyen, onaylayan, sağlayıcı sözleşme onayı, tarih; RLS + FORCE).
  Satır yoksa kapalı.
  - Açma iki adımlı: kurum owner'ı ister, operatör onaylar (operatör konsolu).
  - Onay → LiteLLM `team/update` adımları **idempotent saga** (§5, "kiracı açma" emsali); başarısızlıkta telafi.
  - Kapatma → `model_access.revoked` olayı; **studio tüketir** (o modeli kullanan asistanlar varsayılan role döner
    ya da yayın engellenir — tasarım kapısında seçilir).
  - Açma / kapama denetim kaydı **platform sözleşmesiyle** (`audit_log`'a doğrudan değil, B1).
- **c. Asistanın model seçimi** sabit demetten değil `ModelCatalog` sözleşmesinden (kuruma açık modeller).
- **g. `STORE_MODEL_IN_DB` atlatması** (`litellm_models.py` `/model/new` kullanıyor, compose `STORE_MODEL_IN_DB`):
  - (a) `models-sync` LiteLLM yapılandırma dosyasını üretir, `STORE_MODEL_IN_DB=False` — atlatma tamamen kapanır, en
    az kod; ama operatör fiyat değişikliği (ADR-030) LiteLLM yeniden yüklemesi ister.
  - (b) `models-sync` **uzlaştırıcı**: `models.toml`'da olmayan modeli siler ve denetime yazar; fiyat değişikliği
    çalışırken uygulanır.
  - **Öneri (b)**, operatör fiyat akışını bozmadığı için; uzlaştırma her `models-sync`'te ve zamanlanmış işte (H17).
    Kalan risk: ana anahtarla eklenen model uzlaştırmaya kadar çağrılabilir; aralık ve risk ADR-057'ye yazılır,
    security görüşü alınır. TL kararı.
- **d, e, f bugünden mekanizma:** `models.toml` doğrulaması ve testi — `type = external` sağlayıcı varsa ve şunlardan
  biri eksikse üretici de test de kırılır:
  - maskeleme koruyucusu (LiteLLM'in hazır Presidio koruyucusu, modele bağlı),
  - `model-egress` vekil adresi (sağlayıcı alan adı izin listeli; security vetosu),
  - sağlayıcı sözleşme onayı alanı (veri saklamama koşulu, §7.13),
  - yedek kuralı: yerel modelin yedeği dış model olamaz (e).
  Maskeleme ve vekilin kendisi ilk dış model açılırken kurulur. Maskeleme **tek yol**: bugünkü kurum koruyucuları
  (`portal_api/domain/guardrails.py` `custom_code` üretimi) ile Presidio iki ayrı yol olmaz; §8 hedefi "Presidio +
  Türkçe tanıyıcılar" tek mekanizma.
- **§7.13'ün diğer maddeleri:** portal ve API'de "veri yurt dışına çıkar" uyarısı (dış model seçiminde), açma /
  kapama denetim kaydı — tasarımda; uyarı metni ilk dış modelle görünür.

### Anayasa ve belgeler
§2 inference tablolarına `tenant_model_access`; §15.5 (`models`, `embeddings` çekirdekten çıkar); §15.9 (ilk modül
taşındı); §15.10 a/b/c/g ilerlemesi; docs/02, docs/03, docs/05.

---

## HS — Sözleşme katmanı ve dört göz (ADR-060, tasarım kapısı)

H19'un kara kutu ilkesi ve H20'nin §15.1 hedefi (harness başka modül tablolarını okumaz) sözleşmeler olmadan
yapılamaz. Bu aşama **sözleşmeyi fiziksel taşımadan ayırır**:
- `modules/<m>/contract.py`: platform, knowledge, studio, connections, sandbox. İlk uygulama bugünkü kodu saran süreç
  içi uygulama; fiziksel taşıma M1–M6'da.
- **Tekrarlar kalkar (§4.2.7):** üç süreçte bayt düzeyinde aynı `limits_db.py` → `platform.contract.TenantLimits` +
  tek adaptör; üç kopya `require_service` → `hisar_core` tek fonksiyon; studio iş kuralları harness'ta kopya
  (`MAX_COLLECTIONS`, talimat üst sınırı, genel/doküman asistanı tanımı ve istemi) → studio sözleşmesi;
  `OUTPUT_LIMIT` (harness ve api-bridge) → connections sözleşmesi.
- **Dört göz platforma:** bugün connections studio'nun `tenant_publish_rules`'unu okuyor ve `change_requests`'e
  yazıyor, studio da connections'ı okuyor → döngü. `change_requests` ve dört göz bayrakları platform'da genel onay
  sözleşmesine (`propose` / `decide`); studio ve connections onu çağırır. §2 tablosu değişir.
- **Modüller arası FK kararı** (aşağıda TL kararı 5).

---

## H19 — evaluation modülü (ADR-058, tasarım kapısı)

Bugün iki ayrı şey var ve ikisi de bağımsız değil:
- **Ürün içi değerlendirme** (kurumun asistan testleri, yayın kapısı): `eval_cases`, `eval_runs`, `eval_results`
  studio'da; `portal_api/domain/evaluation.py` 595 satır; `eval_worker` portal paketinde; `repositories/evals.py`
  ayrıca `assistant_mock_tools`'a yazıyor ve `chunks JOIN documents` okuyor.
- **Platform ölçümleri** (`evals/`): `hisar_core`, `ingest_worker.domain`, `rag_service` iç kodunu doğrudan çağırıyor;
  sonuçlar `evals/reports/*.json` olarak git'te.

### Modül
- **Yeni modül `evaluation`** (§16 kural 1: kendi verisi ve dili olan sınırlı bağlam). `eval_*` tabloları ve
  `assistant_mock_tools` (değerlendirme ortamının parçası) studio'dan buraya geçer. Kendi süreci `eval-worker`
  (`apps/`), kuyruk H17'den.
- **Kara kutu:** modül yalnızca `modules.*.contract` import eder (mevcut B2 mandal testi yeter).
  - Asistan koşusu: harness koşu sözleşmesi. **Ön koşul:** sözleşme sahte araç ortamını `RunContext`'te taşır
    (§6.1 Ç4). İstemci sözleşmesi baştan **Agent Protocol biçiminde** (Ç6) tanımlanır ki H20'deki `api_runs` +
    `assistant_runs` birleşmesi onu kırmasın.
  - Kaynak doğrulaması: knowledge sözleşmesi (doğrudan `chunks` / `documents` okuma yok).
  - Yargıç: inference `judge` rolü.
- **Yayın kapısı:** `evaluation.contract.latest_result(version_id) -> score | None` eşzamanlı sorgu; **eşik
  karşılaştırmasını studio yapar** (eşik `tenant_publish_rules`'ta, studio'nun). `evaluation.completed` olayı yalnızca
  gerçek tüketici çıkarsa eklenir (§5).
- **Studio'nun bağımlılık denetimi** (`dependencies_service.py` → `uow.evals.cases`, `mock_tools`;
  `domain/dependencies.py` `eval_issues`): `eval_issues` evaluation'a taşınır, sözleşme `issues(assistant_id)` döner.
  Studio değerlendirme tablolarını okumaz.
- Değerlendirme tablolarına dokunan diğer servisler de kapsamda: `feedback_service.py` (geri bildirimden vaka
  önerme → evaluation sözleşmesi), `assistant_insights_service.py` (`uow.evals.runs`), `assistants_service.py`
  (`uow.evals.latest_done`, yayın kapısı).
- Knowledge ve studio sözleşmeleri HS'ten gelir.
- **Kayıt yeri:** ürün içi sonuçların tek doğruluk kaynağı Postgres (kurum verisi, RLS). **Langfuse'a kurum verisi
  gitmez** (veri seti öğesi soru ve beklenen cevabı, yani içeriği taşır; §7.7). Gerekirse yalnızca skor + kimlik + iz
  bağlantısı; ilk sürümde hiç (YAGNI).

### `evals/` — platform ölçüm takımı, iki kat
- **Ürün katı (kara kutu):** yalnızca genel HTTP API (`/v1/...`) üzerinden; uçtan uca asistan ve arama kalitesi.
- **Bileşen katı:** ayrıştırıcı karşılaştırması, reranker'sız arama, koruma modeli adayları. Adaptör seçmek bağlama
  işi olduğu için bu kat bir **bağlama noktasıdır** (`apps/` gibi): sözleşme, adaptörler ve `dependencies` import
  edebilir; `services/`, `domain/`, repository import edemez (mandal testi). Sözleşmeye değerlendirme bayrağı
  eklenmez (§4.2).
- §13'teki RAG Recall@8 ölçümü **bileşen katında** koşar.
- Veri setleri sentetik ve sürümlü (YAML, git'te). Sonuçlar Langfuse veri seti / deneyine yazılır (H16); eğilim ve
  karşılaştırma orada. Git'te JSON tutulmaz (CI çıktısı); ADR kanıtı olarak kısa `.md` özeti kalır (TL kararı).

### Anayasa ve belgeler
§2: studio sorumluluğundan "değerlendirme" düşer, evaluation satırı (tablolar) ve `eval-worker` süreci eklenir;
§11: evaluation kod sahibi rol; §16 tablosu; docs/02, docs/03; `ai-quality` ve `backend` rol dosyaları.

---

## H20 — harness (ADR-059, tasarım kapısı)

1. **`deepagents` çıkar — davranış birebir.** `create_deep_agent` → `create_agent(model, tools, system_prompt,
   middleware=[HisarMiddleware], checkpointer)`. `register_harness_profile` (süreç geneli kayıt, §7.15) ve
   `_FRAMEWORK_TOOLS` silinir; `pyproject.toml`'dan `deepagents` kalkar. Bugünkü kendi davranışlarımız (boş cevapta
   ipuçlu yeniden istem, geçici hatada bir kez yedek model, tur sınırında araçsız zorunlu cevap) `HisarMiddleware`'de
   aynen kalır. Testler değişmeden geçer.
2. **Çekirdek yeniden yapı (§15.8), ölçülen davranış değişikliği:** motor + bağlam + araç sağlayıcıları + ara
   katmanlar + olay akışlı girdi/çıktı (§6.1 Ç1–Ç7).
   - Hazır ara katmanlara geçiş (`HumanInTheLoopMiddleware`, `ModelRetryMiddleware`, `ModelFallbackMiddleware`,
     `ToolCallLimitMiddleware`, `ToolRetryMiddleware`), yalnızca karşılığı tam olanlar; olmayan davranış kendi ara
     katmanımızda kalır. H19 takımıyla önce/sonra ölçülür.
   - Araç yürütmenin `awrap_tool_call` içinde ToolNode'u atlaması (`harness.py` `_never`) Ç1/Ç2 ihlali; giderilir.
   - `api_runs` + `assistant_runs` birleşir; dayanıklı çalıştırma H17 kuyruğuyla; `agent_runner.py` (1.327 satır)
     parçalanır; harness'ın başka modül tablolarına erişimi sözleşmelere (§15.1).
   - **Genel API (§5):** `POST /v1/runs` ve sohbet uçları ham `request.json()` + elle doğrulama yerine Pydantic şema
     (OpenAPI üretilir) ve `Idempotency-Key` (tekrar = çift harcama).
   - **MCP istemcisi:** elle yazılmış JSON-RPC istemcisi yerine `langchain-mcp-adapters` (MIT, §6.1 Ç1); bağımlılık
     onayıyla.
   - **§15.3 harness kısmı:** portal'daki webhook, dosya ve koşu izi uçları harness modülünün router'ı olarak.
   - Ayrı tasarım kapısı, tam E2E.

Anayasa: §8 çerçeve satırı (deepagents çıkar), §14 ADR-041 notu, §15.1, §15.4, §15.8.

---

## M1–M6 — Modül taşımaları (§15.9, her biri tasarım kapısı)

Ortak kural: modül `backend/modules/<m>/` yapısına (§4) taşınır, kendi UoW'si gelir (§15.7), ilgili taban listesi
satırları silinir, 300+ satırlık dosyalar taşınırken bölünür. Davranış korunur; testler değişmeden geçer.

- **M1 sandbox (M):** `sandbox_service`, `hisar_core/sandbox_net.py`, portal'daki `sandbox_domains` uçları (§15.3).
  **Çok kopya:** oturum kaydı ve kiracı sayacı süreç belleğinde; açılış süpürmesi "tanımadığı" bütün konteynerleri
  siliyor → ikinci kopya ilkinin sandbox'larını öldürür. Oturum durumu konteyner etiketine/Redis'e, süpürme yaş +
  etiketle, sayaç `Lease` portuyla. Kendi CONNECT vekili (`sandbox_service/egress.py`) için squid harici ACL
  seçeneği hazır çözüm notuyla yeniden değerlendirilir. İlk `apps/` bileşimi.
- **M2 knowledge (L):** `hisar_core/documents`, rag-service, ingest-worker, portal'daki koleksiyon/doküman/arama;
  `VectorIndex` yazma yolu (§15.6). **Genel RAGaaS API'si** (§2 "kendi API'si ve anahtarıyla", bugün yok):
  müşteri anahtarıyla `/v1/collections`, `/v1/documents`, `/v1/search`; kimlik ve kısıt platform sözleşmesinden.
  Portal "Arama dene"nin sistem anahtarıyla harcaması (§7.6) düzeltilir. ADR-061.
- **M3 connections (L):** api-bridge, portal'daki MCP / API bağlantı / araç kuralı uçları, `hisar_core`
  `api_tools` / `tool_rules` / `patterns` / `mcp_rpc`, katalog işleri. Hazır çözüm: resmî `mcp` Python SDK (MIT,
  istemci + api-bridge sunucusu), OpenAPI → araç için FastMCP `from_openapi` değerlendirmesi (security görüşü).
  LiteLLM `team/update`'in DB işlemi içinde çağrılması → idempotent uzlaştırma (H18 deseni).
- **M4 studio (L):** `assistants_service` bölünmesi, `hisar_core/assistants.py` ve `skills.py`, schemas/ports payı.
- **M5 conversations (M):** sohbet, ekler, geri bildirim, soru içgörüleri; router'daki UoW ve dört kopya çok parçalı
  yükleme kalıbı (tek `read_single_upload`); `keep_raw` bayrak parametresi → iki fonksiyon (§4.2.2).
- **M6 platform + bileşim (L):** kalan platform kodu (kimlik, SSO, anahtar, kısıt, kullanım, koruma, operatör);
  `apps/portal_api`, `apps/ops_api`; `schemas.py` (1.681), `ports.py` (933), `dependencies.py` (566) ve 29
  repository'li tek UoW ortadan kalkar (§15.4, §15.7 kapanır). Ops ve portal giriş akışı birleşir. `dns_txt.py`
  için dnspython değerlendirmesi (security).

## F1 — Ön yüz yeniden yapısı (L, arka uçla paralel)

12 dosya 400 satırı aşıyor (`assistant-wizard.tsx` 1.538, `mcp-panel.tsx` 1.059, `skill-editor.tsx` 866 …) →
bölünür. `routes/_app/analitik.tsx` route içinde bileşen tanımlıyor → `features/analytics`. React Query yalnızca
`api.ts` / `hooks.ts`'te (`lib/conversations.ts`, `hooks/use-models.ts` → `features/conversations`,
`features/models`). Boyut cırcırı H15'te kurulur, F1'de küçülür.

---

## §15 eşlemesi

| §15 | Aşama |
|---|---|
| 1 harness yabancı tablolar | HS (sözleşmeler) + H20 |
| 2 ingest-worker yabancı tablolar | H17 |
| 3 portal → harness / sandbox | H20 (harness), M1 (sandbox) |
| 4 400+ satır | H19 (`evaluation.py`), H20 (`agent_runner.py`), M4 (`assistants_service`), M6 (`schemas`, `ports`, `dependencies`) |
| 5 `hisar_core` iş kavramları | H18 (`models`, `embeddings`), HS (sözleşmeye), M1 (`sandbox_net`), M2 (`documents`), M3 (`api_tools`, `tool_rules`, `patterns`, `mcp_rpc`), M4 (`assistants`, `skills`) |
| 6 `VectorIndex` | M2 |
| 7 tek UoW | M1–M6 (modül başına), M6'da kapanır |
| 8 ajan çalıştırıcı | H20 |
| 9 `modules/` yapısı | H18, H19, M1–M6 |
| 10 frontier ön koşulları | H18 |
| 11 Dockerfile özetleri, squid | H15 eki |
| 12 simpleeval, minio | H15 |

## TL'nin karar vereceği yeni noktalar (ilgili aşamanın tasarım kapısından önce)

5. **Modüller arası FK (HS):** `assistant_collections → collections`, `conversations → assistants / collections`,
   `message_feedback → assistants / collections` `ON DELETE CASCADE`. Bir modülün silmesi veritabanı içinden başka
   modülün tablosunu değiştiriyor. Seçenek: (a) FK kalkar, `collection.deleted` / `assistant.deleted` olayı +
   idempotent tüketici (anayasaya tam uygun); (b) §2'ye açık "FK istisnası". **Öneri (a)**, DBOS outbox'ı H17'de
   hazır olduğu için.
6. **Kod sabitleri mi kısıt mı (§7.9):** `MAX_SKILLS`, `MAX_TOOL_CALLS`, webhook `SUSPEND_AFTER`, dört göz
   `TTL_DAYS`, ek `PENDING_TTL_HOURS`, değerlendirme içe aktarma boyutu, avatar 1 MB, `MAX_ORIGINS`, `MAX_GROUPS`.
   **Öneri:** kurumdan kuruma değişebilecekler (`MAX_SKILLS`, `MAX_TOOL_CALLS`, `TTL_DAYS`, `MAX_ORIGINS`) kısıta;
   güvenlik/ürün sabitleri (avatar, içe aktarma, `SUSPEND_AFTER`) sabit kalır, adlandırılmış ve belgelenmiş. İlgili
   modül aşamasında.
7. **Yeni bağımlılıklar:** `mcp` SDK, `langchain-mcp-adapters` (H20, M3), dnspython (M6) — her biri kendi aşamasında
   onaya sunulur.
8. **Anayasa boşlukları:** GPU sunucusunda portların `${HOST_IP}`'ye bağlanması (§13 "yalnızca 127.0.0.1" ikinci
   sunucuyu öngörmüyor); `rag-service` için sistem anahtarı istisnası (§7.6'da yalnızca indeksleme yazılı). Öneri:
   ilki §13'e "GPU sunucusu: özel ağ arayüzü" notu; ikincisi M2'de müşteri anahtarına geçilerek kapanır.

## Kapsam dışı
Dış modelin fiilen açılması; RabbitMQ kurulumu; Langfuse dışı değerlendirme ürünü; GraphRAG / voice / catalog
modülleri (§16 tetikleyicileri).
