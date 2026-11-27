# GS — security veto turu (security, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: webhook olayı (2c), voice_call_outcomes (2d), dış okuma (adım 3, commit öncesi) ve adım 3b yolu

---

Veto: VAR (dış okuma: anahtar türü ve Traefik yolu). Karar ŞARTLI: aşağıdaki şartlar 1–3 karşılanınca veto kalkar.

Yüzey bazında:
- **Yüzey 1, webhook olayı `voice.call.outcome_recorded` (commit'li, 2c): VETO YOK.**
- **Yüzey 2, `voice_call_outcomes` tablosu (commit'li, 2d): VETO YOK.** Şart 2 bu yüzeyin verisini de düzeltir, ama 2d'yi geri almayı gerektirmez.
- **Yüzey 3, dış okuma (commit edilmemiş, adım 3 ve 3b): ŞARTLI.** Adım 3 şart 1 ve 2 olmadan commit edilmez. Şart 3 adım 3b'nin kabul ölçütüdür.

## Şartlar

**1. [YÜKSEK] Dış sonuç uçları yalnızca kurum API anahtarını kabul etsin.**
Dosya: `backend/modules/voice/api/public.py:43-51` (`api_key`), `:278-292`.
- **Sorun:** `api_key` ayrım yapmıyor. Amacı (`metadata.purpose`) olan her anahtarla bu uçlar kurumun bütün görüşme sonuçlarını okuyabiliyor: `portal-chat`, `portal-job`, `embed`, `task`, `system-ingest`.
  - `portal-chat` kurum belirteciyle kişiye bağlanır. Bu anahtar her üyeye basılır (sohbet, sesli görüşme), yalnızca owner/admin'e değil.
  - Portalda görüşme verisi `Perm.VOICE_CALLS_VIEW` ister (`access_map.py:299-301`). Dış uç kişinin iznine hiç bakmıyor. Sonuç: izni olmayan bir üyenin oturum anahtarı kurumun bütün sonuçlarını, maskeli metinler dahil, okuyabilir.
  - K4 "kurumun anahtarı yeter" kararı müşterinin API anahtarları sayfasında oluşturduğu anahtarı kapsar. Bu iç ve geçici anahtarlar o kapsamda değil (§7.18, en az yetki).
- **Neden KRİTİK değil:** anahtarın tarayıcıya gitmediğini kodda doğruladım.
  - `apps/portal_api/api/voice/agent.py:93-97`: anahtar yalnızca Redis biletinde (60 sn, tek kullanım), voice-agent sunucu tarafında okuyor.
  - `embed_service.py:232-246`: gömme anahtarı portal-api'de kalıyor, istemciye dönmüyor.
  - Agent-service anahtarı yalnızca LiteLLM'e ve LiteLLM MCP geçidine geçiriyor (`harness/adapters/litellm*.py`). Sandbox'a ya da ön yüze giden bir yol bulmadım.
  - Yani risk derinlemesine savunma ve izin tutarlılığı, açık bir sızıntı değil.
- **Çözüm:**
  - Bu iki uca ayrı bir bağımlılık yazılsın, ör. `org_api_key`. Mevcut `api_key`'e bayrak parametresi eklenmesin. `metadata.purpose` taşıyan anahtar reddedilsin; müşteri anahtarında amaç yok, metadata'yı yalnızca master key yazar.
  - Ret, kurum belirteci doğrulamasından önce yapılsın.
  - Hata kodu ve HTTP durumunu `public-api-engineer` seçer; önerim mevcut `forbidden` ile 403. docs/03'e "yalnızca kurum API anahtarı" cümlesi eklensin.
  - `tests/db/test_call_outcomes_api.py`'ye test: geçerli kurum belirteciyle `portal-chat` reddediliyor, `embed` ve `task` de reddediliyor.
  - TL'nin seçebileceği alternatif: `portal-chat` yalnızca bağlı izinlerde `voice.calls.view` varsa kabul edilir, öteki amaçlı anahtarlar reddedilir. Daha karmaşık; önerim ilki.

**2. [ORTA, şart] `invalid` alanındaki `reason` reddedilen değeri taşımasın.**
Dosya: `backend/modules/studio/contract/outcome.py:141-144` (`_in_range` → `f"aralık dışı: {value}"`), `:171-174` (`_day_offset` → `f"tarih aralık dışı: {day}"`).
- **Sorun:** ADR-100 madde 3'e göre kural dışı değer kayda geçmez. Oysa değer `statuses.reason` içinde saklanıyor ve dış uçtan dönüyor.
  - `NUMBER_LIMIT = 10**12` 11 haneli TC kimlik numarasını ve telefonu kapsar. Örnek: modelin 0–10 aralıklı bir tam sayı alanına yazdığı kimlik numarası maskesiz kalır, çünkü maske yalnızca `text` alanına uygulanıyor.
  - Doğum tarihi gibi tarihler için de aynısı geçerli.
  - `mesai dışı: HH:MM`, `uzunluk N > M` ve `listede yok` içerik taşımıyor, kalabilir.
- **Çözüm:** neden yalnızca kuraldan yazılsın, ör. `aralık dışı (en az 0, en çok 10)` ve `tarih izin verilen aralığın dışında`. Bu studio sözleşmesi, sahibi platform-engineer. Birim testi reddedilen değerin `reason`'da geçmediğini ölçsün. 2d sunucuya dağıtılmadıysa eski satır yok; dağıtıldıysa kapsam TL'ye.

**3. [ORTA, şart, adım 3b] Traefik'te `PathPrefix` değil, yalnızca bu iki yol açılsın.**
Dosya: `infra/traefik/dynamic.yml:207-216` (`voice-public`), `infra/traefik/check-routes.sh`.
- **Sorun:** `PathPrefix('/v1/audio/calls/')` ileride `/v1/audio/calls/*` altına eklenen her ucu güvenlik turu olmadan dışarı açar. Bugünkü kural yolları tek tek listeliyor. Planın kendi 3b kabulü de "başka `/v1/audio/calls…` yolu deny" diyor ve önek bununla çelişiyor.
- **Çözüm:**
  - Kural: `Path('/v1/audio/calls/outcomes') || PathRegexp('^/v1/audio/calls/[0-9a-fA-F-]{36}/outcome$')`. Emsal aynı dosyada, satır 99'da PathRegexp; Traefik v3.7.13.
  - `check-routes.sh` iki yolun voice-service'e gittiğini doğrulasın; `/v1/audio/calls/<id>`, `/v1/audio/calls/<id>/outcome/x` ve `/internal/voice/calls` için deny beklesin.
  - Bu, planın kabul ölçütünü daraltmıyor, karşılıyor. Yine de planda `PathPrefix` yazdığı için yönetici `planner`/`auditor`'a not düşsün.

## Bulgu olmayan kontroller (koddan doğrulandı)

- **Webhook gövdesi:** içeriksiz.
  - `_open_call_outcome` gövdesi yalnızca `{"call_id"}` (`workflows/webhook.py:37`). Zarf `source_payload`'dan geliyor: kimlik kaynaktan uuid5, sır içermiyor.
  - Deneme teslimi `TEST_DATA` ile `{"call_id": "test", "test": true}` gönderiyor, yalnızca abone olunan olay için, `WEBHOOKS_MANAGE` izniyle.
  - Kiracı bağlamı DBOS `datasource.transaction` içinde iş akışı argümanından kuruluyor (`hisar_core/durable.py:187-195`). Abone sorgusu ayrıca `tenant_id = :t` ile süzülüyor.
  - Teslim yolu, imza ve SSRF/çıkış (`webhook_service`, `clean_url`) 2c'de değişmedi.
- **Tablo (göç 0114):** RLS + FORCE var, `USING` ve `WITH CHECK` var, `hisar_ro`'ya REVOKE var.
  - `(tenant_id, call_id)` üzerinden `voice_calls`'a FK `ON DELETE CASCADE`. Görüşme ya da kurum silinince sonuç da gidiyor.
  - Tablo `TENANT_TABLES` listesinde. Downgrade yazılmış.
  - Okuma tek sorguda `tenant_id = :t` ile yapılıyor, başka kurum için tek 404 dönüyor. Testi `test_not_found_is_one_code_pending_is_409`; listede başka kurum yok, testi `test_cursor_walks...`.
- **Maske kurum ayarıyla kapatılamıyor.** `mask_for_storage`, `enabled=True` yapıyor, paketteki bütün varlıkları `MASK`'a zorluyor ve kurumun kendi kurallarının eylemini `MASK` yapıyor. Kurum korumayı kapatsa da paket uygulanır.
  - Desen paketi yoksa voice-worker açılmıyor (`build_call_analysis` → `load_pack`), yani sonuç maskesiz yazılmıyor.
  - Metin önce `max_length` ile doğrulanıyor; maskeden önceki kırpma deseni bölmüyor.
- **Loglar içeriksiz.** `voice.call_outcome_schema_invalid`, `voice.call_outcome_no_timezone`, `voice.call_outcome_retention_failed` ve `voice.call_outcome_retention` yalnızca `tenant_id` ya da sayı taşıyor. Okuma tarafında log yok.
- **Denetim kaydı:** `detail` alanında yalnızca `by` (anahtar takma adı ya da kişi) ve `count` var; değer, neden ve süzgeç değeri yok. Testi `test_reads_are_audited_without_values`.
- **Saklama:** sonucun silinmesi döküm silinmesinden ayrı adımda koşuyor; biri düşerse öteki yine koşuyor (`CallRetention.run`). En az 1 gün. Varsayılan 365 gün kısıttan geliyor (K8). Döküm silinince sonuçta yalnızca tur numaraları kalıyor, metin kalmıyor.
- **Bilet:** şema taslaktan değil yayın sürümünden alınıyor. Görüşme özeti iç uca (`/internal/voice/calls`) gidiyor, bu uç Traefik'ten açılmıyor.

Koşulan testler: koşulmadı. Karar kodun okunmasına dayanıyor (§11 bağımsızlık); testcontainers'lı DB testlerini (`tests/db/test_call_outcomes_api.py`) yönetici ya da `reviewer` koşmalı.

Doğrulanamayan risk:
- Kişisel bir kayıt sahibinin (KVKK ilgili kişi) talebiyle tek görüşmeyi ya da sonucunu silen bir yol bulamadım. Bugün yalnızca saklama süresi ve kurum silme (CASCADE) var. Sonuç 365 gün tutulduğu için kişi bazlı silme ihtiyacı TL ve ürün kararı.
- Tam sayı veya tutar alanına müşterinin bilerek kişisel veri tanımlaması (`ok` değeri maskesiz) ADR-100 tasarımı gereği. Kurumun sorumluluğu olarak aydınlatma metnine yazılması önerilir.
- `/v1/audio/calls/*` uçlarında ayrı hız sınırı yok. Kimlikler UUID olduğu için tahminle tarama pratik değil, ama liste ucu anahtar başına sınırsız sayfalanabiliyor. Gerekirse kurum kısıtıyla bir kova eklenebilir.

Rapor satırı: security veto — ŞARTLI (şart 1 ve 2 adım 3 commit'inden önce, şart 3 adım 3b kabulünde; 2c ve 2d için veto yok)
