ONAY: VAR

Dış sözleşme onayı (ANAYASA §11, ADR-099): `voice.call.outcome_recorded` webhook olayı. GS planı sürüm 5 @ 25c213e6, ADR-100. Önceki karar ŞARTLI'ydı (docs/denetim/2026-11-27-gs-dis-sozlesme-webhook.md). Üç şartın karşılanıp karşılanmadığına commit 1c569d74'ün diff'i (`git show 1c569d74`) üzerinden baktım. Testleri ben koşmadım; yöneticinin bildirdiği sonuçlar (DB 15 geçti, API 4 geçti) bu kararın dayanağıdır, kendi doğrulamam değildir.

## Şartlar

1. **Teslim garantisinin dili: karşılandı.**
   - Çalıştırmalar › Webhook bölümüne "En az bir kez teslim" maddesi eklendi.
   - Madde şunları söylüyor: bir olay için bir adrese tek teslim açılır, 2xx gelmezse yeniden denenir, her deneme aynı `id` ve aynı `Idempotency-Key` ile gelir, alıcı `id` ile tekilleştirir.
   - Madde `run.*` olaylarını ve yeni olayı birlikte kapsıyor. "Tam bir kez" anlamına gelen eski cümle kaldırıldı.

2. **Tek kaynak: karşılandı.**
   - Ortak zarf `{id, type, created, data}` Çalıştırmalar › Webhook bölümünde tanımlı.
   - Olay başına `data` alanı da orada: `run.*` için `{run_id, status, model, tool?, error?}`, görüşme sonucu için `{call_id}`. Okuma ucu atfı ve "`id` görüşme başına sabittir" cümlesi de orada.
   - Deneme kuralı da orada:
     - abone olunan ilk olay gönderilir, `data.test: true` taşır;
     - kimlik her denemede farklıdır;
     - görüşme sonucunda `call_id: "test"` gider ve bunun UUID olmadığı belirtilmiş;
     - alıcı 2xx ile karşılar, işlemez.
   - Webhook ayarı bölümü ve `/test` satırı artık bu bölüme bağlanıyor; ikinci bir gövde tanımı kalmadı. İç ad ile dış ad ayrımı notu (B4) iç bölümde kalmış, doğru yer orası.

3. **Dış sözleşme testi: karşılandı.**
   - `backend/tests/db/test_call_outcome_webhook.py` gerçek DBOS teslimiyle şunları sabitliyor:
     - `set(payload) == {"id", "type", "created", "data"}`;
     - `payload["id"]` beklenen uuid5 değerine tam eşit;
     - gönderilen ham gövde payload ile aynı (`json.loads(body) == payload`);
     - `Idempotency-Key == payload["id"]`;
     - `EVENT_HEADER == "voice.call.outcome_recorded"`;
     - teslim `delivered` durumunda.
   - `backend/tests/portal_api/api/test_webhooks_api.py` deneme tarafını sabitliyor: iki denemede de gövde `{"call_id": "test", "test": True}`, kimlikler farklı.
   - Dış sözleşme test deseni olarak onaylıyorum.

## Engel olmayan not

docs/03'te (yaklaşık satır 2126) iç içe madde listesinden hemen sonra gelen "  Başlıklar: …" satırı iki boşluk girintili ve araya boş satır konmamış. CommonMark bu satırı son alt maddenin ("Deneme") devamı olarak işler. Sonuçta imza ve başlık kuralı deneme maddesinin içinde görünür. Önerim: satırdan önce boş satır bırakmak ya da satırı ayrı bir alt madde yapmak ("- Başlıklar: …"). Bu bir yazım düzeltmesi, karar şartı değil.

## Rapor satırları

- Dış sözleşme: **onay** (VAR). Olay adı, gövde, idempotency, deneme teslimi ve portal değer kümesi onaylandı.
- Değişiklik notu satırı: **gerekmez** (önceki kayıttaki gerekçe geçerli). Yeni olay isteğe bağlı (opt-in), var olan değer ve gövdeler değişmedi. docs/03 › Dış sözleşme değişiklikleri tablosuna bu iş için satır eklenmeyecek.
- Kapsam dışı: `GET /v1/audio/calls/{call_id}/outcome` ve `GET /v1/audio/calls/outcomes` uçları adım 3'te ayrıca onaylanacak. O onayda bakılacaklar:
  - `curl` örneği;
  - 404 ve 409 `analysis_pending` kodları için docs/03 hata tablosu ile `errors.ts` karşılığı;
  - `cursor` sayfalaması ve sayfa sınırı.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md (Çalıştırmalar › Webhook, yaklaşık satır 2114–2128; Webhook ayarı, yaklaşık satır 995–1006)
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcome_webhook.py
- /Users/salihyakici/Documents/hisar/backend/tests/portal_api/api/test_webhooks_api.py
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-dis-sozlesme-webhook.md (önceki ŞARTLI kayıt)
