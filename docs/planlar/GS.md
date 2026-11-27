# GS — Görüşme sonucu şeması: asistanın topladığı veriyi şemaya göre kaydetme ve dışarı verme

**Durum: sürüm 14 (2026-11-27). TL onaylı (2026-11-27 — "Onayla (Önerilen)"); denetmen 14. tur bekliyor.** Sürüm 14 yalnızca 13. turun şartlarını işler (`docs/denetim/2026-11-27-gs-tasarim-13.md`, ŞARTLI UYGUN: bulgu 1–3, plan metni). Sürüm 13 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K18 "Kurum saatiyle 2026-11-27 14:05 (Önerilen)"). Sürüm 13 adım 5a uygulamasında çıkan iki sözleşme ayrıntısını ve hedefli incelemenin (`docs/denetim/2026-11-27-gs-inceleme-5a.md`, DÜZELTİLMELİ) tasarım bulgularını işler; adım 4 uygulandı (1f6f7eb8). Sürüm 12 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); 12. tur UYGUN (`docs/denetim/2026-11-27-gs-tasarim-12.md`). Sürüm 12 yalnızca 11. turun şartlarını işler (`docs/denetim/2026-11-27-gs-tasarim-11.md`, ŞARTLI UYGUN: bulgu 1–5). Sürüm 11 TL onaylı (2026-11-27 — "Onayla (Önerilen)"). Sürüm 11 yalnızca 10. turun şartlarını işler (`docs/denetim/2026-11-27-gs-tasarim-10.md`, ŞARTLI UYGUN: bulgu 1–5). Sürüm 10 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K15, K16, K17). Sürüm 10 yalnızca 9. turun şartlarını işler (`docs/denetim/2026-11-27-gs-tasarim-9.md`, ŞARTLI UYGUN: bulgu 1–7). Sürüm 9 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K12 "Asistan seçili, alan başına sütun (Önerilen)", K13 "Ses kartının altında (Önerilen)"). Sürüm 9 yalnızca Faz 2'yi ayrıntılandırır (TL: "Faz 2 planına geç"); Faz 1 (adım 0–3c) main'de (PR #8, b2d32d5f; teslim kapısı UYGUN `docs/denetim/2026-11-27-gs-teslim-faz1-2.md`). Sürüm 8 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); 8. tur UYGUN (`docs/denetim/2026-11-27-gs-tasarim-8.md`). Sürüm 8 yalnızca 7. turun şartlarını işler (`docs/denetim/2026-11-27-gs-tasarim-7.md`, ŞARTLI UYGUN: şart 1–2, adım 3c). Sürüm 7 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K11 "Borcu da çözerek tamamla"). Security 3b deseni onayı `docs/denetim/2026-11-27-gs-security-veto-2.md` (veto yok); public-api-engineer şart 4 yeniden onayı `docs/denetim/2026-11-27-gs-dis-sozlesme-api-3.md` (VAR; docs/03 cümlesi o kayıttaki metinle). Sürüm 7 6. turun şartlarını işler (`docs/denetim/2026-11-27-gs-tasarim-6.md`, ŞARTLI UYGUN: şart 1–2, bulgu 3–4). Sürüm 6 TL onaylı (2026-11-27 — "Onayla (Önerilen)"). Sürüm 6 security veto turunun şartlarını (`docs/denetim/2026-11-27-gs-security-veto.md`, ŞARTLI: şart 1–3) ve adım 3 uygulamasında çıkan dosyaları işler; adım 0–2e uygulandı. Sürüm 5 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); 5. tur UYGUN (`docs/denetim/2026-11-27-gs-tasarim-5.md`). Sürüm 4 TL onaylı ("Onayla (Önerilen)"; K9 "Abone olduğu olayı göndersin (Önerilen)"); 4. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-4.md`, şartlar 1–2). Sürüm 5 yalnızca bu şartları işler. Sürüm 3 TL onaylı ("Onayla (Önerilen)"); 3. tur UYGUN (`docs/denetim/2026-11-27-gs-tasarim-3.md`); adım 0, 1, 1b, 2a, 2b, 2c uygulandı. Sürüm 4 uygulamada çıkan dört eksiği işler (TL: "Plana ekle, sürüm 4 (Önerilen)"): maske paketinin voice-worker'a bağlanması, göç numaraları, deneme teslimi (K9), dış olay adı onayı; 2c hedefli reviewer'ının "Denetmene" notları. Sürüm 2 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K4 "Kurumun anahtarı yeter (Önerilen)", K8 "Ayrı kısıt, 365 gün (Önerilen)", K7 "Ölçüm sonda (Önerilen)"); 2. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-2.md`, şartlar 1–3, düzeltme 4). Sürüm 3 yalnızca bunları işler. TL isteği: "sanal asistanların kaydettiği veriyi webhook ile ayrı
bir yere store etmek lazım … Yarın başka bir senaryo geldiğinde memnuniyet gibi bunu da kaydedebilmek lazım"; tasarım
sayfası (https://claude.ai/artifact/XGEvxKNJHd2kxJfHpKpWPo) için TL: "görüşme şeması uygundur. Postgre Jsonb ile
planla yapalım. Yalnız burada bu sonucu kaydetmek istediğimizde kullanalım, her yazışmayı buraya yazmasını istemiyorum.
Bunu seçebilmemiz lazım." Sürüm 1 TL onaylı ("Onayla (Önerilen)"; K2 "Anahtar + koşul (Önerilen)", K1 "Ana oturum
(Önerilen)"); tasarım kapısı ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim.md`, şartlar 1–13, düzeltmeler 14–16).
Sürüm 2 şartları işler; K4 (dış API yetkisi), K7 (eşik) ve K8 (sonucun saklama süresi) yeni TL kararı ister.

Tasarım sayfası kararları (TL "uygundur"): kontrol listesi ayrı · ilk sürüm sesli görüşme, şema tanımı kanaldan
bağımsız · sonuç kalır, döküm saklama süresinde silinir · webhook + API + CSV · memnuniyet şablonu.

## Bugün (ölçüldü)

- **Asistan tanımı:** `modules/studio/contract/definition.py:139` `Definition` (322 satır), ses kanalı `VoiceChannel`
  (`checklist`, en çok 10). Sonuç şeması yok. Yayın sürümü `records.py:38` `published_version`; belirli sürümün tanımı
  `contract/assistants.py:112` `AssistantCatalog.get(tenant_id, slug, version=…) -> StoredAssistant` (`published(...)`
  yalnızca kimlik kartı döndürür, tanım yok).
- **Bilet:** `apps/portal_api/api/voice/agent.py:70–100` — bilet **taslak** tanımdan (`assistant.definition.voice`)
  kuruluyor, yayın sürümü yalnızca var mı diye denetleniyor (`:83`). voice-agent kayıt gövdesine kontrol listesini
  aynen koyar (`infra/voice-agent/agent/session.py:56, :81, :262`), voice-service `voice_calls.checklist`'e yazar
  (`modules/voice/adapters/pg_calls.py:25–56`).
- **Analiz:** voice-worker `CallAnalyzer.analyze` (`modules/voice/services/call_service.py:65–95`) tek model çağrısı,
  katı JSON şeması (`domain/call_analysis.py:54–68`, null olabilen alan yok), `save_analysis` ayrı `tenant_session`
  (`pg_calls.py:74–84`; her yöntem kendi oturumunu açar). Analiz yalnızca `voice_call_analysis = 1` ve şifreleme varken.
- **Saklama:** `purge_transcripts` (`pg_calls.py:93–`) özet, neden, kontrol listesi ve turları siler; görüşme satırı kalır.
- **Webhook (harness, ADR-048):** olaylar `run.*` (`modules/harness/domain/webhook.py:14`; göç 0041 `CHECK (events <@
  ARRAY[…])`; `apps/portal_api/api/harness/schemas.py:15` `Literal` + `max_length=3`; ön yüz
  `features/webhooks/components/webhooks-panel.tsx:35–39` `enumMap`). Gövde içeriksiz (§7.7). Teslim kimliği rastgele
  (`webhook_delivery.py:26` `evt_{uuid4}`), `webhook_service.py:37–41` her hedefe ayrı `add_delivery`, tabloda kaynak
  anahtarı yok (0041:75–88) — tekilleştirme yok.
- **Olay altyapısı:** `hisar_core/jobs.py` `JobEvents` (abonesiz olay yayımlanamaz). Voice bugün olay yayımlamıyor;
  voice-worker bağlamasında `JobEvents` yok.
- **Maske:** `StorageMasker` **conversations** sözleşmesi (`conversations/contract/services.py:29`), platform uygulaması
  `GuardrailStorageMasker` (`uow.guardrails` okur). Saf maske `mask_for_storage` bağdaştırıcıda
  (`platform/adapters/guardrail_storage_masker.py:13`); sözleşmede `preview`, `GuardrailSettings`, `Pack`. Kurumun koruma
  ayarını okuyan sözleşme düzeyinde okuyucu yok (`GuardrailRepository` yalnızca `platform/ports/core.py:188`).
- **Dış API ve izin:** API anahtarı izin taşımaz (`platform/contract/core.py:75–79`); `/v1/audio/batches` izinsiz, kurum
  anahtarı yeter. Traefik `voice-public` kuralı tek tek yol listeler (`infra/traefik/dynamic.yml:207–215`: transcriptions,
  speech, voices, normalize, detect, batches); geri kalanı `litellm-closed` (`deny`, `:216–221`).
- **Sahiplik testi:** §2 tablo listesinden okur (`backend/tests/test_modules.py:92–93`). Göç başı `0112`.

## Tasarım

### 1. Şema tanımı (studio, kanaldan bağımsız)
- Yeni sözleşme dosyası `modules/studio/contract/outcome.py` (definition.py 400 satırı aşmasın): `OutcomeSchema`
  (`enabled: bool = False`, `name`, `fields` ≤ 20, `record_when: RecordWhen | None`), `OutcomeField` (`key`
  `^[a-z][a-z0-9_]{0,39}$` tekil, `type`, `rule`, `description` ≤ 200), tür kayıt defteri (§5 O: tür → kural doğrulayıcı
  ve değer doğrulayıcı, `if/elif` yok).
- Türler: `integer` {min, max} · `choice` {values 2–20} · `boolean` · `text` {max_length ≤ 500} · `date` {min_days,
  max_days} · `datetime` {aynı + isteğe bağlı mesai saatleri} · `money` {currency ISO 4217, min, max}.
- **Değer doğrulaması tek yerde:** aynı dosyada saf fonksiyon `validate_value(field, raw, call_date, tz) → (value, status,
  reason)` — kanaldan bağımsız; voice çağırır.
- `Definition.outcome: OutcomeSchema | None = None` (kökte). `None` iken `to_dict` ve parmak izi değişmez (test).
  `DefinitionIO.outcome: OutcomeIO | None = None`, `template_export` taşır; `openapi.json` / `api-types.gen.ts` yeniden
  üretilir (`Bağlı dosya:` satırı).

### 2. Kayıt seçimi (K2: anahtar + koşul)
- Sonuç yalnızca **yayın sürümünde `outcome.enabled = true`** olan asistanın görüşmelerinde; kapalıyken analiz istemi ve
  şeması bayt bayt bugünkü gibi (gerileme testi), satır yazılmaz.
- `record_when: {field, equals}` tutmazsa satır yazılmaz (görüşme kaydı ve analizi her zamanki gibi).

### 3. Bilet ve kayıt
- Şema ve sürüm **yayın sürümünden**: `api/voice/agent.py` bileti kurarken studio
  `AssistantCatalog.get(tenant_id, slug, version=published_version)` ile yayın tanımının `outcome`'unu (yalnızca
  `enabled` ise) ve `published_version`'ı bilete koyar (kişinin düzenleme kademesi gerekmez). (Ses ayarlarının bugün taslaktan gelmesi
  bu planın konusu değil; İleride.)
- voice-agent kayıt gövdesine aynen koyar (kontrol listesi yolu); voice-service `voice_calls.outcome_schema jsonb NULL`
  ve `voice_calls.assistant_version int NULL` sütunlarına yazar.

### 4. Çıkarma, doğrulama, maske (voice)
- **Paket (sürüm 4):** KVKK desen paketi (`catalog/guardrails/kvkk.yaml`) voice-worker'a bağlanır: compose'ta
  voice-worker'a `../catalog/guardrails:/etc/hisar/catalog/guardrails:ro` ve `GUARDRAIL_PACK_FILE`; `VoiceSettings`
  `guardrail_pack_file` (varsayılan depo yolu). Paket yoksa voice-worker açılmaz (sonuç maskesiz yazılmaz).
- Analiz aynı tek çağrıda: `analysis_schema`'ya `outcome` nesnesi (her alan `{value, turn}`, `value` türüne göre null
  olabilen tip); prompt'a görüşme tarihi ve kurum saat dilimi.
- Platform her değeri `validate_value` ile denetler → `ok` / `unanswered` / `invalid` (+ `reason`).
- `text` değerleri maskelenir: voice kendi portunu tanımlar (`modules/voice/ports.py` › `TextMasker`); bağdaştırıcı
  voice-worker bağlamasında (bağlama katmanı bağdaştırıcıyı import edebilir) platform bağdaştırıcısındaki
  `mask_for_storage` ve adım 1b'deki okuyucuyla kurulur. **Adım 1b zorunlu:** platform sözleşmesine kurumun koruma
  ayarını okuyan dar `GuardrailSettingsReader` (platform-engineer). conversations sözleşmesine bağlanılmaz (B2).
- **Tek transaction:** analiz güncellemesi, sonuç satırı ve olay kuyruklaması aynı `tenant_session`'da (`PgCallLog`'a
  `save_analysis(…, outcome)`; ayrı `pg_call_outcomes` oturumu yok). Olay yalnızca `analysis_status = 'pending'`
  güncellemesi satır etkilediyse ve sonuç yazıldıysa yayımlanır.

### 5. Saklama (voice, JSONB)
- Göç `0113_gs_voice_call_outcomes`: tablo `voice_call_outcomes` (`tenant_id`, `call_id` PK birlikte, FK `voice_calls`
  ON DELETE CASCADE, `assistant`, `assistant_version`, `schema_name`, `values jsonb`, `statuses jsonb`, `turns jsonb`,
  `created_at`); RLS + FORCE + politika (USING, WITH CHECK); dizin `(tenant_id, assistant, created_at)`;
  `REVOKE ALL … FROM hisar_ro` (0092 emsali); `voice_calls.outcome_schema`, `voice_calls.assistant_version`.
  GIN dizini yok (onu kullanan sorgu yok; ihtiyaç gelince). Geri dönüş: tablo ve sütunlar düşer.
- **K3 + K8:** döküm saklama süresinde silinir, sonuç kalır; sonuç için ayrı kısıt `voice_call_outcome_retention_days`
  (`limits.toml`, panel; önerilen varsayılan 365) — süresi dolan sonuç silinir (mevcut `CallRetention` işine bir adım).

### 6. Olay ve webhook (voice → harness, B4)
- Olay sınıfı `modules/voice/contract/events.py` › `CallOutcomeRecorded` (`NAME = "voice.call_outcome_recorded"`,
  argümanlar yalnızca `tenant_id`, `call_id` — §2 DBOS kuralı). Voice-worker bağlamasına `JobEvents` ve `Subscription`
  (tüketici `WEBHOOK_APP`, kuyruk `WEBHOOK_QUEUE`, iş akışı `harness.on_call_outcome`).
- Harness tüketicisi: kurumun `voice.call.outcome_recorded` olayına abone webhook'larına teslim kaydı açar. **Tek
  DBOS transaction'ı (§8, sürüm 5):** abone listesi, teslim kayıtları (`ON CONFLICT DO NOTHING`) ve teslim işlerinin
  kuyruklanması tek `@datasource.transaction` içinde (`hisar_core.durable.datasource`, kiracı bağlamı oturumda; kuyruk
  `DbosJobs(datasource.session(), client)`); adım sonucu yalnızca açılan teslim sayısı. Emsal harness olay tüketicileri
  (`workflows/events.py`). webhook-worker'da `datasource` kurulu değilse bağlamaya eklenir. 7e04918a'daki düz adım bu
  biçimle değiştirilir (2c kapsamında). **Gövde
  içeriksiz:** `{id, type, created, data: {call_id}}` — asistan ve şema bilgisi dahil her şey API'den (harness voice
  tablosu okumaz, yeni DB rolü yok).
- **Tekilleştirme:** göç `0113_gs_webhook_source_key` (sürüm 4: 2c → 2d sırasıyla harness göçü önce; voice göçü
  `0114_gs_voice_call_outcomes`) — `webhook_deliveries.source_key text NULL` + tekil dizin
  `(tenant_id, webhook_id, event, source_key)`; teslim `ON CONFLICT DO NOTHING`; gövde kimliği `evt_<uuid5(NAMESPACE_URL, "hisar:<olay>:<source_key>")>`
  (`source_key = "voice.call_outcome_recorded:<call_id>"`). `run.*` olayları bugünkü gibi (`source_key` NULL). Aynı
  göçte `webhooks.events` CHECK'ine yeni olay.
- Olay adı (dış) `voice.call.outcome_recorded` (her analizde değil, sonuç yazıldığında) — public-api-engineer onayı:
  sürüm 4'te adım 2c'nin kapanışı olarak alınır (ad, gövde biçimi, docs/03 metni); kayıt `docs/denetim/` altında.
- **Deneme teslimi (K9):** portaldaki "deneme" düğmesi adresin abone olduğu ilk olayın gövdesini gönderir; görüşme
  sonucunda `data: {"call_id": "test", "test": true}`. Yalnızca görüşme sonucuna abone adres artık `run.completed`
  denemesi almaz. Test ve docs/03 satırı.

### 7. Dış API (sahip voice-engineer, onay public-api-engineer — §11, ADR-099)
- Yol `/v1/audio/calls/...`; Traefik `voice-public` kuralına yalnızca iki yol (sürüm 6, security şart 3; önek değil —
  ileride bu adres altına eklenen uç kendiliğinden dışarı açılmasın): `Path('/v1/audio/calls/outcomes') ||
  PathRegexp('^/v1/audio/calls/[^/]+/outcome$')` — tek segment, yalnızca `/outcome` soneki (sürüm 7, 6. tur şart 1:
  segment UUID'ye daraltılmaz ki bozuk kimlik Traefik'in gövdesiz 403'üne düşmesin, uygulamanın 422 `validation_error`'ı
  dönsün; security'nin bu desene onayı kayda geçer); `infra/traefik/check-routes.sh`'e satır (adım 3b, devops):
  - `GET /v1/audio/calls/{call_id}/outcome` → `{call_id, assistant, assistant_version, schema_name, created_at,
    outcome: {alan: {value, status, turn, reason}}}`; 404 `call_outcome_not_found` (yok / başka kurum / sonuç yok),
    409 `analysis_pending` (dış sözleşme onayı ve şartları: `docs/denetim/2026-11-27-gs-dis-sozlesme-api.md`).
  - `GET /v1/audio/calls/outcomes?assistant&since&until&limit&cursor` — `limit` tavanı kısıttan
    (`voice_outcomes_page_max`, önerilen 100); bozuk `cursor` / `since > until` → 422.
- Yetki K4: (b) — `/v1/audio/batches` deseni, kurumun anahtarı yeter. (a) anahtar kapsamı mekanizması ayrı plan +
  ADR + security veto. **K10 (sürüm 6, security şart 1):** bu iki uç yalnızca kurum API anahtarını (müşterinin API
  anahtarları sayfasında oluşturduğu; `metadata.purpose` taşımaz) kabul eder; portalın iç anahtarları (`portal-chat`,
  `portal-job`, `embed`, `task`, `system-ingest` — amaçlı her anahtar) reddedilir. Ayrı bağımlılık `org_api_key`
  (`modules/voice/api/public.py`; mevcut `api_key`'e bayrak eklenmez), ret kurum belirteci doğrulamasından önce. Hata kodu
  ve durumu public-api-engineer seçer (öneri `forbidden` 403); docs/03'e "yalnızca kurum API anahtarı".
- `invalid` alanın `reason`'ı reddedilen değeri taşımaz (sürüm 6, security şart 2; ADR-100 md. 3 "kural dışı değer kayda
  geçmez"): neden yalnızca kuraldan ve alanın tanımından. Adım 1c, `modules/studio/contract/outcome.py` (sürüm 7, 6. tur
  şart 2 — adıyla): değişir `_in_range` (`aralık dışı: {value}` → "aralık dışı (en az …, en çok …)"), tarih aralığı
  (`tarih aralık dışı: {day}` → "tarih izin verilen aralığın dışında"), mesai (`mesai dışı: {HH:MM}` → "mesai saatleri
  dışında (…–…)"); kalır metin uzunluğu (`uzunluk N > M`: reddedilen metnin içeriğini değil yalnızca uzunluğunu taşır —
  security "içerik taşımıyor"), seçim (`listede yok`). docs/03 › Görüşme sonucu'ndaki "`invalid`'de reddedilen sayı,
  tarih ya da saat `reason`'da görünebilir" cümlesi adım 3'te "`reason` reddedilen değeri taşımaz; yalnızca kuralı
  söyler" olur — public-api-engineer şart 4'ün yeniden onayı.
- Dış okuma ve CSV dışa aktarım denetim kaydına (`PgAuditLog`, görüşme detayı emsali).

### 8. Portal
- Asistan Ses sekmesinde "Görüşme sonucunu kaydet" anahtarı, alan düzenleyici (react-hook-form + zod), kayıt koşulu;
  analiz kapalıysa uyarı (K3).
- Görüşme detayında "Görüşme sonucu" bölümü (değer, durum, dayanak tura bağlantı); arka uç detay şeması
  (`api/voice/calls.py`) önce, ön yüz sonra.
- Görüşme listesinde asistan süzgeciyle CSV (sürüme göre sütunlar); `access_map.py` satırı.
- Webhook panelinde yeni olay (`EVENT_LABEL`, çeviri) — webhook olay değerini ekleyen arka uç adımından **önce**.

### 9. Şablon ve kalite (§11 ai-quality)
- `catalog/` memnuniyet şablonu: sonuç şeması + ses talimatı.
- Ölçüm seti `evals/voice_outcome/` (ai-quality yazar): memnuniyet şablonu için 10 döküm + beklenen alan değerleri, alan
  doğruluğu metriği. K7: eşik "ölçüm sonda" (TL kuralı) — sunucuda güçlü modelle koşulur, eşik sonuçtan sonra TL'ye;
  analiz istemi ve şablon bu kayıtla girer.

## Faz 2 ayrıntısı (sürüm 9)

### 4. voice port paketi
- `modules/voice/ports.py` 392 satır (§4 sınırı 400, 300 bölünme sinyali; Faz 1 teslim kapısı önerisi). 5a eklemeden önce
  `ports/` paketine bölünür: `core.py` (seslendirme, sözlük, kütüphane, toplu iş), `calls.py` (görüşme kaydı, analiz,
  sonuç okuma: `CallLog`, `PendingAnalysis`, `TextMasker`, `CallOutcomes`), `__init__.py` aynı adları dışa açar
  (harness `ports/` emsali). Davranış değişmez: hedefli testler, mimari ve pyright aynen yeşil.

### 5a. Detay ve CSV (portal arka ucu)
- **Detay:** `GET /api/voice/calls/{id}` yanıtına `outcome: {schema_name, assistant_version, created_at, fields: {alan:
  {value, status, turn, reason}}} | null` (dış uçla aynı alan şekli, domain `outcome_fields(stored)`; yok / şemasız / koşul
  tutmadı / süresi doldu → `null`, ayrım yok). `PgCallInsights.get` aynı transaction'da `voice_call_outcomes`'u okur
  (görüşme detayı zaten `voice.call_viewed` denetim kaydı yazıyor; ayrı kayıt yok). İzin değişmez: `VOICE_CALLS_VIEW`.
- **CSV:** `GET /api/voice/calls/outcomes.csv?assistant&start&end` (izin `VOICE_CALLS_VIEW`; `access_map.py` satırı;
  route `/{call_id}`'den önce tanımlı — yoksa `outcomes.csv` UUID doğrulamasında 422'ye düşer). `assistant` zorunlu (K12,
  yoksa 422). Gün süzgeci **görüşme tarihi** `voice_calls.created_at` üzerinde, kurum saat diliminde (liste emsali);
  aralık listeyle aynı kural (`_range`, `RANGE_MAX_DAYS` = 366, varsayılan son 30 gün; aşarsa 422).
  - Sözleşme yöntemleri (`CallInsights`; sözleşme yalnızca stdlib / `hisar_core` / öteki sözleşmeleri import eder —
    `test_modules`): `outcome_schemas(tenant_id, assistant, start, end, timezone, viewer) -> list[OutcomeSchema]`
    (studio sözleşme tipi; dönemdeki görüşmelerin `voice_calls.outcome_schema` anlık görüntüleri, sürüme göre yeniden
    eskiye; akıştan önce **bir kez** çağrılır ve aynı transaction'da `voice.call_outcomes_exported` denetim kaydını yazar:
    `detail = {by: viewer, assistant, start, end}`, `viewer` = `principal.subject`, görüşme detayının `get(..., viewer)`
    emsali) ve `outcome_rows(tenant_id, assistant, start, end, timezone, after: OutcomePosition | None, limit) ->
    list[ExportedOutcome]` (kayıt yazmaz; anahtar kümeli, `(voice_calls.created_at, call_id)` sırası — görüşme tarihi;
    dönen her öğede `call_at` dolu). `StoredOutcome`, `ExportedOutcome(call_at: datetime, outcome: StoredOutcome)` ve
    `OutcomePosition = tuple[datetime, UUID]` sözleşmede (`contract/calls.py`); `domain/call_outcome.py` ve Faz 1
    `adapters/pg_call_outcomes.py` oradan import eder (bayrak parametresi yok, §4.2.4). Her çağrı kendi kısa
    transaction'ında (Faz 1 `PgCallOutcomes.page` deseni); parçalar arasında gelen yeni sonuç sırada sonda görünür ya da
    dışarıda kalır — docs/03'e bir cümle. `Position` adı domain'de kalmaz (takma ad yok): `encode_cursor` /
    `decode_cursor` ve bütün başvurular (`ports/calls.py`, `api/public.py`, `services/call_outcomes.py`, Faz 1 adaptörü)
    sözleşmedeki `OutcomePosition` / `StoredOutcome`'u kullanır.
  - Router `outcome_schemas`'ı (denetim kaydı ve olası veritabanı hatası) `StreamingResponse` kurulmadan önce çağırır,
    sonucu `CallOutcomeExport.lines(schemas, ...)`'a verir — hata yarım dosya değil doğru HTTP durumuyla döner.
  - **Sürüm 13 (uygulamada çıkan):** (1) voice sözleşmesi studio sözleşmesini çalışma anında içe aktaramaz (studio
    `definition.py` voice'tan `DEFAULT_VOICE` alır → döngü): `StoredOutcome` sözleşmede yalnızca veri; alan şekli
    `StoredOutcome.fields()` yöntemi yerine domain fonksiyonu `outcome_fields(stored)` (dış uç, portal detayı, CSV aynı
    fonksiyon); `outcome_schemas` dönüş tipindeki `OutcomeSchema` sözleşmede yalnızca `TYPE_CHECKING` altında (tip
    düzeyinde; çalışma anında studio → voice tek yön kalır). (2) Dışa aktarımın sırası ve "tarih" sütunu görüşme
    tarihi, `StoredOutcome` bunu taşımaz: `outcome_rows` → `list[ExportedOutcome]`, sözleşmede `ExportedOutcome(call_at:
    datetime, outcome: StoredOutcome)` (zorunlu alan; `StoredOutcome`'a isteğe bağlı alan eklenmez, geri düşüş yok).
    Konum `(call_at, outcome.call_id)` → `OutcomePosition`.
  - **"tarih" sütunu (K18):** görüşme tarihi kurumun saat diliminde, `YYYY-AA-GG SS:DD` (Excel tarih olarak tanır; gün
    süzgeciyle aynı dilim). docs/03'e bir cümle.
  - Sütun ve hücre kuralı saf domain'de: `csv_columns(schemas: list[OutcomeSchema]) -> list[str]` (en yeni sürümün alan
    sırası, eskide olup yenide olmayanlar sona; tekrar yok), `csv_row(row: ExportedOutcome, columns, tz: ZoneInfo) ->
    list[str | int | float | bool | None]` (tipli hücre; durum sütunları metin; "tarih" = `row.call_at` kurumun
    diliminde `YYYY-AA-GG SS:DD`, stdlib `zoneinfo` ile — saf, G/Ç yok; `CallOutcomeExport.lines()` kurumun dilimini
    `ZoneInfo`'ya çevirip geçirir) ve `csv_cell(value) -> str` (tek hücre kuralı; `bool` `int`'ten önce
    denetlenir). Satır üretimi ve sayfa döngüsü
    `services/call_outcomes.py` `CallOutcomeExport.lines(...)` (async iterator); router yalnızca `StreamingResponse`'a
    verir (§4, 3c dersi).
  - Biçim ürünün tek CSV biçimiyle aynı (`frontend/src/lib/csv.ts`, DZ3 B6): `;` ayraç, CRLF, UTF-8 BOM; sayı hücresi
    kaçışsız ve ondalık ayracı virgül (tam sayı değerli ondalık `100.0` → `100`, `csv.ts` `String(100)` ile aynı);
    mantıksal değer `evet` / `hayir` (portaldaki "evet / hayır" alan türünün Türkçe
    gösterimi; CSV Türkçe kullanıcı için, DZ6 değer kümesi değil hücre metni); boş değer boş hücre; formül kaçışı (`'`
    ön eki) yalnızca metin hücresinde (`= + - @ \t \r` başlayan) ve kaçışlı hücre **tırnaklı** (`csv.ts` ile aynı);
    `;`, `"` ya da satır sonu içeren metin de tırnaklı. Sütunlar: `call_id`, `tarih`, `asistan_surumu`, her alan için değer
    ve `<alan>_durum`. `domain/batches.py` `_cell` emsal alınmaz (negatif sayıyı bozar).
  - `StreamingResponse` parça parça (`limit` = adlı sabit parça boyu); denetim kaydı akıştan önce `outcome_schemas`'ta
    (sayı yok — akış bitince bilinir; istemci koparsa da dışa aktarım kayıtlı). Değer yok (§7.7).
- docs/03 portal bölümü (Analitik › Sesli görüşmeler): detayda `outcome`, CSV ucu; docs/02 voice denetim satırına
  `voice.call_outcomes_exported`. Dış sözleşme değişmez (portal iç ucu; public-api-engineer onayı gerekmez).
- Detay `outcome` sözleşmedeki `StoredOutcome` (domain'den taşındı); portal şema alanı `T | None = None` (ADR-098 ek 2).

### 5b. Portal yüzeyi
- **Düzenleyici (K13):** asistan sihirbazı › Yetenekler › ses kanalı kartının altında "Görüşme sonucu" kartı, yalnızca
  ses kanalı açıkken. Anahtar "Görüşme sonucunu kaydet" (`enabled`), şema adı (kısa ad), alan satırları (ad, tür:
  tam sayı · seçim · evet/hayır · metin · tarih · tarih-saat · tutar; açıklama; türe göre kural: en az / en çok,
  seçenekler, en çok uzunluk, gün aralığı, mesai, para birimi), en çok 20 alan; kayıt koşulu (seçim ya da evet/hayır
  alanı + değer). react-hook-form + zod; zod kuralları sunucunun `OutcomeSchema.validated()` kurallarıyla aynı
  (alan adı deseni, tekil, 1–20, türe göre kural); alan listesi react-hook-form `useFieldArray` (emsal
  `features/mcp/components/tool-rules/rule-editor.tsx`), alan satırı ayrı bileşen. Sunucu 422'si **formun altında**
  (`root`; K16 — studio `_fail` alan yolu taşımıyor, aynı kurallar tarayıcıda denetlendiği için nadir). Kurumda görüşme
  analizi kapalıysa kartta uyarı (K3): "Analiz kapalı; sonuç kaydedilmez" — `TenantLimitsOut.voice_call_analysis: int`
  adıyla (mevcut adlı alanlarla aynı zorunlu desen; platform-engineer), gen:api ve `lib/tenant-limits/defaults.ts`'e
  varsayılan 1 (yüklenirken uyarı gösterilmez) **aynı 5b commit'inde** — üretilen tipte zorunlu alan `TENANT_LIMITS_DEFAULT`
  eksikse TS2741 verir; ölçüt: 5b commit'inde `npx tsc -b --noEmit` yeşil. Ses kanalı kapatılınca kart gizlenir, tanımdaki `outcome` korunur (ses kanalı yokken bilet
  açılmadığından kayıt da olmaz).
- **Detay bölümü:** görüşme detayında "Görüşme sonucu": alan, değer, durum rozeti (`StatusTone`), geçersizde neden,
  tur bağlantısı dökümde ilgili tura kaydırır (saklama süresi dolmuş görüşmede döküm yok, bağlantı gizlenir — kontrol
  listesi deseni); `outcome` null ise bölüm yok. Dört durum: yükleniyor / yok / hata /
  dolu (portal-screen).
- **CSV düğmesi:** görüşme listesinde asistan süzgeci seçiliyken "Sonuçları indir (CSV)"; seçili değilken düğme
  pasif ve açıklamalı.
- Çeviriler (`locales/en`), docs/10; tarayıcıda doğrulama (1440 ve 390 genişlik, dört durum, klavye).

### 6a. Ölçüm seti (K7, ai-quality)
- **Set (K15):** `evals/voice_outcome/cases.json` ai-quality alt ajanı yazar (bağımsızlık: analiz kodunu ana oturum
  yazdı); beklenen değerleri TL onaylar (SME set onayı, §11) — kayıt `docs/denetim/`. Memnuniyet şablonunun şeması için 10
  döküm (Türkçe; kabul, ret, yarım cevap, göreli tarih "haftaya cuma", sözel sayı, kişisel veri içeren neden, aralık dışı
  puan) + beklenen değer ve durum.
- **Ölçülen kesit (K17):** iç kayıt ucu → voice-worker analizi → dış okuma; bilet ve voice-agent ölçülmez (şema gövdeyle
  verilir) — rapor bunu açıkça yazar.
- **Mekanizma:** `evals/voice_outcome/run_outcome.py` ana makinede `$(EVAL_PY)` ile koşar (öteki ölçümler gibi; backend
  import etmez, `test_architecture` evals tabanı boş kalır). Anahtar `EVAL_API_KEY` `run_eval.py` emsaliyle okunur
  (`infra/.env`, ekrana basılmaz). voice-service'in portu dışarı açık olmadığından istemci kodu konteynerde koşar:
  betik compose komutunu Makefile'dan alır — `make eval-voice-outcome` `$(COMPOSE)` (`--env-file .env -f compose.yml`
  ve koşullu gvisor eki dahil) değerini `EVAL_COMPOSE` ortam değişkeniyle betiğe geçirir, betik `infra/` dizininde
  `<EVAL_COMPOSE> exec -T voice-service python -c <istemci>` çağırır — `<istemci>` betikteki sabit kod (httpx +
  stdlib; imajda var), **anahtar ve set stdin'den JSON olarak** geçer (komut satırında, ortamda ya da logda sır yok,
  §7.4; konteynerde dosya yazılmaz, `read_only` + `/tmp` tmpfs sorun değil). `make eval-voice-outcome` bu betiği çağırır
  (`infra/Makefile`, devops; `TL istisnası:`).
- **Gövde:** iç uca `POST /internal/voice/calls` — `parse_summary`'nin zorunlu alanları (`assistant`, `duration_s`,
  `turns`, `end_reason`) + `transcript` + `outcome` (şema) + `assistant_version`; iç uç `api_key` ile kurum anahtarını
  kabul eder, 204 döner, kimlik dönmez. Her döküm ayrı asistan kısa adıyla (`eval-outcome-<koşu>-<n>`); sonuç
  `GET /v1/audio/calls/outcomes?assistant=<ad>&since=<koşu başı>` ile okunur (yoksa bekleyerek, üst süreyle). İç ve dış
  uç değişmez.
- **Set biçimi ve şema kaynağı:** `cases.json` (stdlib `json`; YAML değil). Şema setin içinde (`schema`), 6b şablonu aynı
  şemayı taşır — 6b'nin yükleme testi şablonun `outcome`'unun `cases.json`'daki şemayla aynı olduğunu ölçer (sıra 6a → 6b
  korunur). Göreli tarih beklenen değeri göreli yazılır (ör. `{"relative": "next_weekday", "weekday": "friday"}`); betik
  koşu gününden kurum saat diliminde (`EVAL_TIMEZONE`, varsayılan kurumun dilimi `Europe/Istanbul`) somut tarihe çevirir
  — analizde gün kayıt anıdır (`call_service.py` `pending.call_at`).
- **Ön koşullar:** ölçüm kurumunda `voice_call_analysis` açık, kurulumda `VOICE_BATCH_KEY_SECRET` (ya da kasa transit
  anahtarı) var; yoksa `CallRecorder` analizi kuyruğa koymaz. Sınama: `cases.json`'da tek bir `probe: true` döküm
  (kayıt koşulunu kesin tutan açık kabul) önce gönderilir; set doğrulaması (betik başı) tam bir `probe` olduğunu ve
  beklenen sonucunun kayıt olduğunu denetler. Sınamada sonuç gelmezse betik "analiz kapalı ya da anahtar kutusu yok"
  diye durur (sessiz "sonuç yok" yok). Beklenen sonucu "kayıt yok" olan dökümler (`expect_record: false`, ör. ret)
  üst süre boyunca sonuç görünmezse doğru sayılır; sonuç görünürse yanlış pozitif — yanlış negatif sayılmaz. README
  kurum saat diliminin `EVAL_TIMEZONE` ile aynı olmasını ister (gece yarısı çevresinde göreli tarih kaymasın). Ölçüm ayrı ölçüm kurumunda koşar (`make eval-setup`
  kurumu); kurumun webhook'u ve analitiği bu kayıtları görür — README'de.
- Alan doğruluğu (değer), durum doğruluğu, göreli tarih doğruluğu ayrı; rapor `evals/reports/<tarih>-voice-outcome.md`.
  CI'da koşmaz (`test_evals_import` yalnızca import). Eşik K7: sunucuda güçlü modelle, sonuç TL'ye; eşik gelene dek
  şablon doğrulanmış değil.

### 6b. Memnuniyet şablonu
- `catalog/satisfaction-survey.yaml`: ses kanalı (karşılama, kısa sorular), kontrol listesi, sonuç şeması (anket onayı
  seçim + kayıt koşulu, genel puan 1–10, puan nedeni metin, tekrar aranma evet/hayır, uygun gün tarih), `verified:
  false`. `Definition.from_dict` ses ve sonuç şemasını zaten okuyor (şablon kuralı `parse_template` değişmez); yükleme
  testi şablonun geçerli olduğunu, sonuç şemasının `validated()`'dan geçtiğini ve `evals/voice_outcome/cases.json`
  şemasıyla aynı olduğunu ölçer.

## Hazır çözüm notu (§6)
Postgres JSONB, DBOS outbox (`Events.publish`), mevcut webhook altyapısı (imza, yeniden deneme, askı), mevcut analiz
çağrısının katı JSON şeması, platform saf maskesi. Yeni paket ya da veritabanı yok.

### Faz 2 (sürüm 10)
- Sunucu CSV'si: stdlib `csv` + FastAPI `StreamingResponse` (yığında; yeni bağımlılık yok). Ön yüzde `lib/csv.ts`
  `toCsv` reddedildi: dışa aktarım bütün dönemi kapsar, tarayıcıya sayfa sayfa çekip birleştirmek denetim kaydını ve
  sunucu sınırlarını atlar; biçim kuralı (`;`, CRLF, OWASP kümesi, sayı kaçışsız) aynen sunucuda uygulanır — ürünün tek
  CSV biçimi korunur. `domain/batches.py` `_cell` emsal alınmaz (negatif sayıyı bozar).
- Dinamik alan satırları: react-hook-form `useFieldArray` (yığında, depoda emsal).
- Ölçüm: yeni araç yok; `eval-setup` emsali (`$(COMPOSE) exec -T`) ve httpx.

## Anayasa / ADR etkisi (adım 0)
- **ADR-100 (taslak, planner yazar):** görüşme sonucu şeması — tanım asistan yayın sürümünde, sonuç voice'ta JSONB,
  seçimli (varsayılan kapalı, kayıt koşulu), kural kodda, webhook içeriksiz + `/v1/audio` okuma, tekil teslim;
  **ADR-048 eki:** harness webhook'u ses olaylarını da taşır, teslim kaynak anahtarıyla tekil. Reddedilenler: konuşma
  sırasında MCP ile yazma, ayrı belge veritabanı, gövdede değer.
- **ANAYASA §2:** voice tablo listesine `voice_call_outcomes`; harness sorumluluğu "kurum webhook'u (çalıştırma ve ses
  olayları)". Anayasa değişikliği incelemesi teslim kapısıyla.
- `docs/mimari-harita.md` ve harita artifact'i: voice → harness olay yolu.
- §8 yeni teknoloji yok. Değişmezler: RLS (yeni tablo), içerik loglanmaz (olay ve webhook kimlikle), göçsüz şema yok.

## Adımlar ve sahipler

Faz 1 (veri yolu ve API):

| Adım | İş | Dosyalar | Sahip |
|---|---|---|---|
| 0 | ADR-100 + ADR-048 eki, ANAYASA §2 | `docs/adr/README.md`, `docs/ANAYASA.md` | planner taslak, yönetici commit (TL onaylı) |
| 1 | Şema sözleşmesi | `modules/studio/contract/outcome.py` (yeni), `definition.py` (`outcome` alanı), `template_export.py`, `apps/shared/api/templates.py` (`DefinitionIO`), `openapi.json` + `api-types.gen.ts`, studio testleri, docs/03 asistan tanımı | platform-engineer |
| 1b | koruma ayarı dar okuma sözleşmesi | `modules/platform/contract` | platform-engineer |
| 2a | Webhook paneli olay etiketi | `features/webhooks/components/webhooks-panel.tsx` (`EVENT_LABEL`), `locales/en` | frontend-engineer |
| 2b | Voice olay sınıfı | `modules/voice/contract/events.py` (`CallOutcomeRecorded`), sözleşme testi (sağlayıcı) | voice-engineer |
| 2c | Harness: göç 0113, tüketici iş akışı, tekil teslim, olay listesi, deneme teslimi (K9) | göç, `modules/harness/contract/{jobs.py,__init__.py}` (`ON_CALL_OUTCOME`, `WORKFLOW_CLASSES`), `modules/harness/services/webhooks.py` (deneme), `modules/harness/{domain/webhook.py,domain/webhook_delivery.py,services/webhook_service.py,adapters/pg_webhooks.py}`, `apps/agent_service` bağlaması (iş akışı `harness.on_call_outcome`, `@DBOS.dbos_class`), `apps/portal_api/api/harness/schemas.py` (`Literal`, `max_length=4`), testler (deneme teslimi yeni olayı da kapsar), sözleşme testi (kullanıcı), docs/03 webhook | agent-engineer |
| 2d | Voice: göç 0114, bilet (yayın sürümü), kayıt, analiz + doğrulama + maske, tek transaction, olay yayını, `JobEvents` + `Subscription` + voice-service `make_client` eşlemesi, saklama kısıtı | göç, `modules/voice/{ports.py,domain/call_analysis.py,domain/calls.py (kayıt gövdesinde şema ve sürüm),domain/call_outcome.py (yeni: doğrulanmış, maskeli belge),services/call_service.py,adapters/pg_calls.py}`, `apps/voice_service` (kayıt şeması, voice-worker bağlaması, maske bağdaştırıcısı, `config.py` `guardrail_pack_file`, `dependencies.py` `WORKFLOW_CLASSES`'a harness `ON_CALL_OUTCOME`), `infra/compose.yml` (voice-worker paket bağlaması; devops), `apps/portal_api/api/voice/agent.py`, `infra/voice-agent/agent/session.py`, `infra/limits.toml` + `hisar_core/limits/catalog.py` (iki kısıt), testler, docs/02, docs/03 iç uç, docs/11 | voice-engineer (kısıt satırı platform-engineer) |
| 2e | Kısıt etiketleri (2d'deki iki kısıt anahtarıyla aynı commit, ön yüz `tsc -b` ve `labels` testi yeşil) | `frontend/src/lib/limits/labels.ts`, `frontend/src/locales/en/ops.json` | frontend-engineer |
| 1c | `reason` reddedilen değeri taşımaz (security şart 2) | `modules/studio/contract/outcome.py` (§7'de adıyla: aralık, tarih aralığı, mesai değişir; uzunluk ve seçim kalır), studio birim testi (reddedilen sayı / tarih / saat `reason`'da geçmez) | platform-engineer |
| 3 | Dış API | `modules/voice/api/public.py` (uçlar, dış şema, `org_api_key`), `modules/voice/{ports.py (CallOutcomes),domain/call_outcome.py (StoredOutcome, OutcomeAbsence, imleç),services/call_outcomes.py (yeni),adapters/pg_call_outcomes.py (yeni)}`, `apps/voice_service/{dependencies.py,main.py}`, `call_outcome_not_found` + `analysis_pending` (docs/03 hata tablosu, `frontend/src/lib/errors-voice.ts`, `locales/en/errors.json`), sözleşme testi `tests/db/test_call_outcomes_api.py` (iç anahtar reddi dahil; `docs/denetim/2026-11-27-gs-dis-sozlesme-api-2.md` §3), docs/03 dış bölüm (K10 cümlesi ve `forbidden` satırı onay ekindeki metinle; `reason` cümlesi 1c'ye göre) | voice-engineer (onay public-api-engineer) |
| 3b | Traefik yolu | `infra/traefik/dynamic.yml` (`voice-public`: `Path` + `PathRegexp`, önek yok), `infra/traefik/check-routes.sh`; kabul: iki yol voice-service'e; `/v1/audio/calls/abc/outcome` voice-service'e gider ve uygulama 422 döner; `/v1/audio/calls/<id>`, `/v1/audio/calls/<id>/outcome/x`, `/internal/voice/calls` `deny` | devops |
| 3c | Bilet görünümü (K11; 6. tur bulgu 3, §4 "router iş kararı vermez"; sürüm 8: 7. tur şart 1–2) | **Görünüm** yeni `apps/portal_api/views/voice_ticket_service.py` `VoiceTicketService` (tablosuz; yalnızca `contract` ve `ports`, SQL yok — `tests/test_architecture.py`): bugün `apps/portal_api/api/voice/agent.py` `start`'taki kararlar — asistana erişim (`AssistantDefinitions.get`), ses kanalı ve yayın 409'ları, sesin kişiye açıklığı (`Speech.usable`), kurum durumu, taze anahtar (`CallKeys.fresh_key`), kurum kısıtlarından süre / eşzamanlılık / konuşmacı doğrulama (`TenantLimits`), yayın sürümünün sonuç şeması ve sürüm (`AssistantCatalog.get`), bekleme ifadeleri (`WaitPhraseSource`). Kurum okuma `apps.shared.views.ports.ViewScope` (`ViewUnit.tenants`: `get()`, `litellm_team()`; emsal `views/embed_service.py`). Sesin kişiye açıklığı için kimlik (`ApiKeyIdentity`, platform sözleşmesi) çağıran router'dan parametre gelir — `voice_identity` `wiring/voice.py`'de kalır (`api/voice/library.py` de kullanır). Görünüm bilet sözlüğünü ve süreyi (`max_minutes`) döner. **Router** yalnızca HTTP'ye özgü olanı yapar: oturum ve kurum belirteci yenilemesi (`OrgTokens.renewal(session_id(request), session, max_minutes*60 + RENEWAL_SLACK_S)` — platform servisi ve `SessionData` görünüme girmez), bilet belirteci ve Redis'e yazma, yanıt. **Bağlama** `apps/portal_api/wiring/voice.py`'de yeni sağlayıcı; mevcut `get_assistants_service`, `get_assistant_catalog`, `get_voice_limits`, `get_wait_phrase_source`, `get_speech`, `get_call_keys` ve kurum kapsamını `Depends` ile alır (testlerin override'ları çalışmaya devam eder). Davranış değişmez: `tests/portal_api/api/test_voice_agent_api.py` ve `test_use_access_api.py` aynen yeşil; görünüme birim testi `backend/tests/portal_api/unit/test_voice_ticket_service.py` (sahte sözleşmelerle: sonuç şeması açık / kapalı, 409'lar, kısıt tavanı, kurum hazır değil) | yol başına: `views/voice_ticket_service.py` ve birim testi → platform-engineer (danışılan voice-engineer); `api/voice/agent.py`, `wiring/voice.py` → voice-engineer. Kod ana oturumda; commit'te iki sahip için ana oturum kaydına atıf yapan `TL istisnası:` satırı |
| — | Veto turları | security (dış okuma, yeni webhook olayı, içerik taşıyan yeni tablo) — yapıldı: ŞARTLI (`docs/denetim/2026-11-27-gs-security-veto.md`; 2c ve 2d veto yok; şart 1–2 adım 3 commit'inden önce, şart 3 adım 3b kabulü); public-api-engineer onayı (adım 3 ve olay adı; K10 hata kodu — VAR, `docs/denetim/2026-11-27-gs-dis-sozlesme-api-2.md`; sürüm 7: şart 4'ün yeniden onayı, `reason` cümlesi); security: 3b desenine (`[^/]+`) onay | alt ajan, kod yazmaz |

Faz 2 (yüzey; sürüm 9 — ayrıntı "Faz 2 ayrıntısı" bölümünde):

| Adım | İş | Dosyalar | Sahip |
|---|---|---|---|
| 4 | voice port paketi (davranışsız bölünme; 400 satır sınırı, §4 M6) | `modules/voice/ports.py` → `modules/voice/ports/{__init__.py,core.py,calls.py}` (dışa açık adlar `__init__`'ten aynı; import eden dosyalar değişmez). Kural dosyası ve taban değişmez: `test_architecture`, `test_type_checking` yalnızca koşulur (hiçbir taban `modules/voice/ports.py` yoluna başvurmuyor; pyright `modules/voice` dizin girdisiyle strict) | voice-engineer |
| 5a | Detay ve CSV arka ucu | voice `contract/calls.py` (`StoredOutcome` ve `OutcomePosition` domain'den sözleşmeye taşınır — domain ve Faz 1 adaptörü oradan kullanır; `CallDetail.outcome: StoredOutcome \| None`; `ExportedOutcome` (yeni, `__all__`'da); `CallInsights.outcome_schemas` (`OutcomeSchema` yalnızca `TYPE_CHECKING`) ve `outcome_rows -> list[ExportedOutcome]`), `adapters/pg_call_insights.py` (detayda sonuç tek ifadede; CSV parçaları), `domain/call_outcome.py` (`outcome_fields`, `csv_columns`, `csv_row(row, columns, tz)` tipli hücre, `csv_cell` tek hücre kuralı), `services/call_outcomes.py` (`CallOutcomeExport.lines()` — sayfa döngüsü ve satır üretimi; router yalnızca `StreamingResponse`; `Position` → `OutcomePosition` import yolu), `ports/calls.py` ve `api/public.py` (`StoredOutcome` / `OutcomePosition` import yolu sözleşmeden; domain eski adı dışa açmaz), sözleşme testi `tests/contracts/voice/{test_call_insights.py,fakes/call_insights.py}` (sahte ve Postgres aynı test), `apps/portal_api/api/voice/calls.py` (detay şeması `outcome: ... \| None = None`, `GET /voice/calls/outcomes.csv` — `/{call_id}`'den önce tanımlı), `frontend/src/lib/{openapi.json,api-types.gen.ts}` (gen:api, Bağlı dosya), testler, docs/02 (denetim eylemi), docs/03 portal bölümü | voice-engineer; `apps/portal_api/api/platform/access_map.py` → platform-engineer |
| 5b | Portal yüzeyi | `features/assistants/components/wizard/outcome-card.tsx` (yeni: anahtar, alan listesi `useFieldArray`, kayıt koşulu, analiz kapalı uyarısı), `outcome-field-row.tsx` (yeni: türe göre kural düzenleyicisi; kart 400 satırı aşmasın), `features/assistants/{schemas.ts,wizard-values.ts}` (zod şeması, sunucu kuralıyla hizalı), `step-capabilities.tsx` (kartın yeri), `features/analytics/components/call-outcome.tsx` (yeni: detay bölümü), `call-detail.tsx` (bölümü yerleştirir), `calls-list.tsx` (CSV düğmesi), çeviriler (`locales/en`), testler, docs/10 | frontend-engineer; `backend/apps/portal_api/api/platform/schemas.py` (`TenantLimitsOut.voice_call_analysis` adıyla) ve `frontend/src/lib/tenant-limits/defaults.ts` → platform-engineer / frontend-engineer, gen:api |
| 6a | Ölçüm seti (K7) | `evals/voice_outcome/` (yeni: `cases.json` — şema + 10 döküm + beklenen değer ve durum; `run_outcome.py` — ana makinede, backend import etmez; konteyner istemcisi httpx + stdlib, anahtar ve set stdin'den; README), `infra/Makefile` `eval-voice-outcome` | set ve beklenen değerler: ai-quality (alt ajan yazar, K15); betik: ana oturum; Makefile → devops (`TL istisnası:` satırı, devops danışıldı); set onayı TL (SME, §11) |
| 6b | Memnuniyet şablonu | `catalog/satisfaction-survey.yaml` (yeni: ses kanalı + kontrol listesi + sonuç şeması + kayıt koşulu; `verified: false` — ölçüm sunucuda koşulup eşik TL'den gelene dek), şablon yükleme testi | platform-engineer; ai-quality onay / veto kaydı commit'ten önce |

Sıra 0 → 1 → 1b → 2a → 2b → 2c → 2d (+2e aynı commit) → 1c → 3 → 3b → 3c (Faz 1, main'de). Faz 2: 4 → 5a → 5b → 6a → 6b (5a → 5b zincir: 5a commit'i 5b'den önce hedefli reviewer'dan geçer; 6a ve 6b ai-quality onay / veto kaydından sonra commit'lenir). Her adım ayrı commit, hedefli test; sahipler arası zincirde (2b → 2c → 2d)
bağımlı adımdan önce hedefli reviewer; sürüm 7: 1c → 3 de zincir (1c commit'i adım 3 commit'inden önce hedefli reviewer'dan geçer). Faz sonunda reviewer, tam koşu (ön yüz + backend + voice-agent), teslim kapısı, PR.
Dağıtım notu: iki yeni kısıt anahtarı → bütün uygulama servisleri yeniden kurulur (§7.10, `make up-app`); iki göç;
webhook-worker voice-worker'la aynı anda ya da önce güncellenir (yeni iş akışını tanısın; `update.sh` hepsini birlikte
kurar).

## Testler
- **Studio:** geçerli / geçersiz şema (anahtar, yinelenen, kural tutarsızlığı, 20 alan); `outcome=None` iken `to_dict`
  ve parmak izi aynı; dışa aktarım; `validate_value` tür başına (aralık, liste, uzunluk, tarih göreli aralığı, para birimi).
- **Bilet:** yalnızca "kullanır" kademesindeki kişi görüşme açabilir ve bilette yayın sürümünün şeması var (taslaktaki
  değişiklik bilete girmez).
- **Voice:** `enabled=false` asistanda analiz istemi ve şeması bayt bayt aynı (gerileme) ve satır yok; `record_when`
  tutmazsa satır yok; invalid / unanswered / tur yok; `text` maskelenir; tek transaction (analiz güncellemesi satır
  etkilemezse olay yok); saklama: döküm silinir sonuç kalır, sonuç süresi dolunca silinir; **çapraz kiracı** (başka
  kurumun sonucu 404); DB: RLS, FORCE, politika, `hisar_ro` okuyamaz, göç upgrade → downgrade → upgrade; workflow bağlama.
- **Harness:** içeriksiz gövde (değer yok); **olay iki kez işlenirse tek teslim**; abone olmayan webhook'a teslim yok;
  `run.*` teslimi bugünkü gibi; deneme teslimi yalnızca görüşme sonucuna abone adreste görüşme sonucu gövdesi (K9);
  yeni olayla adres açma API'den (201, bilinmeyen olay 422).
- **Sözleşme:** voice → harness olayı sağlayıcı ve kullanıcı tarafı (`tests/contracts/voice`, `tests/contracts/harness`).
- **Dış API:** 200 / 404 / 409, yetkisiz (anahtarsız, geçersiz anahtar), iç anahtar reddi (geçerli kurum belirteciyle
  `portal-chat`, `embed`, `task`), geçersiz girdi (bozuk `cursor`, `since > until`), sayfalama, başka kurum 404.
- **Studio (1c):** `invalid` nedeni reddedilen sayı / tarihi içermez.
- **Portal:** düzenleyici (boş, geçersiz, geçerli; sunucu 422'si alana; analiz kapalı uyarısı), detay dört durum ve
  tur bağlantısı, CSV düğmesi (asistan seçili / değil), webhook panelinde yeni olay.
- **Faz 2 arka uç:** port bölünmesi davranışsız (mevcut testler aynen); detayda `outcome` (var / yok / başka kurum
  404). CSV dört test (§13): mutlu yol (başlıklar, sürüm birleşimi, `;` / CRLF / BOM, metin kaçışı, negatif sayı
  kaçışsız, parçalı akış birden çok parça), 403 (izin yok), geçersiz girdi (asistan yok 422, aralık aşımı 422), çapraz
  kiracı (başka kurumun asistan adıyla boş CSV, satır sızmaz); denetim kaydı değersiz, aktörlü ve akıştan önce; domain
  `csv_columns` / `csv_row` / `csv_cell` birim testi (negatif sayı ve ondalık virgül, tam sayı değerli ondalık `100.0` →
  `100`, mantıksal `evet` / `hayir`, boş hücre, metin formül kaçışı ve tırnak; "tarih" gün dönümü: UTC
  2026-11-27T22:30Z → `Europe/Istanbul` `2026-11-28 01:30`, süzgeçle aynı gün). Üstel gösterim (çok küçük / büyük
  ondalık) kapsam dışı: alan değerlerinde gerçekçi değil. Sözleşme sağlayıcı testi (`tests/contracts/voice/test_call_insights.py`, sahte
  ve Postgres aynı test): `outcome_schemas` dönemdeki anlık görüntüler sürüme göre yeniden eskiye, denetim kaydı bir kez
  ve `by: viewer`, başka kurum görünmez (öteki kurumun ayırt edici sürümü ve alan anahtarıyla, iki yönde); `outcome_rows` `(call_at, call_id)` (görüşme tarihi) sırasında anahtar kümeli, dönen her öğede `call_at` dolu, kayıt yazmaz,
  başka kurum görünmez; `get` sonuç var / yok. Kullanıcı tarafı (portal sütun kümesi ve sıra) docs/03 portal bölümünde.
- **Şablon:** yükleme testi (geçerli, sonuç şeması doğrulanır).
- **Model:** 2d adımında yerel modelle null olabilen birleşim tipleri ve Türkçe `enum` değerleriyle katı şema denemesi.

## İleride
- Yazılı sohbet ve görevler için sonuç; MCP teslim hedefi; sonuç analitiği panosu.
- Ses ayarlarının bilete yayın sürümünden gelmesi (bugün taslaktan).
- Anahtar kapsamı mekanizması (K4 a).
- Süzgeçsiz sonuç listesi için `(tenant_id, created_at, call_id)` dizini (yeni göç) — TL: "İleride, ölçümle (Önerilen)";
  sunucuda ölçüm gösterirse ayrı küçük iş.
- Kişi bazlı silme (KVKK ilgili kişi talebiyle tek görüşme / sonuç) ve `/v1/audio/calls/*` için hız sınırı kovası —
  security "doğrulanamayan risk"; TL ve ürün kararı.
- "Kod ana oturumda" istisnasının anayasada genel maddesi yok (denetmen: anayasa boşluğu) — TL'ye.

## TL kararları / soruları (öneriyle)
- **K1 Yürütme:** ana oturum — TL seçti; kayıt `docs/denetim/2026-11-27-tl-karar-gs-ana-oturum.md`.
- **K2 Kayıt seçimi:** anahtar + koşul — TL seçti.
- **K3 Analize bağlılık:** kurumda görüşme analizi açık olmalı; kapalıysa panel uyarır. *Öneri: evet.*
- **K4 Dış API yetkisi:** (b) kurumun anahtarı yeter, `/v1/audio/batches` gibi — TL seçti ("Kurumun anahtarı yeter
  (Önerilen)"). (a) İleride.
- **K5 Tarih ve tutar:** model görüşme gününe göre ISO yazar, platform denetler. *Öneri: evet.*
- **K6 Teslim:** iki faz, iki PR. *Öneri: evet.*
- **K7 Eşik (yeni):** analiz kalitesi eşiği "ölçüm sonda" — set Faz 2'de yazılır, sunucuda güçlü modelle koşulur, eşik
  sonuçtan sonra TL'ye — TL seçti ("Ölçüm sonda (Önerilen)").
- **K9 Deneme teslimi (sürüm 4):** deneme, adresin abone olduğu ilk olayın gövdesini gönderir (görüşme sonucunda
  `{"call_id": "test", "test": true}`). Alternatif: bugünkü gibi hep `run.completed` (yalnızca görüşme sonucuna abone
  müşteri abone olmadığı olayı alır) — TL seçti ("Abone olduğu olayı göndersin (Önerilen)").
- **K10 Dış uçta anahtar türü (sürüm 6):** yalnız kurum anahtarı; portalın iç anahtarları reddedilir — TL seçti ("Yalnız
  kurum anahtarı (Önerilen)"). Alternatif: izinliyse sohbet anahtarı (`voice.calls.view`).
- **K11 Bilet kurgusu router'da (sürüm 7, 6. tur bulgu 3):** GS'de görünüme taşınır (adım 3c) — TL seçti ("Borcu da
  çözerek tamamla"). Alternatif: borç olarak İleride.
- **K12 CSV kapsamı (sürüm 9):** asistan seçimi zorunlu; sütunlar dönemdeki şema sürümlerinin birleşimi (en yeninin
  sırası), her alan değer + durum — TL seçti ("Asistan seçili, alan başına sütun (Önerilen)"). Alternatif: bütün
  asistanlar tek CSV'de, değerler tek JSON sütununda.
- **K13 Düzenleyicinin yeri (sürüm 9):** sihirbaz › Yetenekler › ses kanalı kartının altında, yalnızca ses kanalı
  açıkken — TL seçti ("Ses kartının altında (Önerilen)"). Alternatif: ayrı "Sonuç" adımı.
- **K15 Set yazarı (sürüm 10):** ai-quality alt ajanı yazar, TL beklenen değerleri onaylar — TL seçti ("ai-quality
  yazsın, sen onayla (Önerilen)").
- **K16 Sunucu doğrulama hatası (sürüm 10):** formun altında — TL seçti ("Formun altında göster (Önerilen)").
- **K17 Ölçüm yolu (sürüm 10):** gerçek yol uçtan uca — TL seçti ("Gerçek yol, uçtan uca (Önerilen)").
- **K18 CSV "tarih" sütunu (sürüm 13):** kurum saat diliminde `YYYY-AA-GG SS:DD` — TL seçti ("Kurum saatiyle 2026-11-27 14:05
  (Önerilen)"). Alternatif: UTC ISO 8601.
- **K14 Port bölünmesi (sürüm 9):** Faz 2'nin ilk adımı, davranışsız — TL plan onayıyla ("Onayla (Önerilen)").
- **K8 Sonucun saklama süresi:** ayrı kısıt `voice_call_outcome_retention_days`, önerilen varsayılan 365 gün — TL seçti
  ("Ayrı kısıt, 365 gün (Önerilen)").

## Sürüm notu
- **Sürüm 2 (2026-11-27):** tasarım kapısı şartları 1–13 ve düzeltmeler 14–16: K4 seçenekleri; tekil teslim (göç 0114);
  webhook paneli adımı önce (2a); security ve ai-quality turları, set yolu, K7; ADR-100 + ADR-048 eki + ANAYASA §2;
  yol `/v1/audio/calls` (devops yok); maske voice portu; olay yeri, abonelik, tek transaction, gövde yalnızca `call_id`;
  `hisar_ro` REVOKE; şema ve sürüm yayın sürümünden; `Bağlı dosya`, hata kodu, `access_map`, `limit` tavanı; eksik
  testler; `outcome.py` ayrı dosya, değer doğrulaması tek yerde; GIN kalktı; olay adı `outcome_recorded`; sahip tablosu
  matrisle; K8 saklama kısıtı.
- **Sürüm 3 (2026-11-27):** 2. tur: şart 1 Traefik yolu (adım 3b, devops; "Bugün"deki özet düzeltildi); şart 2 sıra
  2b olay sınıfı → 2c harness iş akışı → 2d voice yayını ve abonelik; şart 3 yayın tanımı `AssistantCatalog.get(…,
  version=published_version)` ve kademe testi; düzeltme 4 maske bağdaştırıcıda, 1b zorunlu. Öneriler: dağıtım notu
  (kısıt → `make up-app`), deneme teslimi testi.
- **Sürüm 4 (2026-11-27):** uygulamada çıkanlar (TL: "Plana ekle, sürüm 4 (Önerilen)"): KVKK paketi voice-worker'a
  (compose bağlaması, `guardrail_pack_file`); göç numaraları 0113 harness, 0114 voice; 2c dosya listesine harness
  sözleşmesi ve deneme teslimi; K9 deneme teslimi; dış olay adı için public-api-engineer onayı 2c kapanışında; gövde
  kimliği formülü kodla hizalı; voice-service iş akışı eşlemesine harness; dağıtım sırası ve §8 düz adım notu.
- **Sürüm 5 (2026-11-27):** 4. tur şartları: şart 1 tüketici tek `@datasource.transaction` (§8), düz adım kalkar;
  şart 2 2d dosya listesine voice `domain/calls.py`, `domain/call_outcome.py`, kısıt etiketleri için 2e (frontend-engineer,
  aynı commit), 1b "(gerekirse)" silindi. Öneri: `guardrail_pack_file` yalnızca voice-worker'da yüklenir (testle).
- **Sürüm 6 (2026-11-27):** security veto turu ŞARTLI (`docs/denetim/2026-11-27-gs-security-veto.md`); TL: "Plan sürüm 6
  (Önerilen)", K10 "Yalnız kurum anahtarı (Önerilen)", dizin "İleride, ölçümle (Önerilen)". Şart 1 → §7 K10 ve adım 3
  (`org_api_key`, iç anahtar testi); şart 2 → yeni adım 1c (studio `reason`); şart 3 → §7 yol ve adım 3b (`Path` +
  `PathRegexp`, önek yok). Adım 3 dosya listesi uygulamadaki ayrımla (okuma bağdaştırıcısı ve servisi ayrı dosya, hata
  çevirileri `errors-voice.ts`). Adım 3 hedefli incelemesi `docs/denetim/2026-11-27-gs-inceleme-3.md` (bulgular
  düzeltildi, kod commit'siz bekliyor).
- **Sürüm 7 (2026-11-27):** 6. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-6.md`): şart 1 Traefik deseni
  `[^/]+` (bozuk `call_id` 422 sözleşmesi korunur; security onayı kayda), 3b kabulüne `abc` → 422; şart 2 1c nedenleri
  adıyla, docs/03 `reason` cümlesi adım 3'te, public-api-engineer şart 4 yeniden onayı; bulgu 4 1c → 3 zinciri; bulgu 3
  `agent.py` bilet kurgusu → adım 3c, görünüm (K11, TL: "Borcu da çözerek tamamla"). K10 hata kodu `forbidden` 403
  (onay eki VAR). TL sürüm 7: "Onayla (Önerilen)".
- **Sürüm 8 (2026-11-27):** 7. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-7.md`): şart 1 3c bağımlılıkları kesin —
  kurum okuma `ViewScope`, kurum belirteci yenilemesi router'da (görünüm süreyi döner), kimlik router'dan parametre,
  bağlama mevcut sağlayıcıları `Depends` ile alır, birim testi yolu; şart 2 3c sahipliği yol başına (görünüm
  platform-engineer) ve `TL istisnası:` satırı. Security 3b deseni ve public-api-engineer şart 4 kayıtları geldi.
- **Sürüm 9 (2026-11-27):** Faz 2 ayrıntısı (TL: "Faz 2 planına geç"): adım 4 voice port paketi, 5a detay + CSV arka
  ucu, 5b portal (düzenleyici, detay, CSV düğmesi), 6a ölçüm seti, 6b memnuniyet şablonu; sıra ve 5a → 5b zinciri; test
  planı; TL soruları K12–K14.
- **Sürüm 10 (2026-11-27):** 9. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-9.md`): bulgu 1 ölçüm yolu gerçek
  yol (K17; backend import yok, konteynerde iç uç → dış uç); bulgu 2 set yazarı ai-quality + TL set onayı (K15), 6a / 6b
  ai-quality kaydı commit'ten önce; bulgu 3 sahiplik yol başına (access_map, Makefile `TL istisnası:`), adım 4 kural
  dosyası değişmez; bulgu 4 CSV sözleşme yöntemleri, `csv_columns` domain'de, kısa transaction'lı parçalar, denetim
  kaydı akıştan önce, süzgeç görüşme tarihi; bulgu 5 422 formun altında (K16), `voice_call_analysis` sözleşmede adıyla;
  bulgu 6 Faz 2 hazır çözüm notu; bulgu 7 CSV dört test. Öneriler: route sırası, CSV biçimi `lib/csv` ile aynı,
  `CallOutcomeView`, alan satırı bileşeni, docs/02 denetim satırı, purged'da tur bağlantısı, yol adı tutarlı, ses kanalı
  kapalıyken outcome korunur.
- **Sürüm 11 (2026-11-27):** 10. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-10.md`): bulgu 1 `StoredOutcome`
  ve `OutcomePosition` sözleşmeye, `outcome_schemas -> list[OutcomeSchema]`; bulgu 2 denetim kaydı `outcome_schemas`'ta,
  `viewer` parametresi; bulgu 3 `voice_call_analysis: int` + `defaults.ts` + gen:api aynı 5b commit'inde (tsc yeşil);
  bulgu 4 ölçüm betiği ana makinede, konteyner istemcisi `python -c`, anahtar ve set stdin'den JSON, `cases.json`,
  şema setin içinde (6b testi eşitliği ölçer), göreli tarih göreli yazılır, ön koşul denetimi, ayrı ölçüm kurumu;
  bulgu 5 tipli CSV hücresi, ondalık virgül. Öneriler: ölçülen kesit raporda, sayfa döngüsü serviste, parçalar arası
  yeni satır notu.
- **Sürüm 12 (2026-11-27):** 11. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-11.md`): bulgu 1 `CallInsights`
  sözleşme testi ve sahtesi 5a'da, sağlayıcı maddeleri test planında; bulgu 2 `Position` → `OutcomePosition`
  başvuruları (`ports/calls.py`, `api/public.py`, `services/call_outcomes.py`) 5a listesinde, takma ad yok; bulgu 3
  ölçüm betiği compose komutunu `EVAL_COMPOSE` ile Makefile'dan alır; bulgu 4 `probe` dökümü ve `expect_record: false`
  puanlaması; bulgu 5 `bool` hücre `evet` / `hayir`, formül kaçışlı hücre tırnaklı. Öneriler: router `outcome_schemas`'ı
  akıştan önce çağırır; README kurum dilimi.
- **Sürüm 13 (2026-11-27):** adım 5a uygulamasında çıkan sözleşme ayrıntıları (dur ve rapor et): `outcome_fields` domain
  fonksiyonu, sözleşmede `OutcomeSchema` yalnızca `TYPE_CHECKING`; `ExportedOutcome(call_at, outcome)` (StoredOutcome'a
  isteğe bağlı alan yok); K18 "tarih" sütunu kurum diliminde; tam sayı değerli ondalık hücre; `outcome_schemas` çapraz
  kiracı testi ayırt edici şemayla. Hedefli inceleme `docs/denetim/2026-11-27-gs-inceleme-5a.md`.
- **Sürüm 14 (2026-11-27):** 13. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-gs-tasarim-13.md`): bulgu 1 eski satırlar
  sürüm 13 kararlarıyla düzeltildi (`outcome_fields`, `list[ExportedOutcome]`, 5a dosya satırı); bulgu 2
  `csv_row(row, columns, tz)` imzası ve dönüşüm domain'de; bulgu 3 test planına K18 gün dönümü ve `100.0` → `100`,
  sözleşme maddesi `(call_at, call_id)`. Öneri: üstel gösterim kapsam dışı notu.
