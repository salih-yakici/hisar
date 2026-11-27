ONAY: ŞARTLI

Dış sözleşme onayı (ANAYASA §11, ADR-099). GS planı sürüm 5 @ 25c213e6, ADR-100. İnceleme şu commit'lere yapıldı: 56c2a75d, 7ac68250. Okunan dosyalar: `backend/modules/harness/domain/webhook.py`, `backend/modules/harness/domain/webhook_delivery.py`, `backend/modules/harness/services/webhooks.py` (`test`), `backend/modules/harness/services/webhook_service.py` (başlıklar), `backend/modules/harness/workflows/webhook.py`, `backend/apps/portal_api/api/harness/schemas.py`, docs/03 "Webhook ayarı" ile "Çalıştırmalar › Webhook" bölümleri ve `backend/tests/db/test_call_outcome_webhook.py`. Test koşulmadı: bu tur yalnızca okuma ve karar turu.

## Madde madde değerlendirme

1. **Olay adı `voice.call.outcome_recorded`: uygun.**
   - Ad `<kaynak>.<nesne>.<geçmiş zaman olay>` biçiminde. Bu biçim `run.completed` ile aynı ailededir. Stripe'ın `customer.subscription.created` gibi çok parçalı adlarıyla da tutarlıdır.
   - `voice.` öneki ileride başka alanlardan gelecek olayları ad çakışmasından korur. `run.*` öneksiz kalabilir: yerleşik değeri değiştirmek ADR-099'a göre duyuru ve istek tarafında eşanlamlı gerektirir, buna değmez.
   - "Sonuç kaydedildiğinde" anlamı adla örtüşüyor. Her analizde gönderilmemesi doğru: içeriği olmayan analizde istemciye boş okuma yaptırılmaz.
   - Dış ad ile voice'un iç olay adı `voice.call_outcome_recorded` ayrı tutuluyor (B4). Ayrım kodda doğru uygulanmış:
     - `X-Hisar-Event` başlığı ve gövdedeki `type` dış adı taşıyor.
     - `source_key` iç adı taşıyor.
     - Test bu ayrımı sabitliyor (`test_call_outcome_webhook.py:102-103`).
   - Not: iç ad dışarı sızmıyor. `source_key` gövdede yok, yalnızca kimliğin girdisi.

2. **Gövde: biçim uygun, içeriksiz (§7.7).**
   - `{id, type, created, data: {call_id}}` yapısı `run.*` zarfıyla aynı. Yeni bir biçim icat edilmemiş.
   - Değerler okuma ucundan alınıyor: müşteri kendi anahtarıyla okuyor (§7.6, §7.17).
   - İdempotency doğru. `evt_<uuid5(NAMESPACE_URL, "hisar:<dış olay>:<iç olay>:<call_id>")>` kimliği şu özellikleri taşıyor:
     - Olay, kaynak ve görüşme başına sabit.
     - `call_id` UUID olduğundan kiracılar arasında çakışmıyor.
     - Olay adı ad alanında olduğundan olaylar arasında da çakışmıyor.
   - `Idempotency-Key` başlığı `payload.id`'den geliyor (`webhook_service.py:75`). Tekil dizin `(tenant_id, webhook_id, event, source_key)` iki kez işlenen olayda ikinci teslim kaydının açılmasını önlüyor.
   - Aynı görüşme iki ayrı adrese aynı `id` ile gidiyor. Alıcı tarafta bu doğru davranış: iki kayıt aynı alıcıya bakıyorsa alıcı tekilleştirebilir.

3. **Deneme teslimi (K9): uygun.**
   - Deneme kimliği rastgele (`uuid4`) üretiliyor. Bu doğru: sabit kimlik olsaydı alıcı ikinci denemeyi kopya sayıp yutardı.
   - `data.test: true` işareti var.
   - Davranış değişikliği: yalnızca `run.failed`'a abone olan adres eskiden deneme olarak `run.completed` alıyordu, artık `run.failed` alıyor. Bu, alıcıya giden içeriğin değişmesi demek. Ancak hata kodu, durum, değer kümesi ya da alan adı değişmiyor, yalnızca abone olunmayan olayın gönderilmesi düzeltiliyor. Bu yüzden ADR-099 tablosuna satır gerekmiyor. Dış belgede anılması gerekiyor (şart 2).
   - Not: görüşme sonucu denemesinde `call_id` değeri `"test"`. Gerçek teslimde bu alan UUID. `run_id: "test"` emsali var, kabul edilebilir. Yine de dış belgede yazılmalı (şart 2).

4. **Portal ayarı: uygun.**
   - `POST /tenants/me/webhooks` portalın iç yüzeyidir (ADR-099 md. 1). Benim onay alanımda olan kısmı, değer kümesinin dışarıya giden olayla aynı olması. `Literal` ile `EVENTS` aynı dört değeri taşıyor.
   - `max_length=4` değeri `len(EVENTS)`'e eşit. Beşinci olay eklendiğinde iki yer birlikte değişmeli. Bu şart değil, not: test `every` listesiyle bunu yakalıyor (`test_webhooks_api.py:73`).

5. **docs/03 metni: biçim doğru, iki eksik var (şart 1 ve 2).**

6. **`GET /v1/audio/calls/{call_id}/outcome`:** gövdedeki bu atıf yer tutucu olarak kabul edildi. Ucun yolu, gövdesi, 404 ve 409 `analysis_pending` kodları ile örnek istemci adım 3'te ayrıca onaylanacak. Bu onay o ucu kapsamaz.

## Değişiklik tablosu (ADR-099 md. 2)

**Satır gerekmez.** Gerekçeler:
- Yeni olay isteğe bağlı (opt-in). Var olan aboneliklere hiçbir şey gönderilmiyor.
- `run.*` gövdesi, başlıkları ve imzası değişmiyor.
- Var olan bir değere yeni anlam verilmiyor, değer kaldırılmıyor, yeniden adlandırılmıyor.
- Değer kümesine anlamı yeni olan bir değer eklemek, alan eklemek gibi geriye uyumlu bir genişlemedir. ADR-099'un "değişiklik" saydığı türden değildir.
- Duyurunun yeri ilgili dış bölümdür (şart 2).

## Şartlar (kod adımı commit'inden önce, docs/03 ile birlikte)

1. **Teslim garantisinin dili.**
   - docs/03'teki "Aynı görüşme aynı adrese bir kez teslim edilir" cümlesi istemciye "tam bir kez" teslim sözü veriyor. Gerçek davranış ise "en az bir kez": 2xx gelmeyen istek yeniden deneniyor, alıcının zaman aşımında aynı gövde iki kez varabiliyor.
   - Cümle şu anlamda yeniden yazılmalı: "Aynı görüşme için aynı adrese tek teslim açılır. Yeniden denemeler aynı `id` ve aynı `Idempotency-Key` ile gelir. Alıcı `id` ile tekilleştirmelidir (en az bir kez teslim)."
   - Aynı cümle `run.*` için de geçerli olduğundan Çalıştırmalar › Webhook'ta ortak yazılabilir.

2. **Dış bölüm tek kaynak olmalı.**
   - docs/03 "Çalıştırmalar › Webhook" (yaklaşık satır 2118) dış istemcinin okuduğu bölümdür ve hâlâ yalnızca `run.requires_action`, `run.completed`, `run.failed` olaylarını sayıyor.
   - Bu bölüme şunlar eklenmeli ya da tek cümleyle "Webhook ayarı" bölümüne bağlanmalı:
     - yeni olay ve gövdesi `data: {call_id}`;
     - okuma ucu atfı;
     - deneme teslimi kuralı: abone olunan ilk olay, `data.test: true`, görüşme sonucunda `call_id: "test"` (UUID değil). Alıcı bu teslimi 2xx ile karşılayıp işlememeli.
   - Webhook ayarı bölümündeki metin kalabilir. İki yerde ayrı ayrı gövde tanımı tutulmamalı: biri öbürüne bağlansın.

3. **Dış sözleşme testi.**
   - Testi değişikliği yapan sahip yazar (`team-workflow` › Testi kim yazar). Bu işte TL istisnasıyla yönetici yazıyor.
   - Var olan `test_call_outcome_webhook.py` önekleri ve `data` alanını denetliyor, fakat zarfı ve kimliği sabitlemiyor. Test şunları sabitlemeli:
     - `set(payload) == {"id", "type", "created", "data"}`;
     - `payload["id"]` beklenen uuid5 değerine tam eşit, yani her yeniden işlemede aynı;
     - teslimde `Idempotency-Key == payload["id"]` ve `X-Hisar-Event == "voice.call.outcome_recorded"`;
     - deneme tesliminde `data == {"call_id": "test", "test": True}` ve kimlik iki denemede farklı.
   - Yer: `backend/tests/db/test_call_outcome_webhook.py` ya da `backend/tests/modules/harness/` (`test_runs.py:584` başlık deseni). Testi ben onaylayacağım.

## Rapor satırları

- Dış sözleşme: **ŞARTLI onay.** Şartlar 1–3 karşılandığında onay. Şartlar yalnızca belge ve test. Kod davranışında değişiklik istemiyorum.
- Değişiklik notu satırı: **gerekmez** (gerekçe yukarıda). docs/03 › Dış sözleşme değişiklikleri tablosuna bu iş için satır eklenmeyecek.
- Adım 3'teki `GET /v1/audio/calls/{call_id}/outcome` ve `GET /v1/audio/calls/outcomes` uçları ayrı onay konusu. O onayda şunlara bakılacak:
  - en az bir `curl` örneği;
  - 404 ve 409 `analysis_pending` kodları için docs/03 hata tablosu ve `errors.ts` karşılığı;
  - `cursor` sayfalaması.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/webhook.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/webhook_delivery.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/webhooks.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/webhook_service.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/workflows/webhook.py
- /Users/salihyakici/Documents/hisar/backend/apps/portal_api/api/harness/schemas.py
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcome_webhook.py
- /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md ("Webhook ayarı" yaklaşık satır 997–1010; "Çalıştırmalar › Webhook" yaklaşık satır 2118–2122)
