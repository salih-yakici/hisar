# Plan: AM2 — Hızlı kazanımlar: görev thread'i, plan her kanalda, bağlam özeti

**Durum: tamamlandı (2026-10-29; TL onayı: "onaylıyorum başla"), ölçüm sunucuda TL ile.** Üst plan: `docs/planlar/AM.md` (onaylı, 2026-10-29). TL: "daha fazla
beklemeyelim düzeltmeye geçelim". Ölçüm sunucuda güçlü modelle, önce ve sonra (`make eval-patterns`, TL koşar).

Yeni bağımlılık yok. Kullanılan çerçeve parçaları:
- `TodoListMiddleware` (zaten kullanılıyor);
- `SummarizationMiddleware` (langchain 1.4.4, kurulu);
- `AsyncPostgresStore` (zaten kullanılıyor).

**Kapsam dışı (sonraki aşamalara):**
- Adım başına araç seçimi: AM3'te `alt_gorev` ve `scope_tools` sırayı yapısal olarak çözüyor; tek döngüde her turda
  araç seçimi ek gömme çağrısıdır ve AM3'ten sonra ölçümle yeniden değerlendirilir.
- Kullanıcı ve asistan belleği (AM5).

## Adımlar (adım başı commit)

### 1. Görev koşusu kendi thread'inde (AM.md karar 3; OT O3 K5 değişir)
**Bugün:** Görevin bütün koşuları tek thread'de (thread = görev kimliği,
[run_service.py:153](../../backend/modules/harness/services/run_service.py)). Bu yüzden:
- bozuk bir koşu sonraki koşulara bağlam olarak taşınıyor;
- geçmiş birikiyor;
- sonunda `context_too_long` hatası geliyor.

**Değişiklik:**
- **Her koşu yeni bir thread'de başlar.** `runs.thread_id` = `uuid5(görev, koşu)`.
  - Onayla duran koşu kendi thread'inden sürer; karar ve devam akışı aynı.
  - Thread saklanır, `THREAD_KEY` ile işaretlenir; böylece GK'deki koşu dökümü onu okuyabilir. Süpürme bugünkü
    thread saklama kuralıyla yapılır.
- **Sıra korunur.** DBOS bölümü artık thread değil, görev kimliği (`run_job(..., partition=görev)`). Aynı görevin iki
  koşusu bugünkü gibi aynı anda yürümez.
- **Süreklilik görev belleğiyle sağlanır.**
  - Görev belleği araçları (`hatirla`, `hatirlananlar`) kademe şartı olmadan açılır; görev kanalı ve asistanın
    "görev belleği" ayarı yeterli ([engine.py:163–165](../../backend/modules/harness/services/engine.py)).
  - Görev kanalının ortam talimatına tek satır eklenir: "Önceki koşuların bilgisi yalnızca görev belleğinde; başta
    `hatirlananlar` ile bak, sonda yeni bulgunu `hatirla` ile yaz."
- **Eski thread silinmez.** Görevin eski ortak thread'i (thread = görev) yeni koşularda kullanılmaz; saklama süresi
  dolunca bugünkü süpürücüyle gider.
- `zafiyet-etki-analizi` şablonunun "görevde önceki bültenleri tekrar etme" satırı görev belleğine göre yeniden
  yazılır.

**Testler:**
- Ardışık iki görev koşusu ayrı thread'de çalışır ve ikincisi birincinin iletilerini görmez.
- Bölüm görev kimliği.
- Onayda duran koşu kendi thread'inden sürer.
- Kademe 2'de görev belleği araçları verilir; sohbette verilmez.
- Eski ortak thread'e yazılmaz.

### 2. Plan her kanalda
**Değişiklik:**
- `plan_on = assistant.planning and depth == 0`: kanal ve kademe şartı kalkar; sohbet, önizleme, API, gömülü
  pencere ve görev dahil.
- Plan aracı (`write_todos`) koşu olayına adım olarak akar (bugünkü araç adımı).
- **Portal:** sohbette ve görev geçmişinde plan bir kontrol listesi olarak çizilir.
  - Maddeler: bekliyor / sürüyor / tamam.
  - Plan güncellendikçe aynı kart yenilenir; ham `write_todos` adımı gösterilmez.
- **Sihirbaz:** "Uzun işte plan yap" görev seçeneklerinden Davranış adımına taşınır; artık her kanalda geçerli.
  Yardım metni: "Çok adımlı işte önce yapılacaklar listesini yazar ve ilerledikçe işaretler."

**Testler:**
- Sohbet kanalında planlama açık asistana `write_todos` verilir; kapalıysa verilmez; alt asistanda verilmez.
- Vitest: plan kartının üç durumu, güncellenince tek kart.

### 3. Bağlam özeti (kısa süreli bellek)
**Bugün:**
- Uzun bir koşuda eski araç çıktıları yer tutucuya dönüyor, sığmazsa `context_too_long`.
- Portal sohbetinde 12K pencereden düşen iletiler kayboluyor.

**3a — koşu içinde ve thread koşularında** (Agent Protocol thread'i, uzun araç döngüsü):
- `SummarizationMiddleware` ara katman zincirine, bağlam bütçesi ara katmanından önce eklenir.
- Tetik: modele gidecek bağlam bütçenin `context_summary_trigger` oranını (0,7) aşınca.
- Son `context_summary_keep` ileti (8) aynen kalır.
- Özet modeli, müşterinin anahtarıyla aynı `GatewayChatModel`, rol `medium`.
- Özet içerik sayılır: checkpoint'te durur, loglanmaz.
- Bugünkü `BudgetEdit` son çare olarak kalır. Özet de sığmazsa eski davranış: yer tutucu, sonra hata.

**3b — portal sohbeti:**
- Pencereden ileti düşünce düşen kısım bir önceki özetle birleştirilip özetlenir.
- Özet, konuşma kaydında saklanır. Sahibi `conversations` modülüdür; göçle iki yeni sütun gelir: `summary` (metin,
  şifreli değil, konuşma içeriği gibi) ve `summary_upto` (özete giren son ileti).
- Sonraki turlarda özet geçmişin başına tek bir sistem iletisi olarak gider. Böylece her turda yeniden özetlenmez;
  yalnızca yeni düşen kısım eklenir.
- Harness özeti çalıştırma sonucunda döner (`metadata.context.summary`). `conversations` yazar.
- Modüller birbirinin yalnızca `contract`'ını kullanır.
- Konuşma silinince özet de gider; KVKK silme akışı aynı satırı siler.

**Kısıtlar (`limits.toml`, docs/11):**

| Kısıt | Değer |
|---|---|
| `context_summary_trigger` | 0.7 |
| `context_summary_keep` | 8 |
| `context_summary_tokens` | 1500 (özetin tavanı) |

Kısıt anahtarı değiştiği için bütün uygulama servisleri yeniden kurulur.

**Testler:**
- Tetik eşiği: altında özet yok, üstünde var; son ileti korunur.
- Özet loglanmaz.
- Portal: düşen ileti özetlenir, ikinci turda yeniden özetlenmez; konuşma silinince özet gider.
- Göç ileri ve geri.

### 4. Belge ve kanıt
**Belgeler:**
- docs/07: görev thread'i, plan, özet.
- docs/19: AM2 satırı.
- docs/02: konuşma sütunları.
- docs/11: kısıtlar.
- ADR-082: görev koşusu thread'i ve bağlam özeti; OT O3 K5 değişikliği; ADR-032 eki.
- docs/demo/sov-bt.md: gece görevi metni.

**Kanıt:**
- `make eval-patterns` sunucuda, önce ve sonra (TL). Beklenen:
  - uzun görevde jeton eğrisi düz;
  - `context_too_long` 0;
  - o günün bilgisi 10 / 10;
  - uzun sohbette hatırlama artar;
  - biçim senaryoları gerilemez.
- `make eval-harness` gerilemez.

## Doğrulama
- pytest (pipefail), ruff (backend ve evals), tsc -b, eslint, prettier, vitest, `gen:api` (sonuç metadata'sı
  değişirse).
- Tarayıcıda geçici kurumla:
  - sohbette plan kartı;
  - görev "Şimdi çalıştır" iki kez → ikinci koşu temiz;
  - uzun sohbette özet.
- E2E yalnızca TL isterse.

## TL kararı beklenen
1. Adım 1: görev koşularının ortak thread'i kalkar, süreklilik görev belleğiyle (kademe şartsız).
2. Adım 3b: özetin konuşma kaydında saklanması (göç; `conversations`).
3. Kısıtların başlangıç değerleri.

## Uygulama notları
- **Adım 1:** görev silinince eski ortak thread ve koşu thread'leri, asistan değişince eski ortak thread ve görev
  belleği silinir. Onaydan sonraki devam da görev bölümünde.
- **Adım 2:** adım katmanı, çerçevenin plan aracının `Command` yanıtını metne çeviriyordu; plan durumu kademe 3–4'te de
  kayboluyordu. Araç artık olduğu gibi geçer. Görev geçmişinde plan kartı GK'deki koşu dökümüyle gelir; bugünkü
  satırda yalnızca adım sayısı var.
- **Adım 3a:** özet iletisi eski araç turlarını tek iletiye katlayınca tur sınırı durumdan eksik sayılıyordu.
  HisarMiddleware bu koşuda gördüğü turları da sayar. Özet çağrısının metni kullanıcı akışına girmez. Eşik tamsayı
  yüzde (`context_summary_trigger_pct` 70).
- **Adım 3b, plandan sapma:** özet `conversations` satırının sütunu değil, ayrı `conversation_summaries` tablosu
  (göç 0075). `conversations` satırını `hisar_ro` okuyabiliyor; özet içerik sayılır, bu yüzden `conversation_messages`
  gibi kapalı. Konuşma silinince CASCADE ile gider.
  - Özet kipinde geçmiş pencereden düşmez; eşik `min(bütçe × %70, chat_history_tokens)`, yani KV payı eskisi gibi
    sınırlı.
  - Durumsuz kanallarda (API, gömme) ve önizleme / değerlendirmede bugünkü pencere geçerli.
  - Anayasa §2 tablo listesine `conversation_summaries` eklendi.
