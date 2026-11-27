# GS — Görüşme sonucu şeması: asistanın topladığı veriyi şemaya göre kaydetme ve dışarı verme

**Durum: sürüm 1 (2026-11-27). TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K2 "Anahtar + koşul (Önerilen)", K1 "Ana oturum (Önerilen)"; K3–K6 öneriyle); denetmen bekliyor.** TL isteği: "sanal asistanların kaydettiği veriyi webhook ile ayrı
bir yere store etmek lazım … Yarın başka bir senaryo geldiğinde memnuniyet gibi bunu da kaydedebilmek lazım"; tasarım
sayfası (https://claude.ai/artifact/XGEvxKNJHd2kxJfHpKpWPo) için TL: "görüşme şeması uygundur. Postgre Jsonb ile
planla yapalım. Yalnız burada bu sonucu kaydetmek istediğimizde kullanalım, her yazışmayı buraya yazmasını istemiyorum.
Bunu seçebilmemiz lazım." Tasarım sayfasındaki K1–K5 TL'nin "uygundur"u ile öneriler doğrultusunda: K1 kontrol listesi
ayrı kalır · K2 ilk sürüm sesli görüşme, şema tanımı kanaldan bağımsız · K3 sonuç kalır, döküm saklama süresinde silinir ·
K4 webhook + API + CSV · K5 memnuniyet şablonu.

## Bugün (ölçüldü)

- **Asistan tanımı:** `backend/modules/studio/contract/definition.py:139` `Definition` (sürümlü yayın); ses kanalı
  `VoiceChannel` içinde `checklist` (en çok 10 madde, `CHECKLIST_MAX`). Sonuç şeması yok.
- **Bilet ve kayıt:** kontrol listesi bilete girer (`apps/portal_api/wiring/voice.py` › sesli görüşme bileti),
  voice-agent kayıt gövdesine aynen koyar (`infra/voice-agent/agent/session.py:56, :81, :262`), voice-service
  `voice_calls.checklist` sütununa yazar (`modules/voice/adapters/pg_calls.py:25–56`).
- **Analiz:** voice-worker `CallAnalyzer.analyze` (`modules/voice/services/call_service.py:65–95`) görüşmenin mühürlü
  anahtarıyla modele katı JSON şemasıyla tek çağrı yapar (`domain/call_analysis.py:54–68`), sonucu `save_analysis` ile
  yazar. Analiz yalnızca kurumda `voice_call_analysis = 1` ve şifreleme varken kuyruğa girer.
- **Saklama:** `CallRetention` → `purge_transcripts` (`pg_calls.py:93–`) `voice_call_retention_days` sonra özet,
  neden, kontrol listesi ve turları siler.
- **Webhook:** harness modülünün (ADR-048). Olaylar `run.requires_action`, `run.completed`, `run.failed`
  (`modules/harness/domain/webhook.py:14`; göç 0041'de `CHECK (events <@ ARRAY[…])`). **Gövdede içerik yok** (§7.7,
  `domain/webhook_delivery.py:1–4`): yalnızca kimlik ve durum; müşteri ayrıntıyı API'den anahtarıyla alır. İmza
  `t=…,v1=HMAC`, yeniden deneme takvimi, askıya alma hazır.
- **Modüller arası olay:** `hisar_core/jobs.py` `Events.publish` (transactional outbox, DBOS; abonesiz olay
  yayımlanamaz) — B4.
- **Kişisel veri maskesi:** platform `GuardrailStorageMasker` (`modules/platform/adapters/guardrail_storage_masker.py`),
  sözleşmesi `StorageMasker` (conversations kullanıyor).
- **Dış API:** `/v1` sesli görüşme sonucu yok.

## Tasarım

### 1. Şema tanımı (studio, kanaldan bağımsız)
- `Definition`'a `outcome: OutcomeSchema | None` (ses kanalının içinde değil, tanımın kökünde; yazılı sohbet ve görevler
  sonra aynı tanımı kullanır). Asistan sürümüyle birlikte sürümlenir (yayın anlık görüntüsü) — ayrı şema tablosu yok.
- `OutcomeSchema`: `enabled: bool` (**varsayılan kapalı**), `name` (kısa ad, webhook ve CSV'de görünür), `fields`
  (en çok 20), isteğe bağlı `record_when` (K2).
- Alan: `key` (`^[a-z][a-z0-9_]{0,39}$`, tekil), `type`, `rule`, `description` (modele gider, en çok 200 karakter).
- Türler ve kurallar:
  - `integer` {min, max} · `choice` {values: 2–20 kısa değer} · `boolean` · `text` {max_length ≤ 500}
  - `date` {min_days, max_days — görüşme gününe göre} · `datetime` {aynı + isteğe bağlı mesai saatleri} ·
    `money` {currency (ISO 4217), min, max}
- Doğrulama studio sözleşmesinde (alan sayısı, anahtar biçimi, kural tutarlılığı); şema dışa / içe aktarımda
  (`template_export`) taşınır.

### 2. Kayıt seçimi (TL: "her yazışmayı buraya yazmasını istemiyorum")
- Sonuç yalnızca **`outcome.enabled = true` olan asistanın** görüşmelerinde çıkarılır; diğer asistanlarda hiçbir şey
  yazılmaz, model çağrısına şema eklenmez.
- İsteğe bağlı **kayıt koşulu** `record_when: {field, equals}` (K2): ör. `anket_onayi = evet` — koşul tutmazsa sonuç satırı
  hiç yazılmaz (görüşme kaydı ve analizi her zamanki gibi).
- Panelde asistanın Ses sekmesinde "Görüşme sonucunu kaydet" anahtarı; kapalıyken alan düzenleyici gizli.

### 3. Çıkarma ve doğrulama (voice)
- Bilet ve kayıt: şemanın anlık görüntüsü (yalnızca `enabled` ise) bilete, oradan kayıt gövdesine girer (kontrol
  listesinin yolu); voice-service `voice_calls.outcome_schema` (jsonb) sütununa yazar.
- Analiz aynı tek model çağrısında: `analysis_schema`'ya `outcome` nesnesi eklenir (her alan `{value, turn}`, `value`
  null olabilir; katı şema). Prompt'a görüşmenin tarihi ve kurum saat dilimi girer (`date` / `datetime` için model
  ISO tarih yazar, "haftaya cuma" gibi sözü görüşme gününe göre çevirir).
- **Kural kodda:** platform her değeri türüne ve kuralına göre denetler (aralık, liste, uzunluk, tarih aralığı, para
  birimi); uymayan → `status: invalid` + `reason`, değer null. Söylenmeyen → `unanswered`. Dayanak tur dökümde yoksa null.
- `text` alanları kaydedilmeden önce kurumun koruma kurallarıyla maskelenir (`StorageMasker`, platform sözleşmesi).
- `record_when` tutmazsa ya da şema yoksa sonuç yazılmaz.

### 4. Saklama (voice, Postgres JSONB)
- Yeni tablo `voice_call_outcomes` (voice modülü): `tenant_id`, `call_id` (PK birlikte, `voice_calls`'a FK, ON DELETE
  CASCADE), `assistant`, `schema_name`, `schema_version` (asistan sürümü), `values jsonb`, `statuses jsonb`,
  `turns jsonb`, `created_at`. RLS + FORCE + politika; dizin `(tenant_id, assistant, created_at)` ve `values` üzerinde GIN.
- Göç: `0113_gs_voice_call_outcomes` (+ `voice_calls.outcome_schema jsonb NULL`). Geri dönüş: tablo ve sütun düşer.
- **K3:** döküm saklama süresinde silinir, sonuç kalır (metin alanları maskeli). Görüşme kaydı silinirse (kurum silme)
  sonuç da gider (CASCADE).

### 5. Teslim
- **Olay:** sonuç yazıldığı transaction'da voice `voice.call_outcome_ready` olayı yayımlar (yalnızca kimlikler: kurum,
  görüşme). Abone harness (B4).
- **Webhook (harness):** yeni olay türü `voice.call.analyzed`; kurumun bu olaya abone webhook'larına teslim. **Gövde
  içeriksiz (§7.7):** `{id, type, created, data: {call_id, assistant, schema: {name, version}}}`. Değerler gövdede yok;
  müşteri API'den alır. Göç: `webhooks.events` CHECK listesine olay eklenir.
- **Dış API (public-api-engineer onayı, ADR-099 kuralı):**
  - `GET /v1/voice/calls/{call_id}/outcome` → `{call_id, assistant, schema, created_at, outcome: {alan: {value, status,
    turn, reason?}}}`; 404 görüşme / sonuç yok ya da başka kurum; 409 `analysis_pending`.
  - `GET /v1/voice/calls/outcomes?assistant&since&until&limit&cursor` (sayfalı).
  - Kurumun API anahtarıyla; yeni izin `voice.outcomes.read` (rol kataloğu) — K4.
- **Portal:** görüşme detayında "Görüşme sonucu" bölümü (alan, değer, durum, dayanak tura bağlantı); görüşme listesinde
  asistan süzgeciyle **CSV dışa aktarım** (şema sürümüne göre sütunlar).

### 6. Şablon (K5)
- `catalog/` memnuniyet anketi asistan şablonuna sonuç şeması (tasarım sayfasındaki dokuz alan) ve ses talimatı.

### Tasarım sayfasındaki düzeltme
Sayfadaki örnek webhook gövdesi değerleri içeriyordu; anayasa §7.7'ye göre gövde içeriksiz olur, değerler API'den
okunur. Sayfa plan onayıyla güncellenir.

## Hazır çözüm notu (§6)
Postgres JSONB (yığında), DBOS outbox (`Events.publish`), mevcut webhook altyapısı (imza, yeniden deneme, askı),
mevcut analiz çağrısının katı JSON şeması, platform maskesi. Yeni paket ya da veritabanı yok.

## Anayasa / ADR etkisi
- Yeni ADR-100 (taslak, adım 0): "Görüşme sonucu şeması: tanım asistan sürümünde, sonuç voice'ta JSONB, seçimli (varsayılan
  kapalı), kural kodda, webhook içeriksiz + `/v1` okuma; reddedilen: konuşma sırasında MCP ile yazma (sesli kanalda yazma
  kapalı, onaylı yazma §7), ayrı belge veritabanı (§8'de yok; kiracı yalıtımı iki yerde), webhook gövdesinde değer (§7.7)."
- §8: yeni teknoloji yok. Değişmezler: kiracı süzgeci + RLS (yeni tablo), içerik loglanmaz (olay ve webhook kimlikle),
  göçsüz şema yok (iki göç).

## Dosya listesi ve sahipler

| Adım | Dosyalar | Sahip |
|---|---|---|
| 0 | `docs/adr/README.md` (ADR-100) | yönetici (TL onaylı belge commit'i) |
| 1 | `modules/studio/contract/definition.py` (+ `OutcomeSchema`, doğrulama), `domain/template_export.py`, `apps/shared/api/templates.py`, studio testleri, docs/03 (asistan tanımı) | platform-engineer |
| 2 | göç `0113_gs_voice_call_outcomes`, `modules/voice/{contract,domain/call_analysis.py,services/call_service.py,adapters/pg_calls.py,adapters/pg_call_outcomes.py}`, `apps/portal_api/wiring/voice.py` (bilet), `apps/voice_service` kayıt şeması, `infra/voice-agent/agent/session.py` (bilet → kayıt), testler (çapraz kiracı dahil), docs/02, docs/03 iç uç | voice-engineer |
| 3 | `modules/harness` webhook olayı ve abone, göç (`webhooks.events` CHECK), `apps/portal_api/api/harness/schemas.py` (olay listesi), testler, docs/03 webhook bölümü | agent-engineer |
| 4 | `/v1` okuma uçları (dış router, şema), izin kataloğu, sözleşme testleri, docs/03 dış bölüm ve değişiklik duyurusu | public-api-engineer (+ platform-engineer izin) |
| 5 | portal: asistan Ses sekmesi sonuç düzenleyici (react-hook-form + zod), görüşme detayı sonuç bölümü, CSV dışa aktarım ucu ve düğmesi, çeviriler, docs/10 | frontend-engineer (+ voice-engineer CSV ucu) |
| 6 | `catalog/` memnuniyet şablonu | platform-engineer |

## Testler (özet; her adımın commit'inde)
- Studio: geçerli / geçersiz şema (anahtar biçimi, yinelenen anahtar, kural tutarsızlığı, 20 alan sınırı), dışa aktarım.
- Voice: tür başına doğrulama (aralık dışı → invalid, söylenmemiş → unanswered, tur dökümde yok → null), `text`
  maskeleme, `record_when` tutmazsa satır yok, `enabled=false` asistanda şema modele gitmez ve satır yok, saklama
  sonrası sonuç kalır, **çapraz kiracı** (başka kurumun görüşme sonucu 404), olay aynı transaction'da.
- Harness: `voice.call.analyzed` teslimi içeriksiz gövde (değer yok), imza, abone olmayan webhook'a teslim yok.
- Dış API: sözleşme testi (200 / 404 / 409, sayfalama, izin), başka kurum 404.
- Portal: düzenleyici formu (boş, geçersiz, geçerli), detay bölümü üç durum, CSV başlıkları.
- Analiz kalitesi (ai-quality, §11 veto alanı): memnuniyet şablonunda 10 örnek döküm üzerinde alan doğruluğu ölçümü;
  eşik TL'ye (sunucuda güçlü modelle, "ölçüm sonda" kuralı).

## Adımlar
Faz 1 (veri yolu): 0 → 1 → 2 → 3 → 4, adım başı commit, hedefli test; faz sonunda reviewer, tam koşu, teslim kapısı, PR.
Faz 2 (yüzey): 5 → 6; aynı kapılar, ayrı PR. K6.

## İleride
- Yazılı sohbet ve otonom görevler için sonuç (şema tanımı hazır; saklama ilgili modülde).
- MCP teslim hedefi (analiz bitince kurumun aracına onaylı yazma).
- Sonuç değerleri üzerinden analitik pano (alan dağılımları).

## TL kararları / soruları (öneriyle)
- **K1 Yürütme:** kod ana oturumda, auditor / reviewer alt ajan (TL istisnası, bu plana sınırlı kayıt) — TL seçti ("Ana oturum (Önerilen)"); kayıt `docs/denetim/2026-11-27-tl-karar-gs-ana-oturum.md`.
- **K2 Kayıt seçimi:** asistan başına "Görüşme sonucunu kaydet" anahtarı (varsayılan kapalı) **ve** isteğe bağlı kayıt
  koşulu (bir alan belirli değeri alırsa yaz, ör. katılım evet) — TL seçti ("Anahtar + koşul (Önerilen)").
- **K3 Analize bağlılık:** sonuç analiz çağrısıyla çıkarıldığı için kurumda görüşme analizi (`voice_call_analysis`) açık
  olmalı; kapalıysa panel uyarır, sonuç çıkmaz. *Öneri: evet (tek model çağrısı, ek maliyet yok).*
- **K4 Okuma izni:** dış API için yeni izin `voice.outcomes.read`; mevcut anahtarlarda kapalı, kurum yöneticisi açar.
  *Öneri: evet.*
- **K5 Tarih ve tutar:** model görüşme gününe göre ISO tarih ve sayı yazar, platform aralığı denetler (sayfadaki
  "platform çevirir" ifadesi böyle düzeltilir). *Öneri: evet.*
- **K6 Teslim:** iki faz, iki PR (önce veri yolu ve API, sonra panel ve CSV). *Öneri: evet.*
