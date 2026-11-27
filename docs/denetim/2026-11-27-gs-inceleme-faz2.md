Sonuç: DÜZELTİLMELİ (2 YÜKSEK var, ikisi de 5b ön yüzünde)

Arka uç (adım 4 ve 5a), ölçüm (6a) ve şablon (6b) tarafında KRİTİK ya da YÜKSEK bulgu yok. Kiracı kontrolü:
- `outcome_schemas`, `outcome_rows` ve detaydaki alt sorgu açık `tenant_id` süzgeci ve `tenant_session` ile çalışıyor.
- Anahtar kümeli sayfalama `(c.created_at, c.id)` üzerinden.
- Denetim kaydı akış başlamadan, aktörle ve değersiz yazılıyor.
- `access_map` satırı var; çapraz kiracı testi sahte kapsamda da Postgres'te de koşuyor.

Bütün dosyaların sahip satırları `TL istisnası:` ile kayıtlı. `tl_approval.py` 0 döndü.

[YÜKSEK] Sihirbaz şablondan açılınca şablonun ses kanalı düşüyor; sonuç şeması açık ama kartı görünmüyor
Dosya: frontend/src/features/assistants/wizard-values.ts:125-142 (`fromTemplate`)
Sorun: `fromTemplate` artık `outcome` taşıyor ama `voice` taşımıyor. `catalog/satisfaction-survey.yaml` sesli bloğu olan ilk şablon. Sihirbazdan oluşturmada (`assistant-wizard.tsx:146` → `definitionOf(v)`) şunlar oluyor:
- `voice: null` gidiyor; şablonun karşılaması, devri ve kontrol listesi kayboluyor.
- `outcome.enabled = true` kalıyor ama `step-capabilities.tsx:182` kartı yalnızca `voiceOn` iken çiziyor. Kullanıcı açık bir sonuç şemasını göremiyor.
- Ses kanalını elle açarsa `VOICE_OFF` varsayılanları geliyor, şablon değerleri gelmiyor.

6b'nin teslim ettiği şablon portalın özelleştirme yolunda yarım uygulanıyor (yanlış davranış, §13). Yalnızca hızlı oluşturma (`definition` yok, sunucu şablonu olduğu gibi alır) doğru çalışıyor.
Çözüm: `fromAssistant`'taki ses dönüşümünü (`d.voice ? {...} : VOICE_OFF`) ortak bir saf fonksiyona al (ör. `voiceValues(d.voice)`), `fromTemplate` de kullansın. `wizard-values.test.ts`'e sesli ve sonuç şemalı şablonla gidiş-dönüş testi ekle: `definitionOf(fromTemplate(t)).voice` ve `.outcome` korunmalı. Sahip: frontend-engineer.

[YÜKSEK] Gizli alanların doğrulama hatası sihirbazı sessizce kilitliyor
Dosya: frontend/src/features/assistants/schemas.ts (`outcomeForm.superRefine`, `if (!v.enabled && v.fields.length === 0) return`); frontend/src/features/assistants/components/wizard/outcome-card.tsx:62 (`{enabled && (...)}`); step-capabilities.tsx:182 (`{voiceOn && <OutcomeCard/>}`)
Sorun: Şema yalnızca "kapalı ve alansız" iken doğrulamayı atlıyor. Kapalı ama alanlı şema doğrulanmaya devam ediyor; bu, sunucuyla tutarlı. Ama alan satırları ve hataları yalnızca `enabled` iken çiziliyor, kartın tamamı da yalnızca ses kanalı açıkken. Olası iki akış:
- "Görüşme sonucunu kaydet"i aç → "Alan ekle" → vazgeçip anahtarı kapat.
- Ya da alan eklendikten sonra ses kanalını kapat.

İki durumda da boş `key` hatası görünmeyen alanda kalıyor. "İleri" (`go` → `form.trigger([... "outcome"])`) ve "Kaydet" (`onInvalid` → Yetenekler adımına dönüş) hiçbir ileti göstermeden ilerlemiyor. Bu, hata durumunu göstermeyen ekran demek (§4.2.6; review-format › Sessiz hata, ön yüz).
Çözüm: İki yoldan biri.
- (a) `fields.length > 0` iken satırları ve hataları `enabled`'dan bağımsız çiz; ses kapalıyken `outcome` hatası varsa ses kartının altında bir `InlineError` göster.
- (b) Kapatmada boş, yeni eklenmiş satırları temizle.

Planın "kapalı ama alanlı korunur" kuralı (a)'yı gerektiriyor. Senaryoyu kapsayan bir bileşen testi ekle. Sahip: frontend-engineer.

[ORTA] Kayıt koşulunun tam sayı değeri sunucudan gevşek doğrulanıyor
Dosya: frontend/src/features/assistants/schemas.ts (`outcomeForm`, `fits` hesabı, `: Number.isInteger(outcomeNumber(v.when_equals))`)
Sorun: Sunucu `OutcomeSchema._when` koşul değerini `_integer_value` ile doğruluyor; bu, alanın `min` / `max` aralığını da denetliyor (`_in_range`). Ön yüz yalnızca tam sayı mı diye bakıyor. Örnek: `genel_puan` 1–10 ve koşul 11 → form geçiyor, sunucu 422 veriyor (formun altında genel ileti). Plan 5b ölçütü "zod kuralları sunucunun `validated()` kurallarıyla aynı" karşılanmıyor.
Çözüm: Tam sayı hedefte `outcomeNumber(target.min)` / `outcomeNumber(target.max)` aralığını da denetle; `schemas.test.ts`'e aralık dışı koşul vakası ekle.

[DÜŞÜK] Metin sadeleştirmesi sunucuyla birebir değil
Dosya: frontend/src/features/assistants/schemas.ts (`checkField` açıklama; `outcomeChoices`)
Sorun: Sunucu açıklamayı ve seçenekleri NFC'ye çevirip boşlukları sadeleştirdikten sonra ölçüyor. Ön yüz açıklamada yalnızca `trim()`, seçeneklerde NFC yok. İç boşlukları çok olan bir açıklama ön yüzde reddediliyor, sunucuda geçiyor. Ayrışık yazılmış bir seçenek de koşul değerinde sunucuda 422'ye düşebilir.
Çözüm: Açıklamada `split(/\s+/).filter(Boolean).join(" ")`, ikisinde de `.normalize("NFC")`.

[DÜŞÜK] Detayda tutar ve tarih-saat ham gösteriliyor
Dosya: frontend/src/features/analytics/components/call-outcome.tsx:26-30 (`display`)
Sorun: `1500.5` "1500.5", tarih-saat "2026-11-28T14:00:00+03:00" olarak görünüyor. Biçim `lib/format.ts`'ten ve `tr-TR` olmalı (frontend-gates › format).
Çözüm: Tür bilgisi yanıtta yok. Sayıyı `formatNumber`, ISO tarih-saati `formatDateTime` ile göster ya da türü yanıta ekle (plan değişikliği).

[DÜŞÜK] CSV başlığında sütun adı çakışabilir
Dosya: backend/modules/voice/domain/call_outcome.py (`csv_header`)
Sorun: `KEY` deseni `tarih`, `call_id`, `asistan_surumu` ya da `puan_durum` (ve aynı şemada `puan`) adlı alanlara izin veriyor. Başlıkta iki aynı ad çıkıyor; başlık adıyla eşleyen içe aktarıcılar yanlış sütunu alır.
Çözüm: Ayrılmış adları studio `OutcomeField.validated()`'da reddetmek bir şema kuralı değişikliği olur (plan ve TL kararı); şimdilik not.

[DÜŞÜK] Erişilebilirlik ve metin
Dosya: call-outcome.tsx ("transkriptte gör"), outcome-field-row.tsx ("Alanı kaldır", "Satır başına bir seçenek (2–20).")
Sorun: Aynı adlı birden çok düğme alan bağlamı taşımıyor; yardım metnine sınır sayısı gömülü.
Çözüm: `aria-label`'a alan adı ya da sırası (`{{key}}` / `{{n}}`); yardım metninde `{{min}}` / `{{max}}`.

Denetmene:
- `frontend/src/features/assistants/schemas.ts` 390 satır (sınır 400). Sonuç şeması bloğu (`outcomeForm`, yardımcılar) bir sonraki dokunuşta ayrı dosyaya bölünmeli.
- `apps/portal_api/api/voice/calls.py` doğrudan `modules.voice.domain.call_outcome.outcome_fields` ve `modules.voice.services.call_outcomes` içe aktarıyor. Plan bunu öngörüyor ama uygulamanın bir modülün domain ve service katmanını içe aktarması sınır kuralı açısından denetmenin kapısı.

Sapmalar: kapsam dışı değişiklik bulunmadı. `backend/tests/contracts/world.py`, `assistant-wizard.tsx` ve `analytics/api.ts` 5b'nin ikinci `TL istisnası:` satırıyla kayıtlı. `fromTemplate`'e `outcome` eklenmesi 5b kapsamında; yukarıdaki YÜKSEK 1 bu değişikliğin eksik kalan yarısı.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/voice tests/contracts/voice tests/portal_api/api/test_voice_calls_api.py tests/modules/studio/test_assistants_catalog.py tests/test_architecture.py tests/test_modules.py tests/db/test_call_outcomes_api.py tests/test_openapi_contract.py tests/test_error_codes.py` → çıkış 0, "422 passed, 10 skipped". `-rs` ile `test_call_insights.py` ve `test_call_outcomes_api.py`: 31 passed, Postgres kolu koştu, atlanan yok.
- `uv run --frozen ruff check .` → 0. `ruff check --config pyproject.toml ../evals ../infra` → 0.
- `cd frontend && npx tsc -b --noEmit` → 0.
- `npx vitest run src/features/assistants src/features/analytics src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts` → 0, "169 passed".
- `npx eslint src/features/assistants src/features/analytics` → 0. `npx prettier --check` (aynı dizinler) → temiz.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, "11 commit denetlendi, 0 sorunlu".
- Tam takım, E2E ve `make eval-voice-outcome` koşulmadı (istenmedi; ölçüm sunucuda).

Doğrulanamayan risk:
- `outcome_schemas` `DISTINCT ON (assistant_version)` ile sürümü NULL olan bütün görüşmeleri tek şemaya indiriyor. Bilet yolu her zaman yayın sürümünü veriyor; ama sürüm taşımayan bir kayıt yolu (toplu iş, iç uç) farklı şemalarla yazarsa eski alanlar sütunlarda olmaz ve CSV'de sessizce düşer. Bu yolların sürüm gönderip göndermediğini doğrulamadım.
- Akış sürerken `outcome_rows` ya da bozuk saklı durum (`OutcomeStatus(...)` ValueError) hata verirse istemci yarım CSV alır. 200 başlığı gitmiş olur; plan bunu ön kontrol ve denetim kaydıyla sınırlamış.
- Bilinen açık (ai-quality DÜŞÜK, ertelendi): `run_outcome.py` istemcisinde süre boyunca kesintisiz 429/5xx gelirse "sonuç yok" sayılıyor.
- YÜKSEK 2 senaryosunu tarayıcıda koşmadım; kodu okuyarak doğruladım (şemanın erken dönüş koşulu, kartın `enabled` / `voiceOn` koşullu çizimi, `go` içindeki `trigger`).