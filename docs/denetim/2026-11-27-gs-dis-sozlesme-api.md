# GS adım 3 — dış sözleşme onayı (public-api-engineer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: docs/03 › Görüşme sonucu (GS, ADR-100) taslağı, plan `docs/planlar/GS.md` sürüm 5 §7

---

KARAR: ŞARTLI onay. Şartlar aşağıda: dokuzu belgede, biri testte. Plan sürüm 5'in kapsamını aşan bir şey istemiyorum. Şartların hepsi adım 3 commit'ine girecek belge ve test işi; henüz yazılmamış router için biçim kararı veriyorlar. Kaydı yönetici aynen yazar.

Kaynaklar: `git diff docs/03-api-sozlesmesi.md` (### Görüşme sonucu taslağı), `docs/planlar/GS.md` §7 ve test planı "Dış API" maddesi, K4. Önceki kayıt `docs/denetim/2026-11-27-gs-dis-sozlesme-webhook-2.md`; "Kapsam dışı" maddesindeki üç bakılacak nokta aşağıda kapandı. Kodda baktıklarım: `backend/modules/studio/contract/outcome.py` (`validate_value`, `_TYPES` reason metinleri, `OutcomeStatus`), `backend/modules/voice/domain/call_outcome.py`, göç `0114`, `backend/modules/voice/adapters/pg_calls.py` (analysis_status yalnızca pending → done | failed, yeniden analiz yok), `backend/modules/voice/api/{public,batches}.py`.

## Sorulan noktalarda karar

1. **Zarf: `{data: [CallOutcome], next_cursor: string | null}`. Onay.** OpenAI `{object:"list", has_more, first_id, last_id}` biçimini seçmiyorum. Bu uç OpenAI'de yok, istemci uyumluluğu kazanılmıyor. OpenAI'nin `after=<id>` imleci saklama silmesinden sonra çözülemez; opak keyset imleci daha sağlam. `has_more`, `next_cursor != null` ile aynı bilgiyi taşır, gereksiz. `/v1/audio` nesnelerinde `object` alanı da yok (voices, batches). Bağlayıcı ayrıntılar:
   - `next_cursor` her yanıtta vardır; son sayfada `null`, hiçbir zaman atlanmaz.
   - Uygulama `limit + 1` satır okur. `next_cursor` yalnızca en az bir satır daha varken dolu olur, istemci sonda boş sayfa almaz.
   - İmleç yalnızca konumu taşır: (created_at mikrosaniye hassasiyetle, call_id), base64url. İstemci için opaktır, biçimi sözleşme değildir.

2. **404 tek kod (`call_outcome_not_found`), ayrım yok. Onay.** Başka kurum, yok, şemasız, kayıt koşulu tutmadı, analiz başarısız, analiz kurumda kapalı, saklama süresi doldu: hepsi aynı 404 ve aynı mesaj (§7.3). Kodda yeniden analiz yolu yok (failed son durum), bu yüzden 404 kesindir ve istemci yoklamayı keser. 409 `analysis_pending` yalnızca görüşme anında şeması açık (`voice_calls.outcome_schema` dolu) ve `analysis_status = pending` görüşmede döner. İleride yeniden analiz eklenirse 404 kesin olmaktan çıkar; o iş dış sözleşme onayına gelir.

3. **Aralık dışı `limit` → 422 `validation_error`. Onay.** Sessiz kırpma istemcinin sayfa hesabını gizler. Alt sınır `Query(ge=1)`. Üst sınır kurum kısıtından geldiği için serviste denetlenir, yine `validation_error` 422 olarak döner. Öneri: `details` içinde `loc` `["query","limit"]`, Pydantic hatasıyla aynı biçimde.

4. **`since` dahil, `until` hariç: onay. Ancak 422 koşulu plana hizalanır** (şart 3). Plan sürüm 5 "`since > until` → 422" diyor, taslak `>=` yazmış. UYGUN planın açık sözleşme maddesini sessizce değiştirmeyelim. `since == until` boş yarı açık aralıktır, 200 ve boş `data` döner. `>=` istenirse plan revizyonu gerekir.

5. **Eskiden yeniye sıra (`created_at`, eşitlikte `call_id`). Onay.** Geri doldurma ve dışa aktarım için doğru sıra. `order` parametresi ileride eklenirse geriye uyumludur.

6. **`text` maskeli, `reason` Türkçe serbest metin: onay, iki koşulla** (şart 4 ve 5). Makine kararı `status` (`ok | unanswered | invalid`) ile verilir; değer kümesi İngilizce, DZ6'ya uygun. `reason`, hata gövdesindeki `message` gibi insan okuması için açıklamadır, DZ6 değer kümesi değildir. Makine kodu (ör. `reason_code`) şimdi gerekmez; sonradan eklemek serbest bir alan eklemesidir. `choice` değerleri müşterinin kendi tanımladığı veridir, DZ6 kapsamında değil.
   - Kodda tespit: `invalid` durumunda `value` null olsa da `reason` reddedilen metin dışı değeri içerebiliyor (`"aralık dışı: 15"`, `"tarih aralık dışı: 2026-…"`, `"mesai dışı: 22:10"`). `text` türünde yalnızca uzunluk yazılıyor, metin sızmıyor. Gizlilik açığı değil (sayı ve tarih `ok` durumda da maskesiz döner), ama belge "value null" dediği için bu açıkça yazılmalı.

7. **Dış sözleşme değişiklikleri tablosuna satır gerekmez.** Yeni uç ve yeni kodlar ekleme sayılır; var olan kod, durum, değer ya da alan değişmiyor. Webhook kayıtlarındaki gerekçe ve ADR-099 md. 2 geçerli. Planın 3. adımındaki "değişiklik duyurusu" ifadesi, docs/03 Ses API'si bölümünde yeni uçların ve kodların yazılmasıyla karşılanır.

8. **Sözleşme testi:** şart 9'da madde madde.

## Şartlar

1. **curl örneğinde host yanlış.** `/v1/audio/*` Traefik'te `api.*` altında; aynı bölümdeki öteki örnekler gibi `https://api.<alan>/v1/audio/calls/outcomes?...` olmalı (`https://<portal>` değil). `%2B03:00` kodlaması doğru, kalsın. Bir cümle eklensin: sorgu dizgisinde `+` kodlanmazsa boşluk olur, 422 döner. İkinci örnek eklensin: tek sonuç (`GET /v1/audio/calls/<call_id>/outcome`) ve `cursor=<next_cursor>` ile sonraki sayfa.

2. **Alan biçimleri belgede açık yazılsın:**
   - `next_cursor` her zaman var, son sayfada `null`.
   - `reason` her alanda her zaman var, `invalid` dışında `null`. `reason?` (atlanabilir anahtar) olmasın: tipli istemci ve OpenAPI için sabit şekil gerekir. Router saklı `statuses`'ı buna eşler.
   - `assistant_version` tam sayı ≥ 1 ya da `null`.
   - `created_at` ISO 8601 ve saat farklı.
   - `turn` tamsayı; numaralandırmanın tabanı görüşme detayındaki döküm ve kontrol listesindeki `turn` ile aynı ve belgede yazılı.
   - `call_id` UUID. Bozuk biçim 422 `validation_error` döner (`/v1/audio/batches/{batch_id}: UUID` emsali); bu 404 maddesinde ayrıca anılsın.

3. **Tarih kuralı:** 422 koşulu `since > until` (plan sürüm 5), `since == until` boş liste. Saat dilimsiz (naive) `since` / `until` 422 olur; kurum ya da UTC varsayılmaz (Pydantic `AwareDatetime`).

4. **`reason` için cümle:** "insan okuması içindir, metni sözleşme değildir; makine kararı `status` ile verilir." `invalid`'de reddedilen sayı, tarih ya da saat `reason`'da görünebilir, `text` içeriği hiçbir zaman görünmez.

5. **Para:** `money` değeri JSON sayısı olarak kalabilir, ama belgede para biriminin yanıtta olmadığı ve asistan şemasındaki `currency`'den geldiği yazılsın. Öneri, şart değil: alan başına `type` (ve `money`'de `currency`) sonradan ekleme olarak gelebilir. Tip değişikliği (sayı → dizgi) ise kırıcı olur; bugünkü "sayı" kararı kalıcıdır.

6. **İmleç ve süzgeç:** "imleç aynı süzgeçle kullanılır" belirsiz. "İmleç yalnızca konumu taşır; `assistant` / `since` / `until` her istekte yeniden verilir; `limit` sayfalar arasında değişebilir" yazılsın. Şunu da ekleyin: liste değişiklik akışı değildir. Yeni sonuçların duyurusu webhook'tur. Listeyle takip eden istemci son gördüğü `created_at`'i `since` verir ve `call_id` ile tekilleştirir (işlem sırası yüzünden geç görünen satır olabilir).

7. **Hata listeleri tam olsun:**
   - Ses API'si › "Hata kodları" satırına `call_outcome_not_found` (404) ve `analysis_pending` (409) eklensin.
   - Bölümde 401 kodları adıyla yazılsın (`not_authenticated`, `invalid_api_key`); 403 `key_not_bound_to_tenant` ve `tenant_not_active` da eklensin.
   - docs/03 hata tablosunda iki satır, `frontend/src/lib/errors.ts`'te Türkçe karşılık (`backend/tests/test_error_codes.py`).
   - Her kod tek durumla (ADR-095).

8. **Denetim kaydı:** ayrıntıda değer, `reason` ve süzgeç değeri yok; anahtar takma adı ve sayı var. Böyle yazılmış; aynen kalsın, testle sabitlensin (şart 9).

9. **Dış API sözleşme testi** (voice-engineer yazar, ben onaylarım):
   - **Tek sonuç:**
     - 200 gövdesinin üst anahtar kümesi tam eşitlikle `{call_id, assistant, assistant_version, schema_name, created_at, outcome}`;
     - her alan için `{value, status, turn, reason}` (reason her zaman var);
     - `ok` / `unanswered` / `invalid` üçü de, `ok` dışında `value` ve `turn` `null`;
     - `text` değeri maskeli.
   - **Kodlar ve durumlar:**
     - 404 `call_outcome_not_found`: yok, başka kurum, şemasız, analiz başarısız; dördü de aynı kod ve aynı mesaj;
     - 409 `analysis_pending`;
     - 401: anahtarsız ve geçersiz anahtar;
     - kimlik denetimi girdiden önce: anahtarsız ve bozuk `cursor` birlikte 401 verir, 422 değil (`test_auth_is_checked_before_body` emsali);
     - bozuk `call_id` 422.
   - **Hata gövdesi:** `set(err) == {"code","message","request_id"}` (422'de `details` de) ve `request_id == x-request-id`.
   - **Liste:**
     - zarf anahtarları tam olarak `{data, next_cursor}`;
     - imleç döngüsü: üç sayfaya bölünen kayıtlar çakışmasız ve eksiksiz birleşir, eskiden yeniye gelir, eşit `created_at`'te `call_id` sırası korunur;
     - son sayfada `next_cursor` `null`, sonda boş sayfa yok;
     - `since` dahil, `until` hariç; `since == until` boş liste;
     - 422: `since > until`, saat dilimsiz tarih, bozuk `cursor`, `limit` 0 ve tavan + 1;
     - `assistant` süzgeci çalışır;
     - başka kurumun sonuçları listede görünmez.
   - **OpenAPI:** iki yol `spec["paths"]` içinde; liste yanıtı adlı şemaya `$ref` (ör. `CallOutcomePage`); `limit`, `cursor`, `since`, `until`, `assistant` parametreleri tanımlı (`test_runs_schema_is_in_openapi` emsali).
   - **Denetim kaydı:** okuma ve listeleme kayıt yazar, ayrıntıda değer yok.
   - Üretilen tipler: `npm run gen:api`, `test_openapi_contract.py` yeşil.

10. **Belge ile kod aynı commit'te** (§13 Uç nokta). Docs/03 taslağı ancak bu şartlarla düzeltilmiş hâliyle, uçların koduyla birlikte commit edilir.

## Şart dışı notlar (bloklamaz)

- **Traefik (devops, 3b):** `PathPrefix('/v1/audio/calls/')`, `/v1/audio/calls/outcomes`'u zaten kapsıyor; ayrı `Path` gereksiz. Bugün kural yolları tek tek listeliyor (`dynamic.yml` voice-public). Öneki açmak, ileride `/v1/audio/calls/*` altına eklenecek her ucu dışarı açar. `Path('/v1/audio/calls/outcomes')` + `PathRegexp('^/v1/audio/calls/[^/]+/outcome$')` deseni tercih edilebilir.
- **İndeks (voice-engineer):** göç 0114'te yalnızca `(tenant_id, assistant, created_at)` indeksi var. Süzgeçsiz keyset için `(tenant_id, created_at, call_id)` gerekir; ayrıca keyset sırasına `call_id` eklenmeli. Bu sözleşme meselesi değil, performans meselesi; reviewer'a.
- **409 yanıtı:** `Retry-After` başlığı eklenebilir; sonradan eklemek geriye uyumlu.
- **Takılı analiz:** `analysis_pending` sınırsız sürebilir (takılı iş). Şimdilik kabul; istemci tarafı zaman aşımı belgede önerilebilir.

## Rapor satırları

- Dış sözleşme: **ŞARTLI onay.** Şartlar 1–10 karşılandığında onay. Zarf `{data, next_cursor}`, tek 404, aralık dışı `limit` 422, yarı açık aralık, eskiden yeniye sıra ve `reason`'ın serbest metin olması onaylandı.
- Değişiklik notu satırı: **gerekmez**. Yeni uç ve yeni kodlar ekleme; var olan kod, durum, değer ve alan değişmiyor (ADR-099 md. 2, webhook kayıtlarındaki gerekçe). Dış sözleşme değişiklikleri tablosuna bu iş için satır eklenmeyecek.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md (taslak "### Görüşme sonucu (GS, ADR-100)", ~1769–1802; Ses API'si hata kodları ~1726; hata tablosu ~1537 civarı)
- /Users/salihyakici/Documents/hisar/docs/planlar/GS.md (§7 satır 119–128; test planı satır 203)
- /Users/salihyakici/Documents/hisar/backend/modules/studio/contract/outcome.py (reason metinleri satır 145–207)
- /Users/salihyakici/Documents/hisar/backend/modules/voice/domain/call_outcome.py
- /Users/salihyakici/Documents/hisar/backend/migrations/versions/0114_gs_voice_call_outcomes.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/api/public.py
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-dis-sozlesme-webhook-2.md
