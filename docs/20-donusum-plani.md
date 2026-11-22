# Uçtan uca uyarlama planı (sürüm 5)

**Durum: tamamlandı.** Aşamalar 2026-10-16'da kapandı (M1–M7, F1); belge 2026-11-22'de ADR-093 ile kapatıldı ve
ANAYASA §10 dönüşüm notu kalktı (denetmen kapıları yeniden zorunlu). "Plan bittiğinde" ölçütünde açık kalan maddeler
anayasada izlenir: §15.9 (ops-api'nin portal bileşimi parçaları, `docs/planlar/BS.md`), §15.30 (YT2 taşıma kodu),
§15.31 (`LocalCrypto`), §17.10 (geri gelmeyen işçinin işlerinin devri). Bu belge artık tarihçedir; yeni iş §10
sırasıyla kendi planında yapılır.

Önceki durum notu: Sürüm 2 (`cad0a30`, 16 bulgu), sürüm 3 (`85fa2ad`, 7 bulgu) ve sürüm 4
(`7721efd`, 3 bulgu) denetmenden ŞARTLI UYGUN aldı (`docs/denetim/2026-10-12-plan-v2-tasarim.md`, `-v3-`, `-v4-`);
şartlar bu sürüme işlendi. Sürüm 1'deki "Tasarım kapısı:
hayır" sütunu ANAYASA §14 gereği geçersizdir.

**Ölçüt:** anayasanın, ADR-055 eki 1'in UYGUN aldığı sürümü. O sürüm UYGUN almadan bu yol haritası da UYGUN olamaz.

**Bu belge kod izni değildir.** Bir yol haritasıdır. Her aşama başlarken o aşamanın ayrıntılı planı ayrıca yazılır.
Ayrıntılı plan şunları içerir: sözleşme taslağı, dosya listesi, göçler, test listesi, hazır çözüm notu ve
gerekiyorsa "yama değildir" gerekçesi. Ayrıntılı planın sırası: TL onayı → onay satırıyla commit → denetmen UYGUN →
kod (ANAYASA §10). Aşama içinde plan dışına çıkmak gerekirse durulur.

**Plan bittiğinde:**
- §15 tamamen boşalır. Dış modellere özgü açık kalemler (zorunlu maskeleme d, ayrı çıkış vekili f, kurum bazında
  açma b) §16'nın "Dış (frontier) modeller" satırındadır (K13, K15; bkz. H18).
- §8'de "geçişte" durumunda satır kalmaz.
- §17'nin her maddesi karara bağlanmış ve anayasaya işlenmiş olur.

---

## 1. TL kararları

| # | Karar | Öneri | Gerekçe | Anayasaya işlendiği yer |
|---|---|---|---|---|
| K1 | Uygulama veritabanı sürücüsü (§17.9) | Bütün uygulama psycopg 3'e geçer | DBOS psycopg 3'e bağlı ve serileştirme hatasında yeniden denemeyi yalnızca psycopg hatasında yapıyor (denetmen kaynakta doğruladı). Tek sürücü, tek havuz. asyncpg'ye bağımlılığımız sığ. | H17 — §8, §17 · ADR-056 |
| K2 | Modüller arası FK (§17.1) | **(a) İş modülleri arası FK'lar kalkar:** `assistant_collections → collections`, `conversations` / `message_feedback → assistants / collections` ve `mcp_connections`, `documents`, `conversations` başvuruları (tam liste HS planında). Yerlerine olay (DBOS) + idempotent tüketici gelir.<br>**(b) Kök kayıt FK'ları kalır:** `tenants(id)` (33 tablo) ve `users(id)` (3 tablo) `ON DELETE CASCADE` ile; §2'de **platform çekirdeği istisnası** olarak yazılır. | Kiracı ve kullanıcı her modülün dayandığı kök kayıttır. Ürün kodunda bugün kiracı silme yok (yalnızca testlerde, sahip rolüyle); `hisar_app`'in DELETE yetkisi yok. FK, kiracı silme özelliği gelene kadar veritabanı bütünlüğünü korur. Özellik geldiğinde RustFS, LiteLLM ve Keycloak için zaten saga gerekecek (§5); istisna o gün yeniden değerlendirilir. İş modülleri arası FK ise B1 ve B4'ü gerçekten ihlal ediyor. | HS — §2, §17 · ADR-060 |
| K3 | Kapı kaydının CI denetimi (§17.6) | P0'da kurulur; kapsamı §10 listesiyle birebir aynıdır: `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/`, `docs/` alan belgeleri, `.claude/`, `CLAUDE.md` | Kural disipline değil mekanizmaya dayanır. | P0 — §10, §17 · ADR-055 eki 2 |
| K4 | Acil durum (§17.7) | "Acil" yalnızca üretim kesintisidir. TL "acil" der; kısa plan yazılır ve TL onaylar. Denetmen aynı gün kısa kapı yapar; bu kapı da UYGUN / UYGUN DEĞİL **kararı** üretir. 3 iş günü içinde tam kapı yapılır; tam kapı UYGUN DEĞİL derse değişiklik geri alınır ya da TL karar verir; kod kalacaksa bu ancak §1.1 izin kaydıyla olur. | Kapı atlanmaz, yalnızca kısalır. | P0 — §10, §17 · ADR-055 eki 2 |
| K5 | TL ulaşılamazken (§17.8) | İş durur; yetki devri yok | Yetki devri, denetimsiz bir yol açar. | P0 — §10, §17 · ADR-055 eki 2 |
| K6 | GPU sunucusu portları (§17.2) | §13'e eklenecek not: GPU sunucusunda portlar yalnızca özel ağ arayüzüne açılır, host güvenlik duvarı ile korunur | §13 ikinci bir sunucuyu öngörmüyordu. | P0 — §13, §17 · ADR-055 eki 2 |
| K7 | Sistem anahtarı (§17.3) | **(a)** Portaldaki "Arama dene" müşteri anahtarına geçer.<br>**(b)** Sistem anahtarıyla yapılan üç iş **platform maliyetidir** ve öyle kalır: alma hattındaki gömme, soru konuları ve araç kataloğu gömmesi (`ToolCatalogJob`). Bu istisna §7.6'ya açıkça yazılır: kapsamı yalnızca bu üç iş, harcama platform hesabına.<br>**(c)** P0 ile M2 arasında "Arama dene" ve rag-service'in başlık gelmeyince sistem anahtarına düşmesi §15'e "M2'de kalkar" geçiş kaydı olarak yazılır. | (b), ADR-009 ve docs/05'teki kararın anayasaya taşınmasıdır. Bu işleri kurum anahtarına çevirmek alma hattının faturalamasını değiştiren bir ürün kararı olur. | P0 — §7.6, §15, §17 · ADR-055 eki 2; (a) M2'de uygulanır |
| K8 | Ön yüzde dosya boyutu (§17.4) | P0'da vitest'e 400 satır sınırı, mevcut büyük dosyalar taban listesiyle | Arka uçtaki kuralın ön yüze uygulanması. | P0 — §4.1, §17 · ADR-055 eki 2 |
| K9 | Bir değer sabit mi, kısıt mı (§17.5) | Kurumdan kuruma değişen ya da operatörün ayarlaması gereken değer `limits.toml`'a; güvenlik ve ürün sabiti adlandırılmış sabit olarak kalır ve belgelenir | — | P0 — §7.10, §17 · ADR-055 eki 2; uygulama modül aşamalarında |
| K10 | Yeni bağımlılıklar | Bu listede yol haritası olarak onaylanır; her biri kendi aşama planında yeniden sunulur.<br>**Kütüphane:** aiobotocore (H15); `dbos` + `psycopg[binary]` (H17); `langchain[mcp]` (H20; yalnızca istemci adaptörü, **beta**; `fastmcp>=4.0.11,<5` çeker); `fastmcp` doğrudan bağımlılık olarak (M3; sunucu tarafı ve `from_openapi`; Apache-2.0; geçişli olarak `mcp>=2`, `httpx2`, authlib, cyclopts, joserfc, `py-key-value-aio` gelir); dnspython (M6).<br>**Servis:** — (Presidio K14 ile park edildi). | `langchain-mcp-adapters` **arşivlenmiş**; yerini LangChain'in kendi `langchain.mcp` modülü aldı. MCP yığını tek: istemci `langchain.mcp`, sunucu `fastmcp`, ikisi aynı FastMCP sürümü. `from_openapi` çıkışının (`httpx2`) hangi çıkış vekilinden geçeceği M3 planında security görüşüyle belirlenir. | Her aşamada §8 · aşama ADR'si |
| K11 | DBOS'ta çok işçili kurtarma ve sürüm geçişi (§17.10) | **Kopyalar:** kuyruk işleyen her kopya Compose'ta ayrı bir servis tanımıdır (ör. `ingest-worker-1`, `-2`; ortak kısım YAML çapasıyla) ve sabit bir `DBOS__VMID` taşır; `deploy.replicas` kullanılmaz (düz Compose kopya sırası vermez). `restart: unless-stopped`. Bir kopya kaldırılmadan önce aynı kimlikle boşaltılır.<br>**Sürüm geçişi — DBOS patching:** `enable_patching=True`; uygulama sürümü sabittir (`PATCHING_ENABLED`). `application_version` ve `DBOS__APPVERSION` **verilmez** (verilirse `PATCHING_ENABLED`'ı geçersiz kılar; test denetler). Yaşam döngüsü üç adımdır (resmî belge): (1) değişen adım `await DBOS.patch_async("<ad>")` ile dallanır, yarım kalan eski iş eski dalda, yeni iş yeni dalda yürür; (2) eski dalda iş kalmayınca `await DBOS.deprecate_patch_async("<ad>")`'a geçilir; (3) deprecate döneminde başlayan işler de bitince işaret tamamen kaldırılır (erken kaldırma `DBOSUnexpectedStepError` verir). Async iş akışlarında senkron `deprecate_patch` kullanılmaz (olay döngüsünde hata verir). Sabit kimlikle uyumludur; eski sürüm kopyası çalıştırmak gerekmez.<br>**Süreç başına uygulama adı:** her süreç ayrı DBOS uygulama adı taşır (`hisar-ingest`, `hisar-runs`, `hisar-webhook`, `hisar-portal`, `hisar-eval`); biri sürüm değiştirirse ötekilerin kuyruğu durmaz. `Jobs` adaptörü her çağrıda `EnqueueOptions.application_name`'i zorunlu verir (boş ad bütün uygulamalarla eşleşir); kuyruk adları uygulama başına benzersizdir (test). Executor kimliği düzeni (ör. `ingest-1`) ADR-056'da yazılır.<br>**H17 uygulamasında değişen (TL onayı 2026-10-13):** DBOS 3.2.0, aynı şemayı paylaşan iki uygulamanın aynı sürüm adını (`PATCHING_ENABLED`) kullanmasını reddediyor; bu yüzden `application_version` uygulama başına sabit ad olarak verilir (`hisar-ingest`, …), patching açık kalır. Değerlendirme portal-api süreç içi işçisinde koştuğu için ayrı `hisar-eval` yok, `hisar-portal` altında.<br>**Geri gelmeyen sunucu:** çok sunuculu kurulumun (Kubernetes tetikleyicisi) kararıdır; şimdi kendi algılama kodumuz yazılmaz. | Conductor bir SaaS ve yasak. Hazır çözüm notu: versioning (sürüm artırıp eski sürüm kopyası tutmak) ile patching karşılaştırıldı. Versioning sabit kimlikle çalışmıyor; eski sürümde yarım kalan işleri kimse kurtaramaz (denetmen kaynakta gösterdi). Patching DBOS'un bu durum için hazır mekanizması. | H17 — §8, §5, §6.1 Ç5, §15.8, §17 · ADR-056 |
| K12 | Anayasa değişikliğinin yürürlük anı (§17.11) | TL onaylı commit yerelde atılır; denetmen UYGUN verince push edilir ve yürürlüğe girer. UYGUN DEĞİL çıkarsa bir geri alma commit'i atılır. | — | P0 — anayasa başlığı, §10, §17 · ADR-055 eki 2 |


**K13 — Dış modele maskelemenin zorunlu bağlanması: PARK EDİLDİ (TL, 2026-10-12).** Dış (frontier) modeller şimdi
açılmayacak. İkinci bir LiteLLM örneği reddedildi. LiteLLM'de koruyucuyu modele zorunlu bağlamanın belgelenmiş yolu
Enterprise lisansı istiyor (denetmen doğruladı). Zorunlu bağlama yolu, dış model açma kararı verilirken seçilir. Kod
tasarım olarak hazır kalır; "kapalı" durumu mekanizmayla korunur (bkz. H18).

**K14 — Presidio: PARK EDİLDİ (TL, 2026-10-12).** Presidio H18'e dış modellerde zorunlu maskeleme için girmişti.
Frontier park edilince Presidio da onunla birlikte park edilir. Kurum koruyucuları (kendi Türkçe tanıyıcılarımız,
`custom_code`) "yürürlükte" kalır. §8'deki "Presidio karar (H18)" ve "kendi tanıyıcılarımız geçişte" satırları anayasa
eki 2'de (P0) buna göre düzeltilir. Aksi halde "geçişte" durumu, kurum koruyucularına yeni kural eklemeyi yasaklar.

**K15 — "Kurum bazında açılmaya uygun mimari"nin bugünkü kapsamı (TL onayı, 2026-10-12).** Denetmen (plan-v4, bulgu
1): dış model tanımlanamazken kurum bazında açma tablosu, onay akışı, iş akışı, olay ve portal dalı üretimde hiç
çalışmayacak kod olur (§4.2 YAGNI / ölü kod). TL ise "ileride kurum bazında açılmaya uygun mimari" istedi. İkisini
birleştiren öneri: **mimari genişleme noktası düzeyinde hazır olur, özelliğin kendisi yazılmaz.**
- **Şimdi (canlı kod):** sağlayıcı kayıt defteri (yerel arka uçlar için bugün de gerekli, `if/else` kalkar); `ModelCatalog`
  sözleşmesi kiracıyı parametre alır (`available_models(tenant_id)`): bugün kurumdan bağımsız olarak yerel müşteri
  modellerini döner, ileride kurum bazında açma bu sözleşmenin arkasına eklenir ve çağıranlar değişmez; asistan
  model seçimi bu sözleşmeden okunur; `STORE_MODEL_IN_DB` uzlaştırıcısı; dış tür reddi (yerel yedek kuralı reddin
  içinde kalır).
- **§16'ya taşınan (dış model açma kararıyla gelir):** `tenant_model_access` tablosu, onay akışı, LiteLLM takım
  güncelleme iş akışı, `model_access.revoked` olayı, portalın dış model dalı, `models.toml`'un dışa özgü alanları
  (sağlayıcı maliyeti, para birimi, anahtar başvurusu), d ve f.

Böylece açma günü gelince yeni kod sözleşmenin arkasına yazılır, çağıranlar ve çekirdek yeniden yazılmaz (§1 "lego").

**Kira kuralı (K11 ve M1 uyumu):** `Lease` yalnızca DBOS'un karşılamadığı **canlı istek kapılarında** kullanılır
(§6.1 Ç5): sohbet eşzamanlılığı ve sandbox'ın kiracı başına sayacı. Kuyruktaki işler DBOS'a aittir.

---

## 2. Aşama sırası

| Sıra | Aşama | Bağımlı olduğu | Boyut | ADR |
|---|---|---|---|---|
| 1 | **P0** Süreç ve mandal hijyeni, anayasa eki 2 | — | S | ADR-055 eki 2 |
| 2 | **H15** MinIO'nun tamamen kaldırılması | P0 | S | ADR-028 eki |
| 3 | **H16** Langfuse v4 | P0 | M | ADR-005 eki |
| 4 | **H17** DBOS + psycopg 3; Arq'ın kaldırılması | P0 | L | ADR-056 |
| 5 | **HS** Sözleşme katmanı (harness dahil), genel onay sözleşmesi, FK'lar | H17 | L | ADR-060 |
| 5a | **AP** Agent Protocol: asistan uçları ve thread kaydı (adım 0–2). **Kapandı (2026-10-13):** kalan iş (thread'de koşu, arka plan koşusu, onay, kayıtlı webhook, dışarı açma) LangGraph'ın kendi yöntemiyle H20'de (`docs/planlar/AP.md` §8) | HS | M | ADR-063 |
| 6 | **H18** inference modülü + dış modeller için genişleme noktası (dış modeller kapalı) | HS | M | ADR-057 |
| 7 | **H19** evaluation modülü | HS, H16 | M | ADR-058 |
| 8 | **H20** harness: 1) deepagents çıkar, 2) çekirdek yeniden yapı. **Kapandı (2026-10-14):** `docs/planlar/H20.md` §8 | HS, H17, H19 | L + XL | ADR-059 |
| 8a | **MP** ajan pazaryeri: `marketplace` modülü, mühürlü paketler, kurulum, kapalı şablon paket (`docs/planlar/MP.md`; genişleme noktaları HS adım 4'te). **Kapandı (2026-10-14):** kapalı altyapı; açılış öncesi kontrol listesi aşağıda (MP) | H20 | L | ADR-062 |
| 9–14 | **M1–M6** modül taşımaları. **Kapandı (2026-10-15):** M1 ADR-065 (açık: sunucuda gVisor, §15.27), M2 ADR-061, M3 ADR-066, M4 ADR-067, M5 ADR-068, M6 ADR-069 | HS (M2 ayrıca H17; M3 ayrıca H20 — MCP yığını; M4 ayrıca H19; M6 ayrıca M1–M5) | M / L | M2: ADR-061; §8'e dokunan her aşama ADR ister |
| 15 | **M7** anayasa uyumu: harness `modules/harness`'ta, bütün süreçler `apps/`'te, kalıntılar (ADR-070, `docs/planlar/M7.md`). **Kapandı (2026-10-15)** | M6 | L | ADR-070 |
| ∥ | **F1** ön yüz yeniden yapısı. **Kapandı (2026-10-15):** `docs/planlar/F1.md` §7 | P0 | L | — |

- H18 ve H19, HS'nin sözleşmelerine dayanır: platform (denetim kaydı ve onay), harness (koşu), knowledge, studio.
- H19 ile H20 arasında döngü yoktur: H19, HS'de yazılan harness sözleşmesini kullanır; H20 o sözleşmenin arkasını
  yeniden yazar.
- E2E yalnızca TL isterse koşulur. H17, H20 adım 2 ve M6 için TL'ye önerilecek.

---

## 3. Aşamalar

### P0 — Süreç ve mandal hijyeni, anayasa eki 2 (S)

**Kapsam:**
- **Anayasa eki 2 (ADR-055 eki 2):** K3–K9 ve K12 anayasaya işlenir; §17'den 2, 3, 4, 5, 6, 7, 8 ve 11 silinir.
- **CI kapı denetimi (K3):** kapsam §10 ile birebir. CI üç şeyi denetler:
  - kayda (`docs/denetim/`) atıf;
  - plan commit'inde TL onay satırı;
  - plan SHA'sından sonra planın değişmemiş olması.
- **Mimari test delikleri:**
  - `FRAMEWORKS` listesine redis, arq, minio, simpleeval, yaml ve PIL eklenir;
  - domain katmanındaki `simpleeval` import'u adaptöre taşınır;
  - süreç kökündeki dosyalar ve `evals/` denetime girer.
- **Ön yüz 400 satır sınırı** (K8).
- **Tedarik zinciri:**
  - sandbox imajı hash ile kilitlenir;
  - Dockerfile taban imajları özetle sabitlenir;
  - squid kararlı bir etikete geçer;
  - npm `cn` paketi security incelemesinden geçer ve yerine yerel bir yardımcı yazılır.
- **Diğer:**
  - eksik healthcheck'ler;
  - ölü kod;
  - hata kodu eşlemeleri (`assistant_conflict`, `capacity_full`; `errors.test` koddaki kodları da tarar);
  - iki geniş `except`;
  - `simpleeval` için security değerlendirmesi.

**Hazır çözüm notu:** CI denetimi için bir GitHub Actions adımı ve bir pytest testi yeterli. Hash kilidi
`uv pip compile --generate-hashes` ile.

**Test:** yeni mandal testlerinin her biri önce kırmızı (ihlal varken), sonra yeşil.

**Bitti:** §15.11 ve §15.12 kapandı; CI kapı denetimi yeşil; anayasa eki 2 UYGUN aldı.

### H15 — MinIO'nun tamamen kaldırılması (S)

**Kapsam:**
- **Python istemcisi:** `minio` yerine aiobotocore, `ObjectStore` portunun arkasında. Değişen yerler:
  - portal: doküman deposu ve sandbox dosyaları;
  - ingest-worker;
  - agent-service: dosya deposu.
- **Bağlantı kurulumu:** tek bir altyapı yardımcısında (`hisar_core/objectstore.py`; B6'ya uyar, `CORE_INFRA`
  listesine eklenir). Süreç kapanırken bağlantı da kapanır.
- **Mimari test:** `FRAMEWORKS` listesine aiobotocore ve botocore eklenir.
- **Kurulum ve yedek araçları:** `mc` yerine `rc` (`rustfs/rc` imajı, özetle sabit); `objectstore-init` ve
  `backup-objectstore` servislerinde.
- **Adlar:** `infra/minio/` → `infra/objectstore/`; `MINIO_*` ortam değişkenleri → `OBJECTSTORE_*` ve
  `DOCUMENTS_STORE_*`.
- **Silinecekler:**
  - `infra/mc-image`;
  - `minio-eski` servisi;
  - yerel MinIO ve `mc` imajları;
  - `miniodata` volume'u: önce tar yedeği alınır, silme komutundan hemen önce TL'ye son kez sorulur.

**Hazır çözüm notu:**
- **aiobotocore:** aio-libs topluluğunun botocore üzerine yazdığı async sarmalayıcı. Apache-2.0, bakımı sürüyor
  (3.9.2, 2026-10-01). Risk: botocore'a sıkı sürüm bağı; yükseltmeler testle yapılır.
- **rc:** RustFS'in kendi komut satırı aracı, MIT/Apache lisanslı, henüz 1.0 öncesi. İmaj özetle sabitlenir.
- **Akış sağlama toplamı:** botocore'un belgelenmiş `request_checksum_calculation` ayarıyla yalnızca gerektiğinde
  açılır.

**Test:**
- gerçek RustFS'e karşı adaptör sözleşme testleri (testcontainers);
- olmayan nesne `None` döner, yetki hatası `StorageError` olarak gelir;
- compose testleri.

**Belge:** §8, §15.13, `kurulum` skill'i, docs/08, docs/18, ADR-028 eki.

**Bitti:** `grep -ri minio` yalnızca ADR tarihçesinde ve ayrılmış kiracı adlarında sonuç verir; dosya akışı canlı
ortamda denendi.

### H16 — Langfuse v4 (M)

**Kapsam:**
1. ClickHouse ve Langfuse veritabanı yedeklenir.
2. ClickHouse 24.10 → 26.4 yükseltilir.
3. Langfuse v4 kurulur. Yazma kipi **açıkça** `dual` olarak sabitlenir (varsayılan `events_only`); eski veri yeni
   tabloya doldurulur, sonra `events_only`'e geçilir.
4. LiteLLM'in Langfuse bağlantısı `langfuse_otel` geri çağrısına geçer.

**Hazır çözüm notu:** resmî v3 → v4 rehberi ve LiteLLM'in kendi OTel geri çağrısı. `turn_off_message_logging` içerik
yakalamayı kapatıyor (denetmen kaynakta doğruladı).

**Geri dönüş:** `events_only`'e geçmeden önce ClickHouse şeması rehberdeki yolla geri sarılabilir; geçtikten sonra
yalnızca yedekten dönülür.

**Test:** yerel bir çağrı yapılır, Langfuse API'sinden iz okunur ve şu doğrulanır:
- girdi ve çıktı alanları boş (§7.7);
- `run_id` etiketi var.

**Bitti:** v4 çalışıyor; izler içeriksiz; veri seti ve deney API'si erişilebilir.

### H17 — DBOS + psycopg 3; Arq'ın kaldırılması (L, ADR-056)

**Kapsam:**
- **1. Sürücü (K1):** önce yalnızca `postgresql+psycopg` (async) sürücüsüne geçilir; tam test takımı yeşile
  getirilir. DBOS ayrı bir adımda gelir.
- **2. DBOS kurulumu:** iki göç de DBOS'un kendi aracıyla yapılır, tabloların sahibi `hisar_owner`:
  - sistem tabloları: `dbos migrate --app-role hisar_app`;
  - transaction çıktı tablosu: `AsyncSQLAlchemyDatasource.migrate(..., application_role="hisar_app")`.

  Alembic `dbos` şemasına dokunmaz; `make migrate` önce Alembic'i, ardından bu iki komutu çağırır. Uygulamada
  `run_migrations=False`. Conductor ve dışarıya telemetri kapalı.
- **3. Veritabanı işi DBOS transaction'ıyla yapılır:**
  - `AsyncSQLAlchemyDatasource` bizim psycopg engine'imizle, bizim `async_sessionmaker`'ımızla ve **açıkça**
    `READ COMMITTED` ile kurulur (DBOS'un varsayılanı SERIALIZABLE).
  - **Kiracı bağlamı:** DBOS'ta oturum kurulumu için bir kanca yok (denetmen doğruladı). Bağlamı SQLAlchemy'nin
    belgelenmiş `after_begin` oturum olayı kurar: iş akışına kimlik olarak gelen `tenant_id` bir contextvar ile taşınır
    ve her transaction başında `set_config('app.tenant_id', …, true)` çalışır (olayın verdiği `Connection` ile).
    contextvar boşsa olay hata verir (kapalı kalır); kiracısız transaction açılamaz.
  - **Yama değildir:** bu SQLAlchemy'nin kendi olay mekanizmasıdır ve bugünkü `tenant_session` kodunun yerini alır.
  - Repository ve UoW, DBOS'un verdiği `AsyncSession` ile transaction'ın içinde çalışır.
- **Düz DBOS adımı:** yalnızca veritabanı dışındaki, idempotent çağrılar için kullanılır (gömme, LiteLLM, S3, SMTP,
  webhook).
- **İşi kuyruğa koyan taraf:** `Jobs` portu, adaptörü `DBOSClient.enqueue_in_transaction`. Async koddan `run_sync`
  köprüsüyle çağrılır. İş kimliği deterministiktir.
- **İş akışlarının geçiş dönemindeki yeri:** sahip modülün kodu bugün hangi süreç paketindeyse orada, **modül başına
  ayrı** bir dizinde durur (ör. `ingest_worker/workflows/knowledge/`, `ingest_worker/workflows/connections/`,
  `ingest_worker/workflows/conversations/`) ve §4'teki `workflows/` kurallarına uyar. Bu bir geçiş kaydıdır; §15'e
  "modül taşınınca `modules/<m>/workflows/` altına geçer" koşuluyla yazılır. **Durum (M5):** üçü de modüllerde
  (M2, M3, M5); `ingest_worker/workflows/` kalktı, süreç yalnızca bağlar.
- **§15.2'nin kapanışı:** §2'nin süreç listesine "ingest-worker: knowledge, connections ve conversations iş akışları"
  yazılır; `tests/test_modules.py`'deki `PROCESS_MODULES` **dizin düzeyinde** güncellenir: her `workflows/<modül>/`
  dizini yalnızca o modülün tablolarına erişebilir. Kod modül başına ayrıldığı için bu kuralı daraltmak değil,
  ayrımı test etmektir (§1.1 madde 5).
- **Kiracılar arası saklama işleri:** kiracı dizininden kiracılar okunur, her kiracı için ayrı bir DBOS transaction'ı
  (kendi kiracı bağlamıyla, RLS altında) açılır.
- **Süreçler:** yeni süreç açılmaz.

  | İş | Sahip modül | Süreç |
  |---|---|---|
  | Doküman alma | knowledge | ingest-worker |
  | Araç kataloğu | connections | ingest-worker |
  | Soru konuları, konuşma ve ek süpürmesi | conversations | ingest-worker |
  | Değerlendirme | studio (H19'dan sonra evaluation) | portal-api, süreç içi (bugünkü eval işçisi gibi) |
  | E-posta bildirimi | platform | portal-api, süreç içi |
  | Idempotency anahtarı ve denetim kaydı saklama süresi | platform | portal-api, süreç içi |
  | Webhook teslimi | harness | webhook-worker |
  | Koşu, checkpoint, dosya ve webhook kayıtlarının saklama süresi | harness | runs-worker |

  §2'nin süreç listesine portal-api'nin süreç içi DBOS işçisi notu eklenir.
- **Kurtarma ve sürüm (K11):** her kopya ayrı servis tanımı ve sabit `DBOS__VMID`; DBOS patching; süreç başına
  uygulama adı; kopya kaldırılmadan önce boşaltma.
- **Darboğaz önlemleri:**
  - kiracı başına bölümlü kuyruklar;
  - eşzamanlılık sınırları `limits.toml`'dan;
  - her iş türü için ayrı kuyruk;
  - DBOS için ayrı ve küçük bir bağlantı havuzu;
  - biten işler saklama süresi dolunca temizlenir;
  - Prometheus ölçümleri ve alarmları;
  - yük denemesi: 10 kiracı × 1.000 iş.
- **Arq kalkar:** Arq, onun Redis ACL kullanıcıları ve kendi yazdığımız süpürücü, kira ve tekrar kodu silinir. Redis
  yalnızca oturum, hız sınırı ve canlı istek kapıları için kalır.
- **Kısıt:** `webhook_retention_days` artık uygulanır.
- **Checkpoint saver'ın yeniden değerlendirilmesi:** psycopg 3'e geçiş, kendi saver'ımızı yazma gerekçelerinden birini
  ortadan kaldırıyor. Resmî `langgraph-checkpoint-postgres`'in Alembic ile kurulmuş, RLS + FORCE uygulanmış tablolarla
  ve kiracı ayarlı bağlantıyla çalışıp çalışmadığı kanıtıyla yazılır. Çalışıyorsa geçişi H20'de yapılır.

**Hazır çözüm notu:** DBOS'un denetmenin kaynak kodda doğruladığı yetenekleri kullanılır:
- async transaction ve izolasyon seçimi;
- engine ve `sessionmaker`'ı dışarıdan verebilmek;
- `enqueue_in_transaction` (aynı deterministik kimlikle iş zaten varsa mevcut kaydı döndürür, transaction bozulmaz);
- bölümlü kuyruk ve zamanlanmış iş;
- aynı executor kimliği ve uygulama adıyla kurtarma;
- patching ile sürüm geçişi (`patch_async`, `deprecate_patch_async`, üç adımlı yaşam döngüsü);
- `dbos migrate --app-role`.

**Yama değildir, çünkü:** iki ayrı sisteme yazmanın açığı kök nedeninden kapanıyor; süpürücü ve kira kodu siliniyor;
DBOS'un mekanizması bütünüyle kullanılıyor.

**Silinecek kendi kodumuz:**
- süpürücüdeki yeniden kuyruğa koyma;
- belge outbox'ı;
- 6 Arq adaptörü;
- koşu süpürücüsü;
- tekrar sayaçları.

Silinen satır sayısı teslimde raporlanır.

**Test:**
- `Jobs` sözleşme testi: aynı test hem sahte uygulamaya hem DBOS'a karşı koşar;
- RLS ve kiracı bağlamı DBOS transaction'ında;
- **§15.15 mandal testi:** DBOS'a yazılan hiçbir şeyde içerik ya da anahtar yok; iş akışı girdisi, adım çıktısı,
  hata, olay, ileti, akış ve **datasource transaction dönüş değerleri** (çıktı tablosu) dahil;
- kurtarma: işçi öldürülür, aynı `DBOS__VMID` ile yeniden başlar ve yarım kalan işi tamamlar;
- patch ile değişen iş akışında yarım kalan eski iş eski dalda tamamlanır;
- `after_begin` kiracısız transaction'ı reddeder;
- yük denemesi raporu.

**Anayasa:** §8 (Arq kalkar; DBOS ve psycopg "yürürlükte"; çekirdek satırı "asyncpg" → "psycopg 3": çekirdek sınıfı
değişikliği, ADR-056'da göç planıyla), §2 ve §7.9 (iki DBOS göçü: sistem tabloları `dbos migrate`, transaction çıktı
tablosu `AsyncSQLAlchemyDatasource.migrate`; ingest-worker'ın üç modülün iş akışlarını taşıması; portal-api'de süreç
içi işçi), §5 kira satırı ve
§6.1 Ç5 (canlı istek kapıları), §15.2, §15.15, §15.8'deki kira ifadesi, §17.9 ve §17.10. `workflows/` geçiş kaydı
§15'e yazılır. ADR-056.

**Bitti:** Arq import'u kalmadı; §15.2 ve §15.15 kapandı; yük eşiği geçildi.

### HS — Sözleşme katmanı, genel onay sözleşmesi, FK'lar (L, ADR-060)

**Kapsam:**
- **`contract.py` dosyaları:** platform, knowledge, studio, connections, sandbox ve **harness** için.
  - Harness sözleşmesi bugünkü koşu yolunu Agent Protocol biçiminde (asistan / thread / koşu) sarar; sahte araç ortamı
    `RunContext` içinde taşınır.
  - Harness sözleşmesinin **HTTP taşıması (B3)** da bu aşamada yazılır: H19'daki `eval-worker` ayrı süreçtir.
  - **Yer:** sözleşmeler `backend/modules/<m>/contract.py`'de (Protocol'ler, veri tipleri, olaylar). Geçici
    uygulamalar bugünkü süreç paketinin `adapters/` dizininde (ör. `portal_api/adapters/studio_contract.py`) ve yalnızca
    `dependencies.py`'de bağlanır. §15.9 testleri (`modules/*` için B2, katman yönü, boyut) sözleşme dosyalarına bu
    aşamada uygulanmaya başlar.
  - İlk uygulamalar bugünkü kodu çağırır. Bu sarmalama bir geçiş kaydıdır; §15'e "sözleşmenin arkası, modülün kendi
    M / H aşamasında taşınır" koşuluyla yazılır.
- **Tekrarlar kalkar:**
  - üç kopya `limits_db.py` → `platform.contract.TenantLimits`;
  - üç kopya `require_service` → tek fonksiyon;
  - studio kurallarının harness'taki kopyaları → studio sözleşmesi;
  - `OUTPUT_LIMIT` → connections sözleşmesi.
- **Genel onay sözleşmesi (platform):** `propose` / `decide`. Dört göz bayrakları ve `change_requests` buraya taşınır;
  studio ile connections arasındaki döngüsel bağımlılık kırılır. H18'deki kurum model açma onayı da bu sözleşmeyi
  kullanır.
- **Denetim kaydı sözleşmesi (platform):** modüller `audit_log`'a doğrudan yazmaz.
- **FK'lar (K2):** iş modülleri arasındaki FK'ların tam listesi çıkarılır ve kaldırılır; yerine olay + idempotent
  tüketici gelir. Sıra: önce tüketici, sonra FK kaldırma. `tenants` ve `users` FK'ları istisna olarak kalır.

**Test:**
- her sözleşme için aynı test hem sahte hem gerçek uygulamaya karşı;
- olay iki kez gelse de sonuç değişmez;
- silme sonrası tutarlılık.

**Anayasa:** §2 (onay tabloları platforma; platform çekirdeği FK istisnası), §15.1'in önkoşulu, §17.1; geçiş
kayıtları §15'e. ADR-060.

### H18 — inference modülü + dış modeller için genişleme noktası (M, ADR-057)

**Kapsam:**
- **Modül taşıması:** `backend/modules/inference/` altına; bu ilk taşınan modül olduğu için §15.9 testleri devreye
  girer. Taşınanlar:
  - `hisar_core/models.py`, `embeddings.py`;
  - fiyat servisi ve domain'i;
  - LiteLLM yönetim adaptörleri;
  - ops-api'deki fiyat ve model uçları;
  - `models-sync`.
- **a. Sağlayıcı kayıt defteri (yerel arka uçlar):** üreticideki arka uç `if/else`'i yerine kayıt defteri (Strategy):
  `ollama`, `vllm`. Dışa özgü alanlar (maliyet, para birimi, anahtar başvurusu) yazılmaz (K15).
- **c. Asistan model seçimi:** `ModelCatalog.available_models(tenant_id)` sözleşmesinden okunur; bugün yerel müşteri
  modellerini döner (K15).
- **g. Katalog dışı model:** `models-sync` uzlaştırıcıya döner ve zamanlanmış iş olarak çalışır. Kalan risk ADR'ye
  yazılır, security görüşü alınır.
- **Dış modeller kapalı, mekanizmayla:** `models.toml`'da `type = external` sağlayıcı tanımı **tamamen reddedilir**;
  üretici (`make models`) ve test kırılır, ana LiteLLM'de dış sağlayıcı modeli tanımlanamaz. Yerel modelin yedeğinin
  dış model olamaması (e) bu reddin içindedir. Ret, dış model açma kararında (anayasa değişikliği + ADR) kaldırılır.
- **b, d, f: §16'ya (K13, K15).** Kurum bazında açma, zorunlu maskeleme ve ayrı çıkış vekili bu aşamada yazılmaz.
  §7.13'e yazılır: dış model açma kararı b, d ve f'yi (bağlama yolu ve lisansı dahil) birlikte belirler ve ilk dış
  modelden önce kurar; o güne kadar dış sağlayıcı tanımı reddedilir.
- **Maskeleme (K14):** Presidio park edildi; kurum koruyucuları bugünkü hâliyle kalır.

**Hazır çözüm notu:** LiteLLM'in `models.toml`'dan üretilen yapılandırması ve takım model izinleri (bugünkü yol),
Strategy kayıt defteri; dış modele özgü hiçbir bileşen eklenmez.

**Yama değildir, çünkü:** dış modellerin kapalı durumu bir testle korunur; genişleme noktası sözleşmedir, kullanılmayan
özellik kodu yazılmaz.

**Test:**
- modül sözleşmesi (`available_models` kiracı parametresiyle, çapraz kiracı);
- kayıt defteri (iki yerel arka uç);
- uzlaştırıcı;
- `models.toml` doğrulaması: dış tür reddi (yerel yedek kuralı dahil).

**Anayasa:** §7.13'e "dış model açma kararı b, d ve f'yi birlikte kurar; o güne kadar dış sağlayıcı tanımı reddedilir";
§8 frontier satırı → "kapalı; açma koşulları §7.13, açık kalemler (b, d, f) §16"; §16 "Dış (frontier) modeller"
satırı → Bugün: "kapalı; genişleme noktası `ModelCatalog`; açık kalemler b, d, f", tetikleyici "kurum talebi + TL
kararı"; §15.5 kapanır; §15.10 a, c, e, g kapanır, b, d, f §16'ya taşınır. ADR-057.

### H19 — evaluation modülü (M, ADR-058)

**Kapsam:**
- **Modül:** `evaluation`; iş akışı portal-api süreç içi DBOS işçisinde (aşağıdaki iş tablosu; ayrı süreç toplu /
  otomatik değerlendirme gelince, H19 planı K2). Tabloları: `eval_cases`, `eval_runs`,
  `eval_results`, `assistant_mock_tools`.
- **Kara kutu:** modül yalnızca sözleşmeleri kullanır:
  - harness koşu sözleşmesi (HS'den, Agent Protocol biçiminde);
  - knowledge;
  - inference'ın `judge` rolü.
- **Yayın kapısı:** `latest_result(version_id)` sonucu döndürür, eşik karşılaştırmasını studio yapar. Bağımlılık
  denetimi `issues(assistant_id)` ile.
- **Taşınan değerlendirme okumaları:** `feedback_service`, `assistant_insights_service`, `assistants_service`.
- **`assistant_mock_tools` için hazır çözüm:** LangChain'in `LLMToolEmulator` ara katmanı değerlendirilir.
- **Kurum verisi:** yalnızca Postgres'te; Langfuse'a gitmez.
- **`evals/` iki katmanlı olur:**
  - ürün katmanı yalnızca HTTP API'yi kullanır;
  - bileşen katmanı bir bağlama noktasıdır: sözleşme, adaptör ve `dependencies` import edebilir; `services`,
    `domain` ve repository import edemez.
- **Ölçüm verisi:** değerlendirme setleri YAML olarak git'te kalır; sonuçlar Langfuse'un veri seti / deney özelliğine
  yazılır. JSON raporlar silinir, `.md` özetler kalır.

**Test:** sözleşmeler; yayın kapısı (çapraz kiracı); mandal testleri.

**Anayasa:** §2 (evaluation satırı, `eval-worker`), §11 (kodu `backend` yazar; set, eşik ve veto `ai-quality`'de),
§15.4, §16 tablosu. ADR-058.

### H20 — harness (L + XL, ADR-059)

1. **deepagents çıkar (L), davranış birebir aynı kalır:** `create_deep_agent` yerine
   `create_agent(..., middleware=[HisarMiddleware], checkpointer)`. `register_harness_profile`, `_FRAMEWORK_TOOLS` ve
   `deepagents` bağımlılığı kalkar. Testler değişmeden geçer.
2. **Çekirdek yeniden yapı (XL, §15.8):**
   - **Yapı (§6.1 Ç1–Ç7):** motor + bağlam + araç sağlayıcıları + ara katmanlar + olay akışlı girdi/çıktı.
   - **Hazır ara katmanlar:** karşılığı tam olan yerde kullanılır: `HumanInTheLoop`, `ModelRetry`, `ModelFallback`,
     `ToolCallLimit`, `ToolRetry`. Tur sınırında araçsız cevap için `ModelCallLimitMiddleware`, araç hatası için
     `ToolErrorMiddleware` incelenir. Karşılığı olmayan davranış kendi ara katmanımızda kalır; kanıtı planda yazılır.
   - **Araç yürütme:** ToolNode'u atlayan yürütme yolu kalkar (Ç1, Ç2).
   - **MCP:** `langchain[mcp]` (beta; risk planda yazılır). M3'teki sunucu tarafıyla aynı MCP yığını kullanılır.
   - **Onay:** `ApprovalScope` yerine LangGraph alt çizge ad alanları (§15.14).
   - **Kalıcılık:** DBOS iş akışı ile LangGraph checkpointer'ın hangisinin neyi kalıcı kıldığı yazılır, "yama
     değildir" gerekçesiyle. H17'deki checkpoint saver değerlendirmesinin sonucu burada uygulanır.
   - **Koşu kaydı:** `api_runs` ile `assistant_runs` birleşir; dayanıklı çalıştırma DBOS ile; HS'deki harness
     sözleşmesinin arkası yeniden yazılır.
   - **API:** `POST /v1/runs` Pydantic şemaları ve `Idempotency-Key` alır.
   - **Kod:** `agent_runner.py` parçalanır.
   - **Sınırlar:** başka modüllerin tablolarına erişim sözleşmelere geçer (§15.1); harness uçları harness
     router'ına taşınır (§15.3).
   - **Ölçüm:** H19 takımıyla önce ve sonra ölçülür; tam E2E TL'ye önerilir.
   - **Değerlendirmenin kayıtlı yanıtları (H19, ADR-058):** `RecordedMcpTools` yerine LangChain `wrap_tool_call`
     ara katmanı (aynı deterministik eşleşme); `LLMToolEmulator` kipi §16'da, istenirse aynı kancayla.
   - **Değerlendirmenin asistan çağrısı (H19, §15.23; TL 2026-10-14):** platform anahtar sözleşmesi (kurumun kısa
     ömürlü çağrı anahtarı ve dakikalık sınır; bugün portal-api `ChatService`'te) yazılır; evaluation'ın
     `AssistantProbe` portu harness `Runs` ile uygulanır. Değerlendirme portal-api'ye bağlı kalmaz.
   - **`evals/harness` (§15.18):** ölçüm ajanı yeni çekirdeğin bağlama noktasıyla (sözleşme / adaptör) kurar;
     `agent_service.domain.caller`, `services.gateway_model`, `services.harness` import'ları taban listesinden silinir.

3. **Agent Protocol'ün kalanı (AP'den taşındı, TL 2026-10-13: "B"; LangGraph'ın kendi yöntemi):**
   - Thread durumu ve geçmişi LangGraph checkpointer'ından (`thread_id` = conversations thread'i); onayda durma
     `interrupt()` + `HumanInTheLoopMiddleware`, devam `Command(resume)`.
   - Akış `graph.astream(stream_mode=…)` (`messages`, `updates`, `values`, `custom`); HS 4c kodlayıcısının yerine.
   - Thread'de koşu, arka plan koşusu (DBOS; bölüm = thread, `multitask_strategy` reject / enqueue), iptal, join,
     yeniden bağlanma (K-B: metin parçalarının saklanması TL kararı), thread silinince çalışan koşunun iptali.
   - `/v1/runs` arka plan kuyruğu Arq'tan DBOS'a (anahtar koşu kaydında şifreli; §15.13).
   - Koşu başına webhook (yalnızca kayıtlı adres), müşteriye `/agent` ile açma, isteğe bağlı son kullanıcı ölçümü
     (`metadata.user_id` / `user`; TL kararı, AP.md). Dışarı açılınca `evals/assistants` isteğe bağlı olarak
     `/runs/wait` ile de ölçer (H19).

**Anayasa:** §8 (deepagents kalkar; `langchain[mcp]` eklenir), §14'e ADR-041 notu, §15.1, §15.3, §15.8, §15.14.
ADR-059.

### MP — Ajan pazaryeri, kapalı altyapı (L, ADR-062)

Yapılan (`docs/planlar/MP.md` §16): `marketplace` modülü ve şema (göç 0058), paket biçimi ve operatörün yayımı
(`make package-publish`), asimetrik mühür, katalog ve kurulum sözleşmesi + owner/admin uçları, harness'in `agent:`
kaynağı (değerler talimata, bağlantıya, koleksiyona), mühürlü ajanın gizliliği (adımlar, thread durumu), kaldırma
olayı, talimat koruması ve kanarya. `marketplace_enabled` hiçbir kurumda açık değil (ANAYASA §15.26).

**Açılış öncesi kontrol listesi** (tetikleyici: pazaryerinin ilk kurumda açılması, TL kararı; ANAYASA §16):
1. Portal: pazaryeri ekranı, kurulu ajanın sayfası, şemadan üretilen yapılandırma paneli (F1 ile; sihirbazın panele
   geçişi dahil).
2. Kurulu ajan gömmede, portal sohbetinde ve değerlendirmede (MP adım 4 D4); değerlendirmede yalnızca soru, cevap,
   skor.
3. Kendi şablonlarımızın Hisar yayıncısının `open` paketlerine taşınması (K5'in ilk hâli) ve `open` paketin kuruma
   çatallanması.
4. Sızdırma: çıktı koruyucusunda talimata benzerlik denetimi, sızdırma ölçüm seti (`evals/`) ve eşik; eşiği
   geçmeyen paket yayımlanmaz (MK3'ün açılış kısmı). Çeviri / özet yoluyla kalan risk partner sözleşmesine.
5. Operatör konsolunda paket yönetimi ekranı (görünürlük, kurum seçimi, kitle).
6. Partner sözleşmesi (kalan sızdırma riski; onay kartında yazma aracının adı ve argümanları görünür, `hide_tools`
   pakette de) ve partner portalı kararı (K3 b).
7. Kurulu ajanın canlı model denemesi: mühürlü adımlar, thread durumu ve kanarya gerçek modelle (MP 4b / 5'te
   kurumun günlük anahtar sınırı nedeniyle yalnızca birim testle doğrulandı).

### M1–M6 — Modül taşımaları

Her taşımada ortak kurallar:
- kod §4 yapısına taşınır, modülün kendi UoW'si olur (§15.7);
- taban listesinden satırlar silinir; dosya yolunun değişmesi yeniden adlandırma sayılır;
- 300 satırı aşan dosyalar bölünür;
- davranış korunur;
- geçici `workflows/` dizini `modules/<m>/workflows/` altına taşınır;
- yeni çerçeve ya da kütüphane `FRAMEWORKS` listesine eklenir.

| Aşama | Kapsam | Ek iş |
|---|---|---|
| **M1 sandbox** (L; **yapıldı 2026-10-15, ADR-065**, `docs/planlar/M1.md`) | `sandbox_service`, `sandbox_net`, izin listesi uçları | **Kubernetes:** k3s (Compose) + agent-sandbox tam (denetleyici, SDK, `sandboxd`); çok kopya ve kurum sayacı Kubernetes'te (claim + kota; `Lease` gerekmedi). Kalıcı alan claim'in diski; süpürme sandbox modülünde.<br>**`sandbox-egress`:** squid değerlendirildi, kendi vekilimiz kümede kaldı (K2).<br>İlk `apps/` bileşimi kuruldu. Açık: sunucuda gVisor doğrulaması (ANAYASA §15 madde 27). |
| **M2 knowledge** (L; **yapıldı 2026-10-15, ADR-061**, `docs/planlar/M2.md`) | `documents`, rag-service, ingest-worker, portal uçları | `modules/knowledge` (domain, servisler, adaptörler, iş akışları), süreç `apps/rag_service`.<br>**`VectorIndex`** (§15.6 kapandı).<br>**Genel RAG API'si** rag-service'te (K1 a: koleksiyonda API erişimi, K2 a).<br>**"Arama dene"** kurumun anahtarıyla (§15.16 kapandı).<br>**`evals/`** knowledge'ı adaptör ve bağlama noktasıyla kullanır (§15.18'in M2 payı kapandı). |
| **M3 connections** (L; **yapıldı 2026-10-15, ADR-066**, `docs/planlar/M3.md`) | api-bridge, MCP/API uçları, `api_tools`, `tool_rules`, `patterns`, `mcp_rpc` | `modules/connections` (domain, servisler, adaptörler, iş akışları, api); süreç `apps/api_bridge`.<br>**MCP sunucusu:** resmî `mcp` SDK'sı (K1 a; fastmcp ve `from_openapi` gerekmedi — dönüşümümüz güvenlik kurallarıyla kaldı).<br>**LiteLLM takım izni** DBOS iş akışıyla.<br>**`evals/tools`** sözleşmedeki `tool_text`'i kullanır. |
| **M4 studio** (L; **yapıldı 2026-10-15, ADR-067**, `docs/planlar/M4.md`) | `assistants_service` bölünür; `assistants`, `skills` taşınır | `modules/studio` (domain, servisler, adaptörler, portlar); **sözleşme paketi** `modules/studio/contract/`.<br>**Servis üçe bölündü:** tanım, yayın, görünüm (avatar + gömme ayarı).<br>Studio portları modülde, router şemaları `studio_schemas.py`.<br>**`AssistantFacts`** studio'da (§15.24 kapandı); connections asistan adlarını `AssistantSlugs` ile alır.<br>§15.5 kapandı (`hisar_core`'da iş kavramı yok). |
| **M5 conversations** (M; **yapıldı 2026-10-15, ADR-068**, `docs/planlar/M5.md`) | sohbet, ekler, geri bildirim, içgörüler | `modules/conversations` (sözleşme paketi, domain, servisler, adaptörler, iş akışları); sohbet çağrısı da modülde.<br>**K1 a:** saklanan metnin maskelenmesi `StorageMasker` portuyla (uygulama portalda, M6'da platforma).<br>Router'daki UoW kalktı; tek yükleme işlevi (`uploads.single_file`); `keep_raw` → `upload` / `upload_for_sandbox`.<br>conversations SQL'i studio / knowledge tablolarına JOIN yapmıyor (B1). |
| **M6 platform + bileşim** (L; **yapıldı 2026-10-15, ADR-069**, `docs/planlar/M6.md`) | `apps/portal_api`, `apps/ops_api` | Süreçler `apps/` altında (router ve şemaları `api/<modül>/`, bağlama `wiring/`, görünümler `views/`, K2 a).<br>**Platform modülü**; webhook ve dosya indirme harness'te; iş akışları modüllerde.<br>**Tek UoW kalktı** (K3 a: ortak işlem, modül birimleri, dar okuma sözleşmeleri).<br>**Giriş birleşti** (tek servis + iki politika).<br>**dnspython** (K4 a).<br>§15.4, 7, 9, 18, 21 kapandı. |

### F1 — Ön yüz yeniden yapısı (L; **yapıldı 2026-10-15**, `docs/planlar/F1.md`)

- 400 satırı aşan 12 dosya bölünür.
- `features/analytics`, `features/conversations` ve `features/models` dizinleri açılır.
- React Query yalnızca `api.ts` ve `hooks.ts` içinde kullanılır.
- Her parça `portal-screen` akışıyla tarayıcıda doğrulanır.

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
| 8 | H20 (kira ifadesi H17'de düzeltilir) |
| 9 | H18, H19, M1–M6 |
| 10 | H18 (a, c, e, g); b, d ve f §16'ya |
| 11, 12 | P0 |
| 13 | H15, H17, H20 (maskeleme satırı P0'da K14 ile §8'den düşer) |
| 14 | H20 |
| 15 | H17 |

Plan sırasında açılan geçiş kayıtları (HS sarmalamaları, `workflows/` geçici yeri) kendi kapanış aşamalarında (M1–M6,
H20) kapanır.

**§17 maddesi → karar → işlendiği aşama:**

| §17 | Karar | Aşama |
|---|---|---|
| 1 | K2 | HS |
| 2 | K6 | P0 |
| 3 | K7 | P0 |
| 4 | K8 | P0 |
| 5 | K9 | P0 |
| 6 | K3 | P0 |
| 7 | K4 | P0 |
| 8 | K5 | P0 |
| 9 | K1 | H17 |
| 10 | K11 | H17 |
| 11 | K12 | P0 |

## 5. Riskler

| Risk | Önlem |
|---|---|
| psycopg 3 geçişi | Önce yalnızca sürücü değişir, tam test takımı yeşile getirilir. |
| `rc` 1.0 öncesi; aiobotocore botocore'a sıkı bağlı | Sürüm sabitlenir, yükseltme testle yapılır. |
| Langfuse v4 | Yedek alınmadan başlanmaz; `events_only` geçişinden sonra dönüş yalnızca yedekten. |
| `langchain[mcp]` beta | H20 planında sabit sürüm ve geri dönüş koşulu yazılır. |
| HS sarmalamalarının uzun kalması | §15'teki kaldırma koşulu ve denetmenin düzenli denetimi. |
| Her aşamanın kapılardan geçme yükü | Küçük işler tek planda toplanır. |
