Sonuç: DÜZELTİLMELİ (YÜKSEK var)

Kapsam: commit 56c2a75d, plan `docs/planlar/GS.md` sürüm 3 @ 940f3cb1, adım 2c (kayıt `docs/denetim/2026-11-27-gs-tasarim-3.md`, UYGUN).

## Bulgular

[YÜKSEK] Yeni DB testleri oturum boyu süren kiracıda artık bırakıyor; mevcut iki test kırılıyor (tam koşu ve CI kırmızı)
Dosya: backend/tests/db/test_call_outcome_webhook.py:446-473 (`test_call_outcome_is_delivered_once_without_content`, `test_run_deliveries_stay_non_unique`)
Sorun: `tenants` fikstürü oturum boyu sürüyor (`tests/fixtures/db.py:287`). İki test acme kiracısında `tenant_webhooks` satırları açıyor (ikisi `run.completed` abonesi) ve DBOS istemcisiyle `harness.webhook` kuyruğuna üç `wh:<id>` işi koyuyor, sonra hiçbirini silmiyor. pytest dosyaları sırayla koşuyor (karıştırma eklentisi yok), bu yüzden etkilenen iki dosya bu testlerden sonra geliyor ve kırılıyor. Kendim doğruladım:
- `pytest -p no:randomly tests/db/test_call_outcome_webhook.py tests/db/test_tool_catalog.py tests/db/test_workflows.py` → çıkış 1, "2 failed, 14 passed":
  - `test_tool_catalog.py:79` `(webhook_id,) = await hooks.subscribers(acme, "run.completed")` → `ValueError: too many values to unpack`.
  - `test_workflows.py:168` `assert sender.sent == 1` → `5 == 1`. Kuyrukta kalan işler test işçisi tarafından gönderiliyor.
- Yeni dosya çıkarılınca aynı iki dosya: çıkış 0, "12 passed".

Raporda geçen "533 test" bu sırayı kapsamıyor (§9, §13: tam takım yeşil olmalı).
Çözüm: Testler açtıkları adresleri `try/finally` içinde silsin. `DELETE FROM tenant_webhooks WHERE id IN (...)` yeterli: FK `ON DELETE CASCADE` teslim satırlarını da siler, kuyrukta kalan iş de `deliver` içinde `skipped` döner. Göç testi (satır 90) bunu zaten yapıyor. Diğer seçenek: bu dosyaya özel, ayrı bir kiracı. Düzeltmeden sonra üç dosyayı birlikte koş.

[YÜKSEK] Plandaki "deneme teslimi yeni olayı da kapsar" kalemi yapılmamış
Dosya: backend/modules/harness/services/webhooks.py:81-90; plan GS.md satır 156 (2c dosya listesi, "testler (deneme teslimi yeni olayı da kapsar)") ve sürüm 3 notu "deneme teslimi testi"
Sorun: Deneme teslimi hâlâ adresin olay listesine bakmadan hep `run.completed` gövdesi gönderiyor. Yalnızca `voice.call.outcome_recorded`'a abone olan müşteri deneme düğmesine basınca abone olmadığı bir olayı alıyor; bunu kapsayan test de yok. Plan kapsamındaki bir test kalemi eksik (§13, §9).
Çözüm: Planın istediği davranışı sabitle: ya deneme, adresin abone olduğu ilk olayın gövdesini göndersin (sonuç için `data: {"call_id": "test", "test": true}`), ya da bugünkü davranış bilerek korunuyorsa bunu sınayan bir test ve docs/03'te bir satır olsun. Hangisinin seçileceği açık değilse planner / TL'ye sor. Kodla sessizce karar verme.

[YÜKSEK] Dış olay adı için public-api-engineer onayının izi yok
Dosya: backend/modules/harness/domain/webhook.py:14; docs/03-api-sozlesmesi.md:1005-1010
Sorun: Plan §6 "Olay adı (dış) `voice.call.outcome_recorded` … public-api-engineer onayı" diyor. Tasarım kaydının 15. maddesi de adın "public-api-engineer onayıyla" sabitlenmesini istiyor. Müşteriye giden webhook gövdesi (`type`, `id`, `data`) dış sözleşme. Commit iletisinde, `docs/denetim/` altında ve `tl-karar-gs-ana-oturum` kaydında bu olay için bir onay kaydı bulamadım. O kayıt yalnızca "adım 4 dış API" için public-api-engineer'ı anıyor. Rol tanımım gereği bu YÜKSEK (§11 Yetki).
Çözüm: public-api-engineer'a ad, gövde biçimi ve docs/03 metni için onay sor. Onayı kayda ya da düzeltme commit'inin iletisine yaz. Onay daha önce alındıysa kayıt yolunu göster.

[ORTA] Yeniden deneme politikası adlı sabit yerine satır içi sayılarla yazılmış
Dosya: backend/modules/harness/workflows/webhook.py:32
Sorun: `@DBOS.step(..., retries_allowed=True, interval_seconds=5, max_attempts=6)` yazılmış, `backoff_rate` örtük (DBOS varsayılanı). Depoda dayanıklılık sabitleri `hisar_core/durable.py:69-80` (`StepRetry`) içinde. `RETRY_OUTBOX`'ın açıklaması tam olarak "Olay kutusu tüketicisi" ve emsalleri `connections/workflows/events.py:28` ile `team.py:28`. Bu, §4.2'ye ve ANAYASA §13 S-kuralına ("işletim sayıları adlı") aykırı. Ayrıca toplam pencere ~2,5 dakikaya iniyor, öteki olay tüketicilerinde ~5 dakika.
Çözüm: `@DBOS.step(name="_open_call_outcome", **RETRY_OUTBOX)`.

[ORTA] Bildiricinin DBOS istemcisi kapanışta kapatılmıyor
Dosya: backend/apps/agent_service/wiring/webhooks.py:22; backend/apps/agent_service/webhook_worker.py:33-35
Sorun: `build_webhook_notifier` kendi `JobsClient`'ını kuruyor (bağlantı havuzlu motor), ama `run_worker(..., cleanup=deliverer.aclose)` bu istemciyi hiç kapatmıyor. Emsal `runs_worker.py:79`: `state.jobs_client.destroy()` cleanup içinde. Kapanışta bağlantı açık kalıyor.
Çözüm: İstemciyi `main` içinde kur. `build_webhook_notifier` istemciyi parametre olarak alsın. Cleanup hem `deliverer.aclose()` hem `jobs.destroy()` çağırsın.

[ORTA] `WebhookWorkflows` içinde `notifier` isteğe bağlı; yanlış bağlama hatası çalışma anına ve yeniden denemeye kayıyor
Dosya: backend/modules/harness/workflows/webhook.py:28-35
Sorun: `notifier: WebhookNotifier | None = None`. Tek kurulum yeri (`webhook_worker.py:34`) değeri hep veriyor. Bağlanmazsa hata bağlamada değil, ilk olayda çıkıyor: `RuntimeError` alt kez yeniden deneniyor ve olay ERROR'a düşüyor (§4.2.5: gereksiz `None`, hızlı hata yok).
Çözüm: Parametreyi zorunlu yap, `None` dalını kaldır. Testte `fresh(WebhookWorkflows, deliverer, notifier)` ile ver.

[ORTA] Portal tarafında yeni olayla adres açma API'den test edilmemiş
Dosya: backend/apps/portal_api/api/harness/schemas.py:102-103; backend/tests/portal_api/api/test_webhooks_api.py
Sorun: `WebhookIn.events` (`Literal`, `max_length=4`) ve DB CHECK değişti. DB testi satırı doğrudan SQL ile yazıyor, `POST /tenants/me/webhooks` yolunun yeni olayı ve dört olaylı listeyi kabul ettiği hiç sınanmıyor (§9: değişen kısım test edilir).
Çözüm: Mevcut API testine bir vaka ekle: `events: ["voice.call.outcome_recorded"]` → 201 ve yanıtta olay. Mümkünse bilinmeyen olay → 422 de.

[DÜŞÜK] Gövde kimliğinin türetimi plandaki formülden farklı
Dosya: backend/modules/harness/domain/webhook_delivery.py:269
Sorun: Plan `evt_<uuid5(source_key)>` diyor, kod `uuid5(NAMESPACE_URL, f"hisar:{event}:{source_key}")` kullanıyor. Özellik aynı (deterministik, denemeler arasında aynı) ama metin plandan ayrılıyor.
Çözüm: Kod ya da plan metni hizalansın; değişikliğe gerek yoksa teslim notunda bir satır yeter.

## Sorulan konular: değerlendirme

- **Tekilleştirme güvenli mi:** Evet.
  - `ON CONFLICT (tenant_id, webhook_id, event, source_key) WHERE source_key IS NOT NULL DO NOTHING`, kısmi tekil dizinle doğru eşleşiyor.
  - NULL `source_key` hiç çakışmıyor, yani `run.*` eskisi gibi; test 2 bunu doğruluyor.
  - Teslim kaydı ve teslim işi aynı işlemde yazılıyor; çakışmada iş açılmıyor.
  - Eşzamanlı iki ekleme dizin kilidinde sıraya giriyor. DBOS iş kimliği `evt:<ad>:<anahtar>:<iş akışı>` zaten çift tüketimi engelliyor, dizin ikinci savunma hattı.
  - Döngü yarıda düşerse yeniden denemede önceki adresler `None` dönüyor, eksik adresler ekleniyor. Dönen sayı yalnızca son denemenin sayısı, ama bilgi amaçlı.
  - `Idempotency-Key` `payload.id`'den geliyor (`webhook_service.py:89`), denemeler arasında aynı.
- **DBOS yeniden deneme:** Adım düz bir `@DBOS.step` ve veritabanına yazıyor. İdempotent, ama bkz. "Denetmene" 1. Altı deneme bitince iş akışı ERROR'a düşüyor; `hisar_jobs_failed_recent` ölçüsü bunu görüyor, yani sessiz değil. Adımdan çıkan istisna DBOS'a hata metni olarak yazılıyor (SQL hatasında deyim ve parametreler). Parametreler yalnızca kimlik ve içeriksiz gövde (bkz. Doğrulanamayan risk).
- **Çok kiracılık:** Sorun bulmadım. `subscribers` ve `add_delivery` `tenant_session` içinde çalışıyor ve `tenant_id`'yi açıkça süzüyor. Tekil dizin `tenant_id` ile başlıyor. Kurum kimliği olay argümanından geliyor (§2 kuralı).
- **İçerik:** Gövde yalnızca `call_id` taşıyor (§7.7), test bunu sınıyor.
- **2b reviewer notları:** `ON_CALL_OUTCOME` ve `WORKFLOW_CLASSES` satırı eklenmiş. `source_key` iç addan, olay listesi dış addan kuruluyor. Argüman sırası `test_voice_events.py` ile sabitlenmiş. Üçü de karşılanmış.

## 2d için eksik / dikkat

1. `apps/voice_service/dependencies.py:40` içindeki `WORKFLOW_CLASSES = {**PLATFORM_WORKFLOWS, **VOICE_WORKFLOWS}` harness eşlemesini içermiyor. Voice-worker istemcisi `ON_CALL_OUTCOME → WEBHOOK_CLASS` satırını tanımazsa `DbosJobs.enqueue` `LookupError` verir ve analiz işlemi geri alınır. 2d'de harness eşlemesi ya da bu satır eklenmeli; `test_workflow_wiring.py::test_every_workflow_a_process_can_enqueue_is_mapped` bunu kapsıyor olmalı.
2. Abonelik `Subscription(CallOutcomeRecorded.NAME, WEBHOOK_APP, WEBHOOK_QUEUE, ON_CALL_OUTCOME)` olmalı. `WEBHOOK_QUEUE` bölümsüz, bölüm anahtarı gerekmiyor.
3. Dağıtım sırası: webhook-worker, yeni iş akışıyla voice-worker'dan önce ya da onunla aynı anda güncellenmeli. Yoksa olay işleri, onları tanımayan eski işçide bekler.
4. **Süreç:** Çalışma ağacında 2d zaten başlamış: commit'lenmemiş `backend/migrations/versions/0114_gs_voice_call_outcomes.py`, `modules/voice/domain/call_outcome.py` ve voice değişiklikleri var. Plan ve ADR-098 ek 5 madde 2 "bağımlı adımdan önce reviewer" diyor. Bu incelemedeki YÜKSEK bulgular kapanmadan 2d commit'lenmemeli. Not: test koşum bu commit'lenmemiş 0114'ü de yükledi. Kırılan iki test 0114'ten bağımsız; yeni test dosyası çıkarılınca geçiyorlar.

## Denetmene

1. **Düz adımda veritabanı yazımı:** `_open_call_outcome` düz bir DBOS adımı ve teslim kaydı yazıp iş kuyruğa koyuyor. ANAYASA §8 "veritabanı işi DBOS transaction'ıyla; düz DBOS adımı yalnızca veritabanı dışı idempotent çağrı için" diyor. Emsal var (`deliver_webhook._attempt` de düz adımda yazıyor) ve işlem tekil dizinle idempotent, ama §8 metniyle uyumu denetmenin kararı.
2. **Sapma 1 (göç numarası):** Ekip kuralı planda sabit ad ve yolu yönetici kapanış yetkisinin dışında tutuyor; plan `0114_gs_webhook_source_key` ve voice `0113` adlarını sabitlemiş. Gerekçe makul: 2c → 2d sırası doğrusal bir zincir istiyor. Revizyon kimlikleri keyfî metin olduğundan plandaki adlar da mümkündü, ama kafa karıştırırdı. Onay denetmen / TL'de olmalı, yalnızca teslimde raporlamak yetmez.
3. **Sapma 2 (`contract/jobs.py`):** Zorunlu bir ek. `WORKFLOW_CLASSES` eşlemesi orada duruyor ve `test_workflow_wiring` bunu istiyor. Sahibi aynı modül ve TL istisnası `backend/modules/harness` yolunu kapsıyor. Bence kabul edilebilir; dosya listesine eklenmesi denetmenin kararı.

## Koşulan testler

- `uv run --frozen pytest -q -p no:randomly tests/db/test_call_outcome_webhook.py tests/db/test_tool_catalog.py tests/db/test_workflows.py tests/contracts/harness/test_voice_events.py` → çıkış 1, "2 failed, 14 passed" (`test_tool_catalog.py::test_webhook_record_suspends_after_failures`, `test_workflows.py::test_webhook_delivery_is_queued_with_its_record_and_delivered`). Yeni dosyanın üç testi ve sözleşme testi geçti.
- Karşılaştırma: `uv run --frozen pytest -q -p no:randomly tests/db/test_tool_catalog.py tests/db/test_workflows.py` → çıkış 0, "12 passed".
- `uv run --frozen ruff check .` → çıkış 0.
- `uv run --frozen alembic heads` → `0114 (head)`, tek baş. Bu, commit'lenmemiş voice göçünü de içeriyor; commit'teki HEAD için 0113.
- Tam takım, ön yüz kapıları, pyright, openapi, `tl_approval.py`: koşulmadı. Hedefli inceleme; yazanın raporundaki kapıları tekrar etmedim. Tam koşu, kırılan iki test düzeltildikten sonra teslim kapısından önce koşulmalı.

## Doğrulanamayan risk

- **Kuyruk paylaşımı:** `harness.webhook` kuyruğu `worker_concurrency=10` ve teslim iş akışları yeniden deneme beklemesinde dayanıklı uykuda kalıyor. Çöken bir müşteri adresi yuvaları doldurursa görüşme sonucu tüketicisi de kuyrukta bekler. Sorun eskiden vardı, bu değişiklik etkisini büyütüyor. Ölçemedim.
- **DBOS'taki hata metni:** Altı deneme tükenince DBOS'a yazılan hata metni (SQLAlchemy deyimi ve parametreler) yalnızca kimlik ve içeriksiz gövde taşıyor gibi görünüyor (§2 kuralı). DBOS 3.2'nin bu metni hangi alanlarda tam sakladığını doğrulamadım. `test_workflows.py`'deki `_dbos_text` deseniyle bir kontrol eklenebilir.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcome_webhook.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/workflows/webhook.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/webhooks.py
- /Users/salihyakici/Documents/hisar/backend/apps/agent_service/wiring/webhooks.py
- /Users/salihyakici/Documents/hisar/backend/apps/agent_service/webhook_worker.py
- /Users/salihyakici/Documents/hisar/backend/apps/voice_service/dependencies.py
- /Users/salihyakici/Documents/hisar/backend/hisar_core/durable.py
