# SESI — Ses iyileştirme: önce ölçüm, sonra süre ve doğruluk ayarları

Sürüm 1 · 2026-12-15 · ADR-105 tek sayfa plan · **TL onayı bekliyor.** Kardeş plan: `docs/planlar/TEL.md` (telefon
denemesi). Bu plan iki fazlıdır:

- **Faz 1:** ölçüm aracı ve bugün koda gömülü olan söz sırası ayarlarının parametrik hâle gelmesi. Varsayılan
  değerlerde davranış değişmez.
- **Faz 2:** ölçüm sonucuna göre seçilecek değişiklikler. Yeni sürüm ve TL kararıyla açılır; bu sürümde kod adımı
  yoktur.

TL isteği (2026-12-15, aynen): "artık asteriks ile telefon görüşmesi deneme, ses tarafını iyileştirme ( süre ,
doğruluk ve diğer açılardan ) bu aşamaya geçmek istiyorum".

## Amaç

Sesli görüşmede üç şeyi iyileştirmek: kullanıcı sustuktan sonra ilk sese kadar geçen süre (süre), Türkçe yazıya
dökmenin doğruluğu (doğruluk), telefon kodlaması / gürültü / yankıda dayanıklılık (diğer). Önce taban ölçülür; hedef
eşik "önerilen varsayılan" olarak yazılır. Ayarlar koda gömülmez, kurum kısıtı olur (`limits.toml` + panel).

## Bugün (ölçüldü, HEAD 12f570c5)

- **Ölçü zinciri hazır:**
  - voice-agent görüşme başına STT / LLM / TTS süresini (ortalama, en uzun) kaydeder (`agent/services.py`
    `CallStats`). Bekleme p95 ve kırılım da kaydedilir: Pipecat `UserBotLatencyObserver`, 8 parça
    (`LATENCY_PARTS`).
  - Bu ölçüler `voice_calls` tablosunda (göç 0091, 0092, 0095) ve Analitik › Sesli görüşmeler'de görünür.
  - Tek örnek (GA planı): bekleme 1.883 ms; servis süreleri STT 358, LLM 483, TTS 428 ms. ADR-089 bütçesi < 1,5 sn,
    ek 5'te tipik bekleme ~2,5 sn.
- **Söz sırası koda gömülü ve bir kısmı örtük:**
  - `agent/session.py` `build_pipeline`: Silero `VADParams(stop_secs=0.3)` sabit.
  - Bitiş stratejisi verilmemiş. Pipecat 1.14.0 varsayılanı uygulanıyor: `TurnAnalyzerUserTurnStopStrategy(
    LocalSmartTurnAnalyzerV3())` (`turns/user_turn_strategies.py:45–53`). Model pakette gömülü
    `smart-turn-v3.2-cpu.onnx` (BSD-2). pipecat-ai/smart-turn README'sine göre 23 dil destekleniyor, Türkçe dahil.
    Cümle tamamlanmamış sayılırsa bekleme üst sınırı `STOP_SECS = 3` sn (`base_smart_turn.py:27`).
  - Bu seçim belgelenmemiş ve ayarlanamıyor.
  - Araya girme: VAD + yazı başlangıç stratejisi. `MinWordsUserTurnStartStrategy` pakette var, kullanılmıyor.
- **STT:**
  - `SegmentedSTTService`: VAD'ın kestiği parça voice-service'e gider; Whisper large-v3-turbo, `language=tr`.
  - Kurum ve merkezi sözlük ipucu metni olarak eklenir (`services/speech_service.py:115`, `whisper_prompt`).
  - 0. aşama WER: 48 kHz 0,141, 8 kHz benzetim 0,149. Bu ölçüm TTS çıktısıyla ve **sözlüksüz** yapıldı
    (`evals/voice/run_stt.py` doğrudan vLLM'e gidiyor). Hatalar kısaltma ve sayıda; tek uydurma ("Altyazı M.K.").
  - SES.md'de gerçek insan kaydıyla sonuç yok.
- **Diğer:**
  - DPDFNet gürültü bastırma varsayılan kapalı (`VOICE_AGENT_DENOISE=0`). S6 adım 5'teki ölçümün sonucu belgede yok.
  - Konuşmacı doğrulama (KV) kapalı.
  - Telefon kanalı yok (TEL ile gelir); 8 kHz yalnızca benzetimde ölçüldü.
  - Sunucu tarafında yankı engelleme yok (tarayıcıda açık).
  - TTS akışlı (ADR-089 ek 4).

## Faz 0 — taban ölçümü (kod yok; TL, sunucuda; plan onayıyla hemen)

1. **Gecikme:** 20 tarayıcı görüşmesi, aynı asistanla. 10 tanesi araçsız kısa soru, 10 tanesi belge aramalı soru.
   Kaydedilecekler: Analitik › Sesli görüşmeler özetinden ortalama, p50, p95 ve kırılım (8 parça), senaryo başına
   ayrı. TEL denemesinden sonra aynı 20 görüşme telefondan tekrarlanır.
2. **STT:** var olan `run_stt.py --recordings` ile gerçek kayıt. En az 3 kişi, `sentences_tr.txt`'nin 33 cümlesi,
   bilgisayar mikrofonu ve telefon (K2'ye bağlı).
3. **Gürültü:** 5 gürültülü ortam görüşmesi `VOICE_AGENT_DENOISE` 0 ve 1 ile. WER ve gecikme karşılaştırılır.

## Kabul ölçütleri (Faz 1)

1. Söz sırası üç kurum kısıtıyla yönetilir; önerilen varsayılanlar bugünkü davranışın aynısıdır:
   - `voice_vad_stop_ms` (300)
   - `voice_turn_max_wait_ms` (3000; Smart Turn'ün tamamlanmamış cümlede en uzun beklemesi)
   - `voice_interrupt_min_words` (0 = VAD ile hemen kesme; > 0 ise bu kadar kelime duyulmadan bot kesilmez)
   Smart Turn açıkça seçilir. Değerler biletle voice-agent'a gider ve operatör kanalından değiştirilir.
2. Ölçüm seti ve betikleri (`evals/voice`):
   - voice-service üzerinden, sözlük ipuçlu STT koşusu;
   - ham ve normalleştirilmiş WER (Türkçe küçük harf, noktalama, rakam ↔ yazı);
   - kısaltma alt seti skoru;
   - sessizlik / gürültü setinde uydurma sayısı;
   - görüşme dökümünden "okuma görüşmesi" WER'i. Telefon kanalı ses saklamadan ölçülür: TL cümleleri okur, betik
     Analitik'teki dökümü referansla karşılaştırır.
3. Hedef eşikler (önerilen; **ai-quality veto alanı**):
   - Bekleme: araçsız turlarda p50 ≤ 1,5 sn, p95 ≤ 2,5 sn. Telefonda tarayıcıya göre en çok +0,2 sn.
   - STT WER (gerçek kayıt, normalleştirilmiş): 16 kHz ≤ 0,10, telefon ≤ 0,15.
   - Kısaltma alt setinde doğru yazım ≥ %90.
   - Sessizlik / gürültü setinde uydurma 0.
   - Yanlış kesme (gürültü ya da yankı yüzünden kesilen bot turu) ≤ %5.
4. Kapılar: voice-agent pytest ve ruff, hedefli backend testleri, `ruff check ../evals`, ön yüz tsc ve vitest
   (etiket). Tam takım bir kez, teslimden önce.

## Etki haritası

- Yeni kısıt anahtarları:
  - `backend/hisar_core/limits/catalog.py` (`Limit`), `infra/limits.toml` (bağlı dosya), `docs/11`.
  - `backend/apps/portal_api/views/voice_ticket_service.py` (bilete eklenir) ve
    `backend/tests/portal_api/unit/test_voice_ticket_service.py`.
  - Ops kurum kısıtı uç testi `backend/tests/portal_api/api/test_ops_api.py`.
  - Panel etiketi `frontend/src/lib/limits/labels.ts` (+ test). Etiket yoksa anahtar adı görünür, derleme kırılmaz.
- voice-agent: `agent/session.py` (`Ticket`, `parse_ticket`, `build_pipeline`), `tests/test_agent.py`.
- Değer aralığının dışı biletten sınırlanır (`_speaker` emsali).
- `evals/voice/*`, `evals/voice/README.md`.
- Davranış değişikliği yok: varsayılanlar bugünkü değerlerdir. Bu yüzden yalnızca ekleme sayılır. Uygulamada
  `git grep` ile tüketici araması ayrıca yapılır.

## Riskli alanlar

- **Kalite veto alanı (ai-quality, tasarım ve teslimde):** ölçüm seti, normalleştirme, eşikler.
- **Veri:** gerçek ses kaydı kişisel veridir. Kayıtlar repoya girmez (`evals/voice/.gitignore`) ve yalnızca GPU
  sunucusunda kalır (K2). Okuma görüşmesinde ses saklanmaz, döküm bugünkü saklama süresiyle tutulur.
- **Güvenlik / yetki, kiracı, dış API:** dokunuş yok. Yeni anahtarlar kurum kısıtı; bilet alanı iç sözleşme.

## Modül ve sözleşme taslağı

- `hisar_core.limits.Limit`: 3 yeni anahtar, kapsam `tenant`, aralıklar `limits.toml` yorumunda.
  - `vad_stop_ms`: 100–1000
  - `turn_max_wait_ms`: 500–5000
  - `interrupt_min_words`: 0–5
- Bilet (portal → voice-agent, iç): `turn: {vad_stop_ms, max_wait_ms, interrupt_min_words}`. Alan yoksa bugünkü
  değerler geçerli olur; eski bilet bozulmaz.
- Tablo, göç ve dış şema değişmez.

## Adımlar (Faz 1; adım başı commit)

| # | İş | Sahip | Test (§9) |
|---|---|---|---|
| 1 | Ölçüm seti ve betikler (kabul 2), README'de eşikler (kabul 3) | ai-quality | betik birim testleri (normalleştirme, WER), `ruff` |
| 2 | `Limit` anahtarları, `limits.toml` satırları (bağlı dosya), bilete `turn` alanı, docs/11 | platform-engineer | `test_voice_ticket_service`, ops kısıt testi |
| 3 | voice-agent: bilet `turn` alanı; Smart Turn açık seçim ve bekleme üst sınırı; `MinWordsUserTurnStartStrategy` (> 0 ise) | voice-engineer | voice-agent pytest: varsayılanda bugünkü strateji ve değerler, aralık sınırlama, eski bilet |
| 4 | Panel etiketleri | frontend-engineer | `labels.test.ts`, tsc |
| 5 | Ölçüm (TL, sunucuda, güçlü modelle): Faz 0 tekrarı, iki kanal; sonuç `evals/reports/` | TL; rapor ai-quality | — |

Sıra: 1 bağımsızdır. 2, 3'ten önce gelir. 4, 2'den sonra gelir.

## Faz 2 seçenekleri (yalnızca bilgi; ölçümden sonra ayrı sürüm ve TL kararı)

| Ölçüm gösterirse | Seçenek | Hazır çözüm |
|---|---|---|
| Bekleme payında `endpointing_wait` / `turn_detection` büyük | Kısıt değerlerini düşürmek (kod yok) | Faz 1 kısıtları |
| Uydurma var | Whisper'ın `no_speech_prob` / `avg_logprob` değerleriyle boş parça süzgeci (voice-service) | Whisper'ın kendi çıktısı (`verbose_json`) |
| Kısaltma hatası | Merkezi sözlük girdileri (içerik işi) | S3 sözlüğü |
| Gürültüde WER düşüyor | DPDFNet varsayılanı; telefonda 8 kHz modeli | ADR-089 |
| Hoparlörde yankı yüzünden kesme | `voice_interrupt_min_words` > 0 | Pipecat stratejisi; sunucu tarafı yankı engelleme yığında yok (Krisp / ai-coustics ticari, ADR-089 ek 6'da reddedildi) |
| `llm_inference` büyük | Ses kanalında ön arama / model rolü (harness) | Ayrı TL kararı |
| Telefon WER > 0,15 | Whisper large-v3 ya da 8 kHz ince ayar | SES eşik planı (model değişimi ayrı plan) |

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Söz bitişi | Kendi sessizlik zamanlayıcımız; Pipecat `SpeechTimeoutUserTurnStopStrategy`; Smart Turn v3.2 (pakette, zaten çalışıyor) | Smart Turn, açıkça ve parametreli. Yeni bağımlılık yok |
| Yankıda kesme | Sunucu yankı engelleme (yığında yok); Pipecat `MinWordsUserTurnStartStrategy` | Pipecat stratejisi |
| WER | `jiwer` (yığında yok); var olan `run_stt.py` WER hesabı (stdlib) | Var olan betik genişletilir. Yeni bağımlılık yok |
| Telefon kanalında doğruluk | Ses kaydı saklamak (ADR-089 ek 3: ses saklanmaz) | Okuma görüşmesi + döküm |

Yama değildir, çünkü Pipecat'in kendi stratejileri yapılandırılıyor ve ölçüm araçları evals'te kalıyor.

## TL soruları

- **S1 — Sıra?** **Öneri:**
  1. Faz 0 (ölçüm, kod yok) hemen.
  2. TEL (telefon denemesi) kodu.
  3. SESI Faz 1.
  4. İki kanalda ölçüm.
  5. Faz 2 kararı.

  Gerekçe: hedef kanal telefon; 8 kHz ve yankı doğruluğu ve kesmeyi değiştirir. Yalnızca tarayıcıda yapılan ayar
  telefonda yeniden yapılırdı. Faz 0 kod istemediği için TEL'i bekletmez. **Alternatif:** önce SESI Faz 1 (küçük,
  ek bağımlılık yok), sonra TEL. Tarayıcıdaki kazanım daha erken gelir, ama telefon ayarı ikinci tur ister.
- **S2 — Gerçek ses kaydı seti?** **Öneri:**
  - Ekipten en az 3 gönüllü, yazılı onayla.
  - Kayıtlar yalnızca GPU sunucusunda, repoya girmez.
  - Telefon kanalı ses saklanmadan, okuma görüşmesinin dökümüyle ölçülür.

  **Alternatif:** yalnızca TTS ile üretilmiş ses ve 8 kHz benzetim (bugünkü yol). Kişisel veri yok, ama gerçek aksan,
  gürültü ve hat etkisi ölçülmez.
- **S3 — Söz sırası ayarları kurumda mı, asistanda mı?** **Öneri:** kurum kısıtı (operatör kanalı, önerilen
  varsayılan). Yanlış değer deneyimi bozar; ölçümle operatör ayarlar. **Alternatif:** asistanın Ses kanalı ayarı
  (sihirbaz). Asistana göre ince ayar yapılabilir, ama ön yüz ve studio sözleşmesi değişir, kapsam büyür.

## İzleme

| İstek | Madde |
|---|---|
| "ses tarafını iyileştirme" | Amaç, Faz 0–2 |
| "süre" | Faz 0 madde 1, kabul 1 ve 3 (bekleme), Faz 2 satır 1, 5 ve 6 |
| "doğruluk" | Faz 0 madde 2, kabul 2 ve 3 (WER, kısaltma, uydurma), Faz 2 satır 2, 3 ve 7 |
| "diğer açılardan" | Faz 0 madde 3 (gürültü), kabul 3 (yanlış kesme), telefon 8 kHz, Faz 2 satır 4 ve 5 |
| (görev özeti) ölçüm sunucuda TL, eşik önerilen varsayılan, ai-quality veto | Faz 0, adım 5, kabul 3, riskli alanlar |

## TL kararları (2026-12-15)

- Sıra: "Faz 0 ölçüm → TEL → SESI Faz 1 (Önerilen)".
- TEL K1, deneme yeri: "Sunucuda, yalnızca dahili (Önerilen)". SIP yalnızca VPN ya da ofis IP'sinden.
- TEL K2, numara eşleme: önerilen (operatör, ops-api komutu; bu dilimde ekran yok) — yönetici kararı, TL'ye raporlandı.
- TEL K3, Asterisk kaynağı: "22.12.0 LTS, kendi imajımız (Önerilen)".
- SESI S2, gerçek ses kaydı: "En az 3 gönüllü, yazılı onayla (Önerilen)". Kayıtlar yalnızca GPU sunucusunda.
- SESI S3, söz sırası ayarlarının yeri: önerilen (kurum kısıtı) — yönetici kararı, TL'ye raporlandı.
