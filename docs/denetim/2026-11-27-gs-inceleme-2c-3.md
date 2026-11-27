Sonuç: GEÇER

c7d55c6d ikinci incelemenin iki YÜKSEK bulgusunu da kapatıyor. Yeni KRİTİK ya da YÜKSEK bulgu yok. Kalan iki ORTA ve iki DÜŞÜK madde 2c'yi bekletmiyor; düzeltilir ya da TL gerekçesiyle ertelenir.

Kapsam: c7d55c6d'ye baktım. Dış sözleşme kapanışı için 1c569d74 ve 60d3ebb8'in dosya listesine ve VAR kaydına da baktım. Plan `docs/planlar/GS.md` sürüm 5 @ 25c213e6, tasarım kaydı UYGUN. Değişen dosyalar plandaki 2c listesinde. Commit iletisinde `TL istisnası:` satırı K1 kaydına atıf yapıyor. Plan dışı değişiklik yok.

**Kapananları kendim doğruladım:**
- **YÜKSEK 1 (yarış):** tüketici abone adreslerini `lock=True` ile, yani `FOR KEY SHARE` ile okuyor (`backend/modules/harness/workflows/webhook.py`, `backend/modules/harness/adapters/pg_webhooks.py:19-27`).
  - Bu kilit yalnızca `DELETE` ve anahtar sütun güncellemesiyle çakışıyor; durum ya da sayaç güncellemelerini bloklamıyor.
  - Tüketici adresleri `created_at` sırasıyla, toplu silme başka sırayla kilitlerse kilitlenme (deadlock) olabilir. Bu tehlikeli değil: DBOS 40P01'i geçici hata sayıp transaction'ı yeniden deniyor (`dbos/_utils.py:182`).
- **YÜKSEK 2 (dış sözleşme onayı):** `docs/denetim/2026-11-27-gs-dis-sozlesme-webhook-2.md` ilk satırı `ONAY: VAR`. Önceki ŞARTLI kayıt da duruyor.
- **ORTA 3:** varsayılana düşme kalktı, `TEST_DATA` artık `MappingProxyType`. Servis gövdeye `dict(...)` ile kopya koyuyor. `set(TEST_DATA) == set(EVENTS)` eşitliğini yeni birim testi sabitliyor.
- **ORTA 4:** DB testi `wh:{did}` sonucunun "delivered" olduğunu ve `len(sender.sent) == 1` olduğunu ölçüyor. Kayıt ile iş birlikte doğrulanmış oluyor.
- **DÜŞÜK 5:** istemci kurulmamışsa anlamlı bir `RuntimeError` veriyor.

[ORTA] Davranışı değiştiren bayrak parametresi ve f-string ile kurulan SQL
Dosya: backend/modules/harness/adapters/pg_webhooks.py:19-27
Sorun:
- `subscriber_ids(..., *, lock: bool = False)` bayrakla iki ayrı sorgu kuruyor. SQL metni de f-string ile yazılıyor (`{"FOR KEY SHARE" if lock else ""}`).
- review-format › Tip tasarımı "bayrak parametresiyle davranış değiştirme yok; ayrı fonksiyon" diyor (§4.2).
- Enjeksiyon riski yok, eklenen parça sabit. Ama varsayılan `False` olduğu için kilidi gereken yeni bir çağıran sessizce kilitsiz okur.
Çözüm: iki sabit SQL metni ve iki ad kullan. Örneğin `subscriber_ids` ile `subscriber_ids_locked` (ya da `lock_subscribers`). Ortak WHERE parçası modül sabiti olabilir. Tüketici kilitli olanı çağırır.

[ORTA] Kilit testi tüketicinin kilidi kullandığını sabitlemiyor
Dosya: backend/tests/db/test_call_outcome_webhook.py:165-183
Sorun:
- `test_locked_subscribers_cannot_be_deleted_mid_transaction` `subscriber_ids(..., lock=True)`'yu doğrudan çağırıyor. Yani yalnızca yardımcının kilitlediğini gösteriyor.
- `_open_call_outcome`'dan `lock=True` silinse bütün testler yine yeşil kalır. Düzeltilen davranış "tüketici, seçimden sonra silinen adresle düşmez" ve bu davranış ölçülmüyor (§9).
Çözüm: hangisi seçilirse seçilsin, kilidin tüketicinin kendi sorgusunda olduğu test edilmeli.
- **Yol 1 (davranış testi):** iş akışı kilidi tutarken adresi silmeye çalışan transaction'ın beklediğini ya da `lock_timeout` ile düştüğünü göster. Bunun için transaction içinde bir bekleme noktası gerekir.
- **Yol 2 (yapısal test):** önceki bulgu uygulanıp ayrı fonksiyon yazılırsa, tüketicinin `subscriber_ids_locked`'ı çağırdığını sabitleyen bir test yaz. Ortak WHERE parçasıyla kilitli SQL'in tek kaynakta olduğu da yapısal olarak görünür.

[DÜŞÜK] `trial_event` eşleşme yoksa anlaşılmaz bir hata veriyor; bu yol test edilmiyor
Dosya: backend/modules/harness/domain/webhook.py:32-35
Sorun:
- Çıplak `next(...)` eşleşme yoksa `StopIteration` fırlatıyor. Async servis içinde bu "coroutine raised StopIteration" diye bir `RuntimeError`'a dönüşüyor (PEP 479), yani hatanın nedeni okunmuyor.
- Bugün `clean_events` ve CHECK bu durumu engelliyor, yani olası değil.
Çözüm: `next(..., None)` kullan; `None` gelirse anlamlı bir `RuntimeError` ya da `AppError` ver. Birim testine eşleşmeyen girdi vakasını ekle.

[DÜŞÜK] Ortak test yardımcıları (önceki DÜŞÜK 6) açık
Dosya: backend/tests/db/test_call_outcome_webhook.py:33-60
Sorun: `running`, `client` ve `_result`, `tests/db/test_workflows.py`'dekilerin kopyası olarak duruyor.
Çözüm: yöneticinin dediği gibi test-engineer'a öneri olarak kalsın.

Denetmene:
- Önceki notum hâlâ geçerli. `workflows/webhook.py` adaptör fonksiyonlarını içe aktarıyor (emsal `knowledge/workflows/ingest.py:22`), istemci de modül düzeyindeki `_jobs` tutucusunda. İkisinin §4 ve §8'e uygunluğu denetmenin kararı.

2d için kalanlar:
- `apps/voice_service` `make_client` eşlemesine harness `ON_CALL_OUTCOME` eklenmeli. Bildirdiğin kırmızı `workflow_wiring` voice-service vakası bunu bekliyor. Eklenmezse görüşme kaydı transaction'ı `LookupError` ile düşer.
- Voice yayınından `on_call_outcome`'a, oradan teslime giden zincir için bir DB testi gerekiyor.
- 5. tur önerisindeki `guardrail_pack_file` testi.
- Çalışma ağacındaki voice, limits ve frontend dosyaları ile 0114 göçü 2d'nin. Bu incelemeye girmedi.

Koşulan testler:
- `uv run --frozen pytest -q -p no:randomly tests/db/test_call_outcome_webhook.py tests/db/test_workflows.py tests/modules/harness tests/portal_api/api/test_webhooks_api.py tests/test_architecture.py tests/test_modules.py tests/test_code_standard.py` → çıkış 0, "615 passed, 10 skipped". Atlananlar DB dosyalarında değil; önceki turda `-rs` ile doğrulandı.
- Uyarı: bu koşu çalışma ağacında yapıldı. Ağaçta commit'lenmemiş 2d dosyaları vardı: voice, limits, 0114 göçü.
- `uv run --frozen ruff check modules/harness tests/db/test_call_outcome_webhook.py tests/modules/harness` → çıkış 0.
- Koşulmadı: tam takım (teslim kapısında koşulacak), pyright (`test_type_checking`), `workflow_wiring` ve `tl_approval.py`.

Doğrulanamayan risk:
- Gerçek kuyrukta, üretimdeki `webhook_jobs_client()` eşlemesiyle uçtan uca davranış. Testler daha geniş olan `WORKFLOW_CLASSES` istemcisini kullanıyor.
- Rastgele test sırasında DBOS kuyruğunda kalan `deliver_webhook` işlerinin oturumu kirletip kirletmediği ölçülmedi.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/adapters/pg_webhooks.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/workflows/webhook.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/webhook.py
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcome_webhook.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_webhook_test_events.py
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-dis-sozlesme-webhook-2.md
