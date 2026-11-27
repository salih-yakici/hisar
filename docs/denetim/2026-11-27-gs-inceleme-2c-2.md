Sonuç: DÜZELTİLMELİ (YÜKSEK var)

Kapsam: 7ac68250, plan `docs/planlar/GS.md` sürüm 5 @ 25c213e6, kayıt `docs/denetim/2026-11-27-gs-tasarim-5.md` (UYGUN). Diff 11 dosya. Hepsi plandaki 2c dosya listesinde ve 5. tur kaydının 1. notunda. Sahiplik: harness, agent_service ve test yolları agent-engineer'ın; commit'te yönetici yazdığı için `TL istisnası:` satırı var (K1 kaydı). Kapsam dışı değişiklik yok. Yeni bağımlılık yok.

Sorduğun dört konu kısaca:
- **Transaction'da hata olursa:** DBOS yalnızca geçici Postgres hatalarında (bağlantı, serileştirme) transaction'ı süresiz, artan beklemeyle yeniden dener. Öteki her hatada transaction geri alınır, hata adım sonucu olarak yazılır ve iş akışı ERROR'da kalır. Yeniden deneme yok (`.venv/.../dbos/_datasource.py:422-540`). Eskiden `RETRY_OUTBOX` her hatayı 6 kez deniyordu. Bunun somut sonucu YÜKSEK 1.
- **`_jobs` modül değişkeni:** üretimde güvenli. Ayrıntı DÜŞÜK 5'te.
- **Sessiz hata:** YÜKSEK 1 ve ORTA 3.
- **Test kalitesi:** ORTA 4 ve DÜŞÜK 6.
- 2d için kalanlar en altta.

[YÜKSEK] Adres silinmesiyle yarış, görüşme sonucunu bütün abonelerden kalıcı olarak düşürüyor
Dosya: backend/modules/harness/workflows/webhook.py:31-43, backend/modules/harness/adapters/pg_webhooks.py:19-25
Sorun:
- Transaction `READ COMMITTED`. `subscriber_ids` adresleri kilitsiz okuyor, sonra her adres için `INSERT INTO webhook_deliveries` yapılıyor.
- Okuma ile yazma arasında kurum yöneticisi bir adresi silip commit ederse, o adresin INSERT'ü yabancı anahtar ihlaline düşüyor. Yabancı anahtar `FOREIGN KEY (tenant_id, webhook_id) REFERENCES tenant_webhooks ... ON DELETE CASCADE`, `migrations/versions/0041_tool_catalog_webhooks.py:87`. Bu bir `IntegrityError` ve DBOS'un geçici hata listesinde yok.
- Sonuç: bütün transaction geri alınıyor, `on_call_outcome` ERROR'da kalıyor. O görüşmenin sonucu silinmeyen öteki abone adreslere de hiç gitmiyor.
- Yalnızca `hisar_jobs_failed_recent` göstergesi görüyor; elle yeniden başlatılmazsa olay kayıp.
- Eski `RETRY_OUTBOX` adımı ikinci denemede silinen adresi listelemeyip başarırdı. Bu davranış kaybı yeni (§4.2.6, ADR-100 "olay kaybolmaz").
Çözüm: tüketicinin okuması satırları silinmeye karşı kilitlesin. `subscriber_ids`'e tüketici için `FOR KEY SHARE` ekle (ya da ayrı bir kilitli sorgu yaz): silme transaction'ın sonunu bekler, INSERT güvende kalır. Hangisi seçilirse seçilsin, "seçimden sonra adres silinir" senaryosunu DB testiyle sabitle.

[YÜKSEK] Dış olay adı ve gövde için public-api-engineer onayı hâlâ yok (önceki 2c YÜKSEK 2 açık)
Dosya: docs/03-api-sozlesmesi.md (webhook bölümü), backend/modules/harness/domain/webhook.py:19-26
Sorun:
- Bu commit dış yüzeye iki şey daha ekliyor: deneme teslimi artık `voice.call.outcome_recorded` türünde gövde gönderiyor (`data: {call_id: "test", test: true}`), docs/03 metni de değişti.
- `docs/denetim/` altında onay kaydı yok; commit iletisinde de onay satırı yok. Kayıtlar: gs-inceleme-2c, gs-tasarim-2..5, tl-karar-gs-adr-yazari, tl-karar-gs-ana-oturum.
- Plan bunu 2c'nin kapanış şartı olarak koyuyor (sürüm 4, §6). Kural: §11 Yetki, ADR-095.
Çözüm: public-api-engineer'a üçünü birlikte onaylat: olay adı, gerçek gövde (`id`, `type`, `created`, `data.call_id`), K9 deneme gövdesi ve docs/03 satırı. Onayı `docs/denetim/` kaydına yaz. 2d başlamadan kapanmalı (ADR-098 ek 5 madde 2).

[ORTA] Deneme olayı seçiminde sessiz varsayılan; `TEST_DATA` ile `EVENTS` eşitliği denetlenmiyor
Dosya: backend/modules/harness/domain/webhook.py:20-31
Sorun:
- `test_event` adresin olayları `TEST_DATA`'da yoksa `"run.completed"`a düşüyor.
- Bugün `clean_events` ve 0113'teki CHECK bu durumu engelliyor. Ama ileride `EVENTS`'e eklenip `TEST_DATA`'ya eklenmeyen bir olayda, yalnızca o olaya abone adres abone olmadığı `run.completed`'i alır.
- Bu K9'u sessizce bozar (§4.2.6, varsayılanla hatayı örtme). Ayrıca `TEST_DATA` değiştirilebilir modül düzeyi `dict` (§4.2.5).
Çözüm:
- Geri düşüşü kaldır: eşleşme yoksa hata versin ya da `TEST_DATA[events[0]]` yeterli olsun.
- `set(TEST_DATA) == set(EVENTS)` eşitliğini birim testiyle sabitle.
- İsteğe bağlı: `Mapping` ya da `MappingProxyType` kullan.

[ORTA] DB testi teslim işinin kuyruğa girdiğini ölçmüyor
Dosya: backend/tests/db/test_call_outcome_webhook.py:82-107
Sorun:
- Değişikliğin özü, teslim kaydı ile teslim işinin aynı DBOS transaction'ında `DbosJobs(datasource.session(), …)` ile açılması (§8).
- Test yalnızca iş akışının sonucunu (1, 0) ve teslim satırını doğruluyor. `deliver_webhook` işinin kuyruğa girdiği ve teslim edildiği ölçülmüyor: `_Sender` çağrı saymıyor, `webhook_job(acme, delivery_id).job_id` alınmıyor.
- Tüketicide `insert_delivery`'ye `jobs` yerine hiç kuyruklamayan bir uygulama verilse test yine yeşil kalır.
- Hata yolunda geri alma da ölçülmüyor (iş kuyruğa giremezse satır da olmamalı) (§9).
Çözüm:
- Teslim satırının `id`'sini oku, `_result(webhook_job(acme, id).job_id) == "delivered"` olduğunu ve `_Sender`'ın bir kez çağrıldığını doğrula. Emsal: `test_workflows.py::test_webhook_delivery_is_queued_with_its_record_and_delivered`.
- İsteğe bağlı: eşlemesi boş bir istemciyle kurulmuş örnekte (`LookupError`) teslim satırı kalmadığını gösteren bir test.

[DÜŞÜK] `_jobs` modül sözlüğü: üretimde güvenli, ama gizli ve kurucu yan etkisiyle kurulan bir bağımlılık
Dosya: backend/modules/harness/workflows/webhook.py:28, :54
Neden güvenli:
- Süreç başına tek örnek, `launch`'tan önce kuruluyor.
- Okuma olay döngüsünde ve salt okuma; yarış yok.
- `run_worker` kapanışta önce DBOS'u durduruyor, sonra `cleanup` istemciyi kapatıyor. Kapanmış istemciyi kullanma riski yok.
Zayıf yanları:
- Değişen durum örnekte değil modülde (§4.2.5). İkinci örnek sessizce öncekinin yerine geçiyor; testlerde son kurulan istemci kazanıyor.
- Örnek kurulmadan iş koşarsa transaction'da `KeyError` çıkar. Bu YÜKSEK 1'deki gibi yeniden denenmeyen ERROR'a döner.
Çözüm:
- Ya kurucuda bir kapanış (closure) kur: `self._open = datasource.transaction(<istemciyi yakalayan iç fonksiyon>)`. Adım adı `__qualname__`'den gelir ve kararlıdır.
- Ya da sözlük kalsın, ama `_jobs.get("client")` yoksa anlamlı bir `RuntimeError` versin.
- Desen yeri denetmenin kapısı; aşağıdaki nota bak.

[DÜŞÜK] Test yardımcıları kopyalanmış
Dosya: backend/tests/db/test_call_outcome_webhook.py:33-60
Sorun: `running`, `client` ve `_result` `tests/db/test_workflows.py:49-65`'teki yardımcıların kopyası. Ortak fikstür test-engineer'ın.
Çözüm: test-engineer'a, bunları `tests/db/` altında ortak bir fikstüre taşımayı öner.

Denetmene:
- `modules/harness/workflows/webhook.py` artık adaptör katmanını içe aktarıyor (`adapters.pg_webhooks.insert_delivery`, `subscriber_ids`). Emsali var: `knowledge/workflows/ingest.py:22`. `events.py` ise SQL'i iş akışı dosyasında tutuyor. İki desen arasında hangisinin bağlayıcı olduğu ve modül düzeyindeki `_jobs` istemci tutucusunun §4 ve §8 açısından kabul edilip edilmediği denetmenin kararı.

2d için kalanlar:
- **Tüketici adımına önkoşullar:**
  - YÜKSEK 1 ve YÜKSEK 2 kapanmalı.
  - Voice tarafındaki `make_client` eşlemesine harness `ON_CALL_OUTCOME` eklenmeli. Plan 2d: `apps/voice_service/dependencies.py` `WORKFLOW_CLASSES`. Eklenmezse `DbosJobs.enqueue` `LookupError` verir ve görüşme kaydı transaction'ı düşer.
  - Bunu sabitleyen bir bağlama testi gerekiyor.
- **5. tur kaydının önerisi:** `guardrail_pack_file`'ın yalnızca voice-worker'da yüklendiğini gösteren test 2d test listesine girmeli.
- **Uçtan uca zincir testi:** voice yayınından `on_call_outcome`'a, oradan teslim işine giden zincir 2d'de bir DB testiyle doğrulanmalı. Bu commit yalnızca harness tarafını ölçüyor.
- **Çalışma ağacı:** commit'lenmemiş voice dosyaları ve 0114 göçü bu incelemenin kapsamında değil. `hazir-sesler/` ve `evals/reports/2026-10-16-harness.md` izlenmeyen dosyalar; plan dışı, commit'e girmemeli.

Koşulan testler:
- `uv run --frozen pytest -q -p no:randomly tests/db/test_call_outcome_webhook.py tests/db/test_workflows.py tests/portal_api/api/test_webhooks_api.py tests/modules/harness tests/test_architecture.py tests/test_modules.py` → çıkış 0, "583 passed, 10 skipped". İki DB dosyası ayrıca `-rs` ile koşuldu: "11 passed", atlama yok, gerçek Postgres ve DBOS.
- `uv run --frozen ruff check modules/harness apps/agent_service tests/db/test_call_outcome_webhook.py` → çıkış 0.
- Koşulmadı: tam takım (tam koşu yalnızca teslim kapısında), pyright, `test_code_standard`, `workflow_wiring` ve `tl_approval.py`. Bunlar için yazanın yeşil beyanına dayanmadım; doğrulanmış sayma.

Doğrulanamayan risk:
- Gerçek kuyrukta `webhook_jobs_client()` eşlemesi (yalnızca `WEBHOOK_WORKFLOW`) ile tüketicinin uçtan uca davranışı. Test daha geniş olan `WORKFLOW_CLASSES` istemcisini veriyor; üretimdeki istemci ölçülmüyor.
- Testin `running` çıkışında kuyrukta bıraktığı `deliver_webhook` işleri sonraki testlerde `skipped` ile bitiyor. Rastgele sırada oturum kirlenmesi ölçülmedi.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/workflows/webhook.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/adapters/pg_webhooks.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/webhook.py
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcome_webhook.py
- /Users/salihyakici/Documents/hisar/backend/hisar_core/durable.py
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-inceleme-2c.md
