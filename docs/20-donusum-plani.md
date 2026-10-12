# Uçtan uca uyarlama planı (sürüm 2)

**Durum: TL onaylı (2026-10-12).** Bu belge sürüm 1'in (`4b9ef46`) yerine geçer. Sürüm 1'deki "Tasarım kapısı:
hayır" sütunu ve "denetmen ŞARTLI UYGUN" onayı ANAYASA §14 gereği geçersizdir.

**Bu belge kod izni değildir.** Bir yol haritasıdır. Onaylanırsa TL onay satırıyla commit edilir ve denetmen o
commit'i denetler.

Her aşama başlarken o aşamanın **ayrıntılı planı** ayrıca yazılır ve şunları içerir:
- sözleşme taslağı;
- dosya listesi ve göçler;
- test listesi;
- hazır çözüm notu;
- gerekiyorsa "yama değildir" gerekçesi.

Ayrıntılı plan → TL onayı → commit → denetmen UYGUN → kod (ANAYASA §10). Aşama içinde plan dışına çıkmak gerekirse
durulur.

**Amaç:** kodu ANAYASA'ya (`cbefeb6`) tam uydurmak. Plan bittiğinde:
- §15 geçiş listesi boşalır;
- §8'deki "geçişte" bileşenler kalkar, "karar" bileşenleri yürürlüğe girer;
- §17'deki boşluklar karara bağlanır.

---

## 1. TL kararları (onayla birlikte istenir)

| # | Karar | Seçenekler | Öneri ve gerekçe |
|---|---|---|---|
| K1 | Uygulama veritabanı sürücüsü (§17.9) | (a) bütün uygulama psycopg 3'e geçer; (b) uygulama asyncpg'de kalır, yalnızca DBOS psycopg kullanır | **(a).** Gerekçeler:<br>• DBOS psycopg 3'e bağlı; serileştirme yeniden denemesi yalnızca psycopg hatasını tanıyor (denetmenin kaynak incelemesi).<br>• (b) iki sürücü, iki havuz, iki hata ailesi demek.<br>• DBOS transaction'ı bizim engine'imizle çalışacağı için o engine psycopg olmalı.<br>• asyncpg'ye bağımlılık sığ: bağlantı adresleri, bir göç yardımcısı, testler.<br>• SQLAlchemy async psycopg 3'ü destekliyor. |
| K2 | Modüller arası FK (§17.1) | (a) FK kalkar; yerine `collection.deleted` / `assistant.deleted` olayı ve idempotent tüketici; (b) §2'ye FK istisnası | **(a).** B1/B4'e tam uyar. Olay, DBOS ile veriyle aynı transaction'da kuyruklanır; ek altyapı gerekmez. |
| K3 | Kapı kaydının CI denetimi (§17.6) | (a) P0'da kur; (b) sonra | **(a).** CI şunları denetler: TL onay satırı, `docs/denetim/` atfı, plan SHA'sının değişmediği. Disiplin otomatikleşir. |
| K4 | Acil durum (§17.7) | TL "acil" der → kısa plan + TL onayı + denetmenin aynı gün kısa kapısı; 3 iş günü içinde tam kapı | Önerilen gibi. Kapı atlanmaz, yalnızca kısalır. |
| K5 | TL ulaşılamazken (§17.8) | İş durur; yetki devri yok | Önerilen gibi. |
| K6 | GPU sunucusu portları (§17.2) | §13'e not: "GPU sunucusunda yalnızca özel ağ arayüzü + host güvenlik duvarı" | Önerilen gibi. |
| K7 | rag-service'in sistem anahtarı (§17.3) | M2'de "Arama dene" müşteri anahtarına geçer; istisna yazılmaz | Önerilen gibi. |
| K8 | Ön yüz dosya boyutu cırcırı (§17.4) | P0'da vitest'e 400 satır taban listesi | Önerilen gibi. |
| K9 | Kod sabiti mi, kısıt mı (§17.5) | Kurumdan kuruma değişen ya da operatörün ayarladığı değer → `limits.toml`; güvenlik ve ürün sabiti → adlandırılmış sabit + belge | Önerilen gibi. İlgili modül aşamasında uygulanır. |
| K11 | DBOS çoklu işçide kurtarma (§17.10) | (a) her kopyaya sabit executor kimliği (Compose servis adı + kopya sırası) ve `restart: unless-stopped`; yeniden başlayan işçi kendi işlerini DBOS'un kendi mekanizmasıyla kurtarır; geri gelmeyen işçi senaryosu çok sunuculu kuruluma (Kubernetes tetikleyicisi) ertelenir; (b) ölü işçiyi algılayıp DBOS yönetim API'sinin recovery ucunu çağıran kendi kodumuz | **(a).** Tek sunuculu Compose'ta sunucu düşerse bütün işçiler aynı kimlikle geri gelir; kendi algılama kodu yazılmaz. Çok sunucuya geçişte yeniden karar verilir (Conductor SaaS olduğu için yasak). §5 kira deseni kuyruk işlerinden çekilir, yalnızca canlı sohbet kapısında kalır. |
| K12 | Anayasa / rol dosyası değişikliğinin yürürlük anı (§17.11) | TL onaylı commit yerelde atılır; denetmen UYGUN verince push edilir ve yürürlüğe girer; UYGUN DEĞİL çıkarsa geri alma commit'i | Önerilen gibi. |
| K10 | Yeni bağımlılıklar | Python kütüphaneleri: aiobotocore (H15); `dbos`, `psycopg[binary]` (H17); `langchain-mcp-adapters` (H20); `mcp` (M3); dnspython (M6). Servis: Presidio (H18) — LiteLLM entegrasyonu Presidio'yu büyük olasılıkla iki ayrı servis (analyzer + anonymizer konteyneri) olarak HTTP ile çağırıyor; H18 planında birincil kaynakla doğrulanır, servisse §8'e Compose servisi olarak ADR ile eklenir | Yol haritası olarak onay. Her biri kendi aşama planında lisans, bakım ve güvenlik kontrolüyle yeniden sunulur. |

---

## 2. Aşama sırası

| Sıra | Aşama | Bağımlı olduğu | Boyut | ADR |
|---|---|---|---|---|
| 1 | **P0** Süreç ve mandal hijyeni | — | S | — |
| 2 | **H15** MinIO'nun tamamen kaldırılması | P0 | S | ADR-028 eki |
| 3 | **H16** Langfuse v4 | P0 | M | ADR-005 eki |
| 4 | **H17** DBOS + psycopg 3, Arq'ın kaldırılması | P0 | L | ADR-056 |
| 5 | **H18** inference modülü + frontier ön koşulları + Presidio | H17 | L | ADR-057 |
| 6 | **HS** Sözleşme katmanı, dört göz platforma, FK'lar | H17 | L | ADR-060 |
| 7 | **H19** evaluation modülü | HS, H16 | M | ADR-058 |
| 8 | **H20** harness: 1) deepagents çıkar, 2) çekirdek yeniden yapı | HS, H17, H19 | L + XL | ADR-059 |
| 9 | **M1** sandbox modülü | HS | M | — |
| 10 | **M2** knowledge modülü + genel RAGaaS API'si | HS, H17 | L | ADR-061 |
| 11 | **M3** connections modülü | HS | L | — |
| 12 | **M4** studio modülü | HS, H19 | L | — |
| 13 | **M5** conversations modülü | HS | M | — |
| 14 | **M6** platform + `apps/` bileşimi | M1–M5 | L | — |
| ∥ | **F1** ön yüz yeniden yapısı | P0 (cırcır) | L | — |

- H15 ile H16 birbirinden bağımsızdır.
- F1 arka uçla paralel yürür; her parçası yine kendi planı ve kapısıyla.
- E2E yalnızca TL isterse koşulur; H17, H20 adım 2 ve M6 için TL'ye önerilecek.

---

## 3. Aşamalar

### P0 — Süreç ve mandal hijyeni (S)

**Kapsam:**
- **Kapı kaydının CI denetimi (K3).** `backend/`, `frontend/`, `infra/`, `catalog/` ya da `evals/` değiştiren her
  commit:
  - bir `docs/denetim/` kaydına atıf verir;
  - kayıttaki plan, plan SHA'sından beri değişmemiş olur;
  - plan commit'inde TL onay satırı bulunur.
- **Mimari test delikleri:**
  - `FRAMEWORKS` listesine redis, arq, minio, simpleeval, yaml ve PIL eklenir;
  - domain katmanındaki `simpleeval` import'u adaptöre taşınır;
  - süreç kökündeki dosyalar katman denetimine girer;
  - `evals/` import denetimine girer.
- **Ön yüz:** 400 satır cırcırı (K8).
- **Tedarik zinciri:**
  - sandbox imajında hash kilidi;
  - Dockerfile taban imajları özetle sabitlenir;
  - squid `edge` etiketi kararlı etikete geçer;
  - npm `cn` paketi security incelemesinden geçer ve yerel yardımcıya döner.
- **Eksik healthcheck'ler** eklenir.
- **Ölü kod silinir:** `apply_hooks`, `Gate`, `render_skill_md`, `known-first-party` içindeki `harness`, boş
  `modules/knowledge/`.
- **Hata kodları:** `assistant_conflict` ve `capacity_full` docs/03'e ve ön yüze eklenir; `errors.test` koddaki
  `AppError` kodlarını da tarar.
- **Geniş yakalama** iki yerde düzeltilir.
- `simpleeval` security değerlendirmesinden geçer.

**Hazır çözüm notu:**
- CI denetimi için ayrı araç gerekmez: bir GitHub Actions adımı ve bir pytest testi yeter.
- Hash kilidi `uv pip compile --generate-hashes` ile üretilir.

**Test:** her yeni mandal testi önce ihlal varken kırmızı, sonra yeşil.

**Anayasa:** §15.11 ve §15.12 kapanır. K3–K6 ve K8 için anayasa eki 2: §10, §13 güncellenir, §17'den 2, 4, 6, 7 ve 8
silinir.

**Bitti:** §15'ten 11 ve 12 düşer; CI kapı denetimi yeşil.

### H15 — MinIO'nun tamamen kaldırılması (S)

**Kapsam:**
- **Python istemcisi:** `minio` yerine aiobotocore, `ObjectStore` portunun arkasında. Değişen yerler:
  - portal: doküman deposu ve sandbox dosyaları;
  - ingest-worker;
  - agent-service: dosya deposu.
- **Bağlantı kurulumu:** tek altyapı yardımcısı `hisar_core/objectstore.py`. B6'ya uygundur (iş kavramı yok) ve
  `CORE_INFRA` listesine eklenir. Süreç kapanırken bağlantı da kapanır.
- **Kurulum ve yedek:** `mc` yerine `rc` (`rustfs/rc`, özetle sabit), hem `objectstore-init` hem
  `backup-objectstore` için.
- **Adlar:** `infra/minio/` → `infra/objectstore/`; `MINIO_*` → `OBJECTSTORE_*` ve `DOCUMENTS_STORE_*`.
- **Silinecekler:**
  - `infra/mc-image`;
  - `minio-eski` servisi;
  - yerel MinIO ve `mc` imajları;
  - `miniodata` volume'u: önce tar yedeği alınır, silme komutundan hemen önce TL'ye son kez sorulur.

**Hazır çözüm notu:**
- **aiobotocore:** AWS'nin resmî S3 SDK'sının async sürümü (Apache-2.0); olay döngüsünü bloklamaz.
- **`rc`:** RustFS'in CLI'ı (MIT/Apache). Gereken komutlar denendi: `bucket create -p`, `admin user add`,
  `admin policy create/attach`, `mirror`.
  - Risk: 1.0 öncesi sürüm (`v0.1.x`). İmaj özetle sabit; yükseltme testle.
- **Akış sağlama toplamı:** botocore'un yeni varsayılanı, belgelenmiş ayarıyla (`request_checksum_calculation`)
  yalnızca gerektiğinde açılır.

**Silinecek kendi kodumuz:** iş parçacığı sarmalayıcıları; üç ayrı istemci kurulumu.

**Test:**
- Gerçek RustFS'e karşı adaptör sözleşme testleri (testcontainers, aynı özetli imaj): yaz, oku, listele, sil, önekle
  sil.
- Olmayan nesne `None` döner, yetki hatası `StorageError` olur.
- Compose testleri güncellenir.

**Belge:** §8, §15.13, `kurulum` skill'i, docs/08, docs/18, ADR-028 eki.

**Bitti:**
- `grep -ri minio` yalnızca ADR tarihçesinde ve ayrılmış kiracı adı listesinde kalır.
- Yükleme → alma → indirme, sandbox çalışma alanı ve Langfuse olay yüklemesi canlıda denenir.

### H16 — Langfuse v4 (M)

**Kapsam:**
1. ClickHouse ve Langfuse veritabanının yedeği alınır.
2. ClickHouse 24.10 → 26.4.
3. Langfuse v4: önce `dual` yazma kipi, geriye doldurma, sonra `events_only`.
4. LiteLLM'in geri çağrısı `langfuse_otel`'e geçer.

**Hazır çözüm notu:** resmî v3 → v4 rehberi ve LiteLLM'in kendi OTel geri çağrısı. Kendi aktarıcımız yazılmaz.

**Test:** otomatik test yerel bir çağrıdan sonra Langfuse API'sinden izi okur ve şunları denetler:
- girdi ve çıktı alanları boş (§7.7);
- `run_id` etiketi var.

**Bitti:** v4 çalışıyor, izler içeriksiz geliyor, veri seti ve deney API'si erişilebilir.

### H17 — DBOS + psycopg 3, Arq'ın kaldırılması (L, ADR-056)

**Kapsam:**
- **Sürücü (K1a):** uygulama `postgresql+psycopg` (async) sürücüsüne geçer. Göç yardımcısı (`0001`) ve testler
  uyarlanır. Önce yalnızca sürücü değişir ve tam test takımı yeşile getirilir; DBOS ayrı adımda gelir.
- **DBOS kurulumu:**
  - DBOS tabloları `hisar` veritabanında, `dbos` şemasında;
  - Alembic göçüyle kurulur, sahibi `hisar_owner`; `DBOS.migrate(application_role="hisar_app")`;
  - çalışma anında migrate kapalı;
  - Conductor ve dış telemetri kapalı.
- **Veritabanı işi DBOS transaction'ıyla:**
  - `AsyncSQLAlchemyDatasource`, bizim psycopg engine'imizle ve `READ COMMITTED` izolasyonla kurulur;
  - kiracı bağlamı, DBOS'a verdiğimiz `sessionmaker`'ın oturum kurulumunda ayarlanır;
  - modülün repository'leri ve UoW'si DBOS'un verdiği `AsyncSession` üzerinde, transaction'ın **içinde** çalışır.
- **Düz DBOS adımı** yalnızca veritabanı dışı çağrılar için: gömme, LiteLLM, S3, SMTP, webhook. Hepsi idempotent.
- **Üretici taraf:** `Jobs` portunun adaptörü `DBOSClient.enqueue_in_transaction`. Async koddan SQLAlchemy'nin
  `run_sync` köprüsüyle çağrılır. İş kimliği deterministik.
- **İş akışları** sahip modülün `workflows/` katmanında:

  | İş | Sahip modül | Geçici süreç |
  |---|---|---|
  | Alma | knowledge | ingest-worker |
  | Değerlendirme | studio (H19'da evaluation) | portal eval işçisi |
  | Webhook teslimi | harness | webhook-worker |
  | E-posta bildirimi | platform | portal işçisi |
  | Araç kataloğu | connections | ingest-worker |
  | Soru konuları, konuşma ve ek süpürmesi | conversations | ingest-worker |
  | Koşu / checkpoint / dosya / webhook saklama | harness | runs-worker |
  | Idempotency ve denetim kaydı saklama | platform | portal işçisi |

- **runs-worker:** yalnızca kuyruk adaptörü değişir.
- **Darboğaz önlemleri:**
  - kiracı başına bölümlü kuyruklar;
  - eşzamanlılık `limits.toml`'dan;
  - iş türü başına ayrı kuyruk;
  - DBOS için ayrı küçük bağlantı havuzu;
  - her kopyaya sabit executor kimliği (K11);
  - saklama süresiyle temizlik;
  - Prometheus ölçümleri ve alarmlar;
  - yük denemesi: 10 kiracı × 1.000 iş.
- **Arq kalkar:** Arq, ona ait Redis ACL kullanıcıları ve kendi süpürücü / kira / tekrar kodumuz. Redis yalnızca
  oturum, hız sınırı ve sohbet kapısı için kalır.
- **Kısıt:** `webhook_retention_days` uygulanmaya başlar.

**Hazır çözüm notu:** DBOS'un belgelenen ve denetmenin kaynak kodundan doğruladığı yetenekleri kullanılır:
- async transaction;
- izolasyon seçimi;
- engine ve `sessionmaker`'ın bizden verilmesi;
- `enqueue_in_transaction`;
- bölümlü kuyruk, zamanlanmış iş, kurtarma.

**Yama değildir, çünkü:**
- iki ayrı sisteme yazmanın açığı kök nedeninden kapanır;
- süpürücü ve kira kodu silinir;
- DBOS'un mekanizması bütünüyle kullanılır.

**Silinecek kendi kodumuz:**
- süpürücüdeki yeniden kuyruklama;
- belge outbox'ı;
- 6 Arq adaptörü;
- koşu süpürücüsü;
- kendi tekrar sayaçlarımız.

Silinen satır sayısı teslimde raporlanır.

**Test:**
- `Jobs` sözleşme testi: hem sahte hem DBOS adaptörüne karşı aynı test.
- DB testleri: RLS ve kiracı bağlamı DBOS transaction'ının içinde.
- Mandal testi: iş akışı girdisinde içerik ya da anahtar yok.
- Kurtarma testi (K11a): işçi öldürülür, aynı executor kimliğiyle yeniden başlar ve yarım kalan iş tamamlanır.
- Yük denemesi raporu.

**Anayasa:** §8 (Arq kalkar; DBOS ve psycopg "yürürlükte"), §15.2, §15.13, §17.9.

**Bitti:** Arq import'u kalmadı; §15.2 taban listesi satırları silindi; yük eşiği geçildi.

### H18 — inference modülü + frontier ön koşulları + Presidio (L, ADR-057)

**Kapsam:**
- **Modül taşıması:** `backend/modules/inference/`. İlk taşınan modül olduğundan §15.9 testleri devreye girer.
  Taşınanlar:
  - `hisar_core/models.py`, `embeddings.py`;
  - fiyat servisi ve domain'i;
  - LiteLLM yönetim adaptörleri;
  - ops fiyat ve model uçları;
  - `models-sync`.
- **a. Sağlayıcı kayıt defteri:** `models.toml`'a `[providers.<ad>]`. Dış sağlayıcı örneği yalnızca docs/05'te durur.
- **b. Kurum bazında açma:**
  - Yerel modeller varsayılan açık; `tenant_model_access` tablosu yalnızca dış modellerin izin listesidir.
  - Açma iki adımlı: owner ister, operatör onaylar.
  - Onaydan sonra LiteLLM takım güncellemesi idempotent adımları ve telafisi olan bir DBOS iş akışıdır.
  - Kapatma `model_access.revoked` olayını yayımlar; studio tüketir.
  - Denetim kaydı platform sözleşmesiyle yazılır.
- **c. Asistan model seçimi:** `ModelCatalog` sözleşmesinden okunur.
- **g. Elle eklenen model:** `models-sync` uzlaştırıcı olur ve zamanlanmış iş olarak çalışır. Kalan risk ADR'ye
  yazılır; security görüşü alınır.
- **d, e, f bugünden mekanizma:** `type = external` bir sağlayıcı tanımlanırsa ve şunlardan biri eksikse üretici ve
  test kırılır:
  - maskeleme;
  - `model-egress` adresi;
  - sağlayıcı sözleşme onayı;
  - yedek kuralı.
- **Maskeleme:** Presidio + Türkçe tanıyıcılar, LiteLLM koruyucusu olarak. `custom_code` ve kendi tanıyıcılarımız
  kalkar; tek yol kalır.
- **Portal:** kurum "Modeller" listesi. Dış sağlayıcı tanımlı değilse dış modeller hiç görünmez.

**Hazır çözüm notu:** LiteLLM sağlayıcıları, LiteLLM takım izinleri, Presidio koruyucusu, DBOS iş akışı.

**Presidio'nun biçimi (planda doğrulanacak):** LiteLLM'in Presidio koruyucusunun Presidio'yu kütüphane olarak mı,
ayrı servis olarak mı (analyzer ve anonymizer konteynerleri, HTTP) kullandığı H18 planında birincil kaynakla yazılır.
Servisse:
- iki Compose servisi eklenir (özetli imaj, `127.0.0.1`, healthcheck);
- Türkçe tanıyıcılar bu servislerin yapılandırmasında durur;
- §8 tablosuna ADR ile eklenir;
- lisansı (MIT) ve LiteLLM tarafında kurumsal sürüm gerektirmediği yeniden doğrulanır.

**Yama değildir, çünkü:**
- iki maskeleme yolu yerine tek yol kalır;
- dış modelin "kapalı" olması test mekanizmasıyla korunur.

**Test:**
- modül sözleşmesi;
- çapraz kiracı ve operatör onayı;
- uzlaştırıcı;
- Türkçe tanıyıcılar;
- `models.toml` doğrulaması.

**Anayasa:** §2'ye `tenant_model_access`; §15.5 ve §15.10 a, b, c, g kapanır; §15.13'ten maskeleme düşer.

### HS — Sözleşme katmanı, dört göz, FK'lar (L, ADR-060)

**Kapsam:**
- **Sözleşmeler:** platform, knowledge, studio, connections ve sandbox için `contract.py`. İlk uygulama bugünkü kodu
  çağırır; fiziksel taşıma M1–M6'da. Bu sarmalama geçiş kodudur: §15'e kaldırma koşuluyla yazılır (§1.1).
- **Tekrarlar kalkar:**
  - üç kopya `limits_db.py` → `platform.contract.TenantLimits`;
  - üç kopya `require_service` → tek fonksiyon;
  - studio kurallarının harness'taki kopyaları → studio sözleşmesi;
  - `OUTPUT_LIMIT` → connections sözleşmesi.
- **Dört göz platforma:** genel onay sözleşmesi (`propose` / `decide`). studio ↔ connections döngüsü kırılır.
- **FK'lar (K2a):** modüller arası `ON DELETE CASCADE` kalkar; yerine olay + idempotent tüketici. Sıra: önce tüketici,
  sonra FK kaldırılır.

**Test:**
- her sözleşme için hem sahte hem gerçek uygulamaya karşı aynı test;
- olay iki kez gelse de sonuç değişmez;
- silme sonrası tutarlılık.

**Anayasa:** §2 (dört göz tabloları platforma), §15.1 önkoşulu, §17.1.

### H19 — evaluation modülü (M, ADR-058)

**Kapsam:**
- **Yeni modül `evaluation`** ve DBOS ile çalışan `eval-worker` süreci. Tabloları: `eval_cases`, `eval_runs`,
  `eval_results`, `assistant_mock_tools`.
- **Kara kutu:** başka modüllere yalnızca sözleşmeyle bağlanır:
  - harness koşu sözleşmesi, Agent Protocol biçiminde; sahte araç ortamı `RunContext` içinde;
  - knowledge kaynak doğrulaması;
  - inference `judge` rolü.
- **Yayın kapısı:** sözleşme `latest_result(version_id)` sonucunu verir, eşik karşılaştırmasını studio yapar.
  Bağımlılık denetimi `issues(assistant_id)` ile.
- **Taşınacak servis kodu:** `feedback_service`, `assistant_insights_service` ve `assistants_service`'teki
  değerlendirme okumaları.
- **Kurum verisi:** sonuçların tek kaynağı Postgres; Langfuse'a kurum verisi gitmez.
- **`evals/` iki katmanlı:**
  - ürün katı yalnızca HTTP API kullanır;
  - bileşen katı bir bağlama noktasıdır: sözleşme, adaptör ve `dependencies` import edebilir, `services`, `domain` ve
    repository import edemez.
  - Setler YAML olarak git'te; sonuçlar Langfuse veri seti ve deneylerinde. JSON raporlar silinir, `.md` özetler
    kalır.

**Test:** sözleşme testleri; yayın kapısı (çapraz kiracı dahil); mandal testleri.

**Anayasa:** §2 (evaluation satırı, `eval-worker`), §11 (kodu `backend` yazar; set, eşik ve veto `ai-quality`'de),
§15.4.

### H20 — harness (L + XL, ADR-059)

1. **deepagents çıkar (L), davranış birebir aynı kalır:**
   - `create_deep_agent` yerine `create_agent(..., middleware=[HisarMiddleware], checkpointer)`;
   - `register_harness_profile`, `_FRAMEWORK_TOOLS` ve `deepagents` bağımlılığı kalkar;
   - testler değişmeden geçer.
2. **Çekirdek yeniden yapı (XL, §15.8):**
   - §6.1 Ç1–Ç7.
   - **Hazır ara katmanlar:** karşılığı tam olanlar kullanılır: `HumanInTheLoop`, `ModelRetry`, `ModelFallback`,
     `ToolCallLimit`, `ToolRetry`. Boş cevapta ipuçlu yeniden istem ve tur sınırında araçsız cevap için önce
     çerçevede karşılık aranır; yoksa kendi ara katmanımız olarak kalır, kanıt planda yazılır.
   - ToolNode'u atlayan yürütme kalkar.
   - MCP bağlantısı `langchain-mcp-adapters` ile.
   - `ApprovalScope` yerine alt çizge ad alanları (§15.14).
   - `api_runs` ile `assistant_runs` birleşir; dayanıklı çalıştırma DBOS ile.
   - `POST /v1/runs` Pydantic şemaları ve `Idempotency-Key` ile.
   - `agent_runner.py` parçalanır.
   - Başka modüllerin tablolarına erişim sözleşmelere geçer (§15.1); harness uçları harness router'ına (§15.3).
   - H19 takımıyla önce/sonra ölçülür; tam E2E TL'ye önerilir.

### M1–M6 — Modül taşımaları

**Ortak kurallar:**
- kod §4 yapısına taşınır; her modülün kendi UoW'si olur (§15.7);
- taban listesi satırları silinir;
- 300 satırı aşan dosyalar bölünür;
- davranış korunur.

| Aşama | Kapsam | Ek iş |
|---|---|---|
| **M1 sandbox (M)** | `sandbox_service`, `sandbox_net`, izin listesi uçları | Çok kopya desteği: oturum durumu konteyner etiketinde ya da Redis'te, süpürme yaşa ve etikete göre, sayaç `Lease` ile. `sandbox-egress` için squid harici ACL kanıtla değerlendirilir. İlk `apps/` bileşimi. |
| **M2 knowledge (L)** | `documents`, rag-service, ingest-worker, portal uçları | `VectorIndex` yazma yolu (§15.6). Genel RAGaaS API'si: müşteri anahtarıyla `/v1/collections`, `/v1/documents`, `/v1/search`. "Arama dene" müşteri anahtarına geçer (K7). |
| **M3 connections (L)** | api-bridge, MCP/API uçları, `api_tools` / `tool_rules` / `patterns` / `mcp_rpc` | Resmî `mcp` SDK. FastMCP `from_openapi` kanıtla ve security görüşüyle değerlendirilir. LiteLLM takım uzlaştırması DBOS ile. |
| **M4 studio (L)** | `assistants_service` bölünür; `assistants`, `skills`; schemas/ports payı | — |
| **M5 conversations (M)** | sohbet, ekler, geri bildirim, içgörüler | Router'daki UoW kaldırılır; tek yükleme fonksiyonu; `keep_raw` bayrak parametresi iki fonksiyona ayrılır. |
| **M6 platform + bileşim (L)** | `apps/portal_api`, `apps/ops_api`; `schemas.py`, `ports.py`, `dependencies.py` ve tek UoW kalkar (§15.4, §15.7) | Giriş akışı birleşir. dnspython kanıtla değerlendirilir. |

### F1 — Ön yüz yeniden yapısı (L, paralel)

- 400 satırı aşan 12 dosya bölünür.
- `features/analytics`, `features/conversations` ve `features/models` açılır.
- React Query yalnızca `api.ts` ve `hooks.ts` içinde kullanılır.
- Cırcır P0'da kurulur, F1'de küçülür.
- Her parça `portal-ekrani` akışıyla tarayıcıda doğrulanır.

---

## 4. Eşlemeler

**§15 maddesi → aşama:**

| §15 | Aşama |
|---|---|
| 1 | HS + H20 |
| 2 | H17 |
| 3 | H20, M1 |
| 4 | H19, H20, M4, M6 |
| 5 | H18, HS, M1–M4 |
| 6 | M2 |
| 7 | M1–M6 |
| 8 | H20 |
| 9 | H18, H19, M1–M6 |
| 10 | H18 |
| 11 | P0 |
| 12 | P0 |
| 13 | H15, H17, H18, H20 |
| 14 | H20 |

**§17 maddesi → karar:**

| §17 | Karar |
|---|---|
| 1 | K2 |
| 2 | K6 |
| 3 | K7 |
| 4 | K8 |
| 5 | K9 |
| 6 | K3 |
| 7 | K4 |
| 8 | K5 |
| 9 | K1 |
| 10 | K11 |
| 11 | K12 |

**Plan bittiğinde:** §15 boş; §8'de "geçişte" satırı yok.

## 5. Riskler

- **psycopg 3 geçişi:** parametre ve tip farkları çıkabilir. Önlem: önce yalnızca sürücü değişir, tam takım yeşile
  getirilir.
- **`rc` 1.0 öncesi:** imaj özetle sabit; yükseltme testle.
- **Langfuse v4:** geri dönüş ancak yedekten mümkün; yedek alınmadan başlanmaz.
- **HS'deki geçici sarmalama uzun kalabilir:** §15'teki kaldırma koşulu ve denetmenin düzenli denetimi izler.
- **Kapı yükü:** her aşama iki kapıdan geçer; küçük işler tek planda toplanır.
