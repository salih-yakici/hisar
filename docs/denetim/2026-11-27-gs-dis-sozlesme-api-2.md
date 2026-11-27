# GS adım 3 — dış sözleşme onayı eki, K10 anahtar türü (public-api-engineer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: plan sürüm 6 §7 K10 (e1eea9dc)

---

Dış sözleşme onayı ekı — GS adım 3, K10 (public-api-engineer)

KARAR: VAR. Aşağıdaki seçimler adım 3'ün sözleşmesidir. Kod, docs/03 ve test bu metne uyarsa adım 3 commit'inde ayrıca dış sözleşme onayı istenmez; yalnızca hedefli bakışım yeterli olur. Önceki kaydın (`docs/denetim/2026-11-27-gs-dis-sozlesme-api.md`, ŞARTLI, 10 şart) şartları aynen geçerli.

## 1. Hata kodu ve HTTP durumu: mevcut `forbidden`, 403. Yeni kod yok.

Gerekçe:
- **Aynı anlamın emsali var.** `/v1/runs` aynı ret için aynı kodu döndürüyor (`backend/modules/harness/services/run_service.py:337-339`, `_api_only`: `AppError("forbidden", 403, "Çalıştırma API'si yalnızca kurumun API anahtarıyla")`). docs/03'te karşılığı iki yerde var: portal-api hata tablosu ("`/v1/runs` portal / gömme anahtarıyla çağrıldı") ve Çalıştırmalar bölümü. `org_api_key_required` gibi yeni bir kod açarsak aynı anlam dış yüzeyde iki koda bölünür. Ya iki kod yan yana yaşar ya da `/v1/runs` için duyurulu bir kod değişikliği gerekir (ADR-099 tablosu). İkisi de gereksiz maliyet.
- **ADR-095 (her kod tek durum) sağlanıyor.** `forbidden` kodda ve docs/03'te her yerde 403. `backend/tests/test_error_codes.py` için yeni satır gerekmiyor; tablo hücresi zaten 403.
- **`Shared` kataloğuna girmiyor.** `backend/hisar_core/errors.py` `Shared` içinde `forbidden` yok. Kod tabanında `AppError("forbidden", 403, …)` olarak modüllerde yazılıyor (studio, platform, harness, portal voice). Bu adımda kataloğa taşımak plan dışı ve platform-engineer'ın işi; voice da aynı biçimi kullansın.
- **Ön yüzde değişiklik yok.** `frontend/src/lib/errors.ts:35` `forbidden` karşılığını zaten taşıyor; `errors-voice.ts` ve `locales/en/errors.json` için ek satır gerekmiyor. Bu uç portalda tüketilmiyor.
- **Mesaj.** Mesaj sözleşme değil, ama tutarlı olsun: `"Görüşme sonuçları yalnızca kurumun API anahtarıyla okunur"`. Anahtarın amacını, aliası ya da bağlı kişiyi mesaja yazma.

Ret kuralı (sözleşme gereği; uygulama voice-engineer'ın):
- Kural "amaç yok" olsun: `metadata.purpose` hiç yoksa (ya da boşsa) kabul, dolu her değer ret.
- `INTERNAL_PURPOSES` listesine dayanılmasın. Bu liste `task` amacını içermiyor (`backend/modules/platform/contract/records.py:23`). `mcp-oauth` gibi başka amaçlar da var, ileride yenisi eklenebilir. Liste kuralı varsayılan olarak açık kalır; "amaç yok" kuralı varsayılan olarak kapalı.
- Security'nin şartına uygun olarak ayrı bağımlılık (`org_api_key`) yazılsın; `api_key`'e bayrak eklenmesin.

Denetim sırası (sözleşmenin parçası):
1. `not_authenticated` / `invalid_api_key` (401)
2. `key_not_bound_to_tenant` / `tenant_not_active` (403; anahtar doğrulamasından gelir)
3. **`forbidden` (403): amaçlı anahtar.** Kurum belirteci doğrulamasından önce. Bu yüzden bu uçlarda `invalid_org_token` hiç dönmez; hata listesine yazılmaz.
4. Girdi (`validation_error` 422)
5. İş kodları (`call_outcome_not_found` 404, `analysis_pending` 409)

## 2. docs/03 değişiklikleri (voice-engineer, kodla aynı commit'te)

a) "Görüşme sonucu (GS, ADR-100)" girişindeki şu cümle:
"Kurumun API anahtarı yeter (`/v1/audio/batches` gibi; K4): anahtar kurumun bütün görüşme sonuçlarını okur."
şununla değişsin:
"Yalnızca kurumun API anahtarı kabul edilir (müşterinin portalda API anahtarları sayfasında oluşturduğu anahtar; K4, K10): anahtar kurumun bütün görüşme sonuçlarını okur. Portalın sohbet ve iş anahtarları, gömme oturumu ve otonom görev anahtarları gibi iç anahtarlar `forbidden` (403) alır; geçerli bir kurum belirteci eşlik etse de sonuç değişmez."

b) Hata kodları maddesinde `key_not_bound_to_tenant`, `tenant_not_active` (403) satırından hemen sonra:
"`forbidden` (403 — kurum API anahtarı değil: portal, gömme ya da görev anahtarı; kurum belirtecine ve girdiye bakılmadan),"

Maddenin son cümlesi "Kimlik girdiden önce denetlenir." şununla değişsin:
"Sıra: kimlik (401) → anahtar türü (403) → girdi (422) → sonuç (404 / 409)."

c) Hata biçimi › portal-api hata kodları tablosundaki `forbidden` satırının "Ne zaman" hücresi:
"Rol yetersiz (kendi kiracısında); `/v1/runs` portal / gömme anahtarıyla çağrıldı; `/v1/audio/calls/…/outcome(s)` kurum API anahtarı dışında bir anahtarla çağrıldı"
HTTP hücresi 403 kalır; tek durum korunur.

d) Ses hata listesindeki (docs/03 ~1730) "(görüşme sonucu; aşağıda)" ekine `forbidden` eklenmez. Orada genel kodlar listeleniyor, `forbidden` yalnızca bu iki uca özgü ve aşağıdaki bölümde yazılı.

## 3. Sözleşme testinde sabitlenecekler (`backend/tests/db/test_call_outcomes_api.py`; testi voice-engineer yazar, ben onaylarım)

Testler iki uca birden parametreli koşsun: `GET /v1/audio/calls/{id}/outcome` ve `GET /v1/audio/calls/outcomes`.

1. **Amaç başına ret.** `portal-chat`, `portal-job`, `embed`, `task`, `system-ingest` ve listede olmayan bir amaç (ör. `mcp-oauth`) için:
   - 403, `error.code == "forbidden"`
   - `set(error) == {"code", "message", "request_id"}`, `error.request_id == x-request-id`
   - Gövdede sonuç alanı ya da sayı yok
2. **Geçerli kurum belirteci ret kararını değiştirmez.** `portal-chat` + aynı kurumun geçerli belirteci, belirteçteki izinlerde `voice.calls.view` de olsa → 403 `forbidden`.
3. **Ret kurum belirtecinden önce.**
   - `portal-chat` + belirteç başlığı yok → 403 `forbidden`, 401 `invalid_org_token` değil.
   - `portal-chat` + bozuk belirteç → yine 403 `forbidden`.
   - Sahte belirteç doğrulayıcı hiç çağrılmamış olmalı (çağrı sayısı 0).
4. **Ret girdiden önce.** Amaçlı anahtar ile bozuk `call_id`, `limit=0` ya da saat dilimsiz `since` → 403, 422 değil.
5. **Pozitif kontrol.** Amaçsız kurum anahtarı aynı isteklerde 200. Mevcut testler bunu zaten kapsıyorsa birini parametreye bağlamak yeter.
6. **Retçe denetim kaydı yok.** Reddedilen istek `voice.call_outcome_read` / `voice.call_outcomes_listed` yazmaz.
7. **Kimlik önce.** Mevcut 401 testleri (başlık yok, geçersiz anahtar) olduğu gibi kalsın.

## 4. Dış sözleşme değişiklikleri tablosu (ADR-099): satır GEREKMEZ

- İki uç henüz yayımlanmadı: adım 3 commit'lenmedi, main'de ve sunucuda yok.
- "Anahtar yeter" metni yalnızca commit'lenmemiş taslakta duruyordu; hiçbir istemci eski davranışı görmedi.
- `forbidden` kodu ve 403 durumu da değişmiyor.
- Satır, ancak bu uçlar yayımlandıktan sonra kabul edilen anahtar kümesi değişirse gerekir.

## Kapsam dışı not (İleride, yöneticiye)

`/v1/runs`'un `_api_only` kuralı yalnızca `portal-chat` ve `embed` amaçlarını reddediyor. `portal-job`, `task` ve `system-ingest` için docs/03'teki "yalnızca kurumun API anahtarı" ifadesiyle tam örtüşmüyor. Bu iş GS'nin kapsamında değil; ayrı planda agent-engineer ve security'ye öneri olarak gitsin. Şimdi değiştirilmesin.

Başvurulan dosyalar:
- /Users/salihyakici/Documents/hisar/backend/hisar_core/errors.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_service.py
- /Users/salihyakici/Documents/hisar/backend/modules/platform/contract/records.py
- /Users/salihyakici/Documents/hisar/backend/modules/platform/contract/core.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/api/public.py
- /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-security-veto.md
- /Users/salihyakici/Documents/hisar/frontend/src/lib/errors.ts
- /Users/salihyakici/Documents/hisar/backend/tests/test_error_codes.py

Dış sözleşme: onay (VAR). Değişiklik notu satırı: gerekmez (uç yayımlanmadı).
