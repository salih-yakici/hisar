# KV — Konuşmacı doğrulama: sesli görüşmede kullanıcının yanındaki başka insan seslerini ayıklamak

**Durum: sürüm 6 (2026-11-26). TL onaylı; denetmen tasarım kapısı bekliyor.** TL onayı (sürüm 6): 2026-11-26 —
"Sıralı karar (Önerilen)" ve "Gözlemci kapının çıkışını görsün (Önerilen)". Adım 0–5 uygulandı (3ab151cb … 99ee4c9b);
hat sonu incelemesindeki üç YÜKSEK ve altı alt bulgu için sürüm 6 adım 4b'yi ekler (Sürüm notu). Önceki sürümler:
5 c0dc4066 (UYGUN, `2026-11-26-kv-tasarim-5.md`), 4 97fe427a (UYGUN), 3 0c1034a9, 2 15463d54, 1 b65d6677.

- **Kaynak / TL isteği (yönetici aracılığıyla, aynen):** "Sesli görüşmede (`infra/voice-agent`, Pipecat 1.14)
  kullanıcının yanındaki ikinci / üçüncü insan seslerini ayıklayan **konuşmacı doğrulama** özelliğinin planı." Sorun:
  "Silero VAD her insan sesini kullanıcı konuşması sayıyor; arka plandaki başka insanlar hem yazıya dökülüyor hem de
  botu bölüyor." İstenenler: API'nin varlığı ve kullanım biçimi; model seçimi (lisans, kaynak, SHA-256, boyut, imaj,
  Türkçe riski); boru hattında yer ve **kesme**; kayıt (enrollment); eşikler `infra/limits.toml`'dan, **özellik
  varsayılan kapalı**, ölçümle açılır; CPU gecikme bütçesi (yerelde ölçüm yok); gizlilik (ses izi saklanmaz); testler;
  belgeler; sahiplere bölünmüş adımlar.
- **Kapsam dışı:** toplu transkripsiyonda konuşmacı ayrımı (SES S5 / S7, pyannote adayı) bu planın konusu değildir.
  Aynı anda konuşan iki sesi birbirinden ayırma (ses ayrıştırma) da kapsam dışıdır (Tasarım › Bilinçli sınırlar).
- **Boyut:** orta. voice-agent'ta yeni bir dosya (~200 satır) ve hattın kuruluşunda dar değişiklik, altı kısıt anahtarı,
  bilette bir alan, panel etiketleri, imaja bir model dosyası, ADR eki ve §8 satırı. Göç, tablo, dış API değişikliği yok.
- **Sıra ve çakışma:** SES S6 (ADR-089 ve ekleri), S6b (görüşme kaydı), bekleme deneyimi (ADR-089 ek 5), RM adım 2
  (kısıt anahtarı ekleme emsali, `afecb58a`). Aynı dosyalara dokunan açık plan yok (son değişiklikler SON V2 / V3,
  BK 4a / 7 kapandı). Ad notu: "KV" depoda OpenBao'nun KV motoru için de geçiyor; dosya adı çakışmıyor, commit
  başlıkları "KV (konuşmacı doğrulama) adım n" diye yazılır.

## Bugün (ölçüldü)

**Hat (`infra/voice-agent/agent/session.py::build_pipeline`, satır 112).** Sıra: `transport.input()` →
`HisarSTT` → `user_agg` → `HisarAgent` → `HisarTTS` → `transport.output()` → `assistant_agg`. VAD ayrı işlemci
değil, kullanıcı birleştiricisinin içinde: `LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer(params=
VADParams(stop_secs=0.3)), user_turn_strategies=UserTurnStrategies(start=start), user_idle_timeout=…)` (satır 116–119);
`start = [VADUserTurnStartStrategy(enable_interruptions=ticket.interruptions), TranscriptionUserTurnStartStrategy(…)]`
(114–115). Bitiş stratejisi verilmediği için Pipecat varsayılanı: `TurnAnalyzerUserTurnStopStrategy(
LocalSmartTurnAnalyzerV3)` (`pipecat/turns/user_turn_strategies.py::default_user_turn_stop_strategies`). Gürültü
süzgeci taşıyıcı girişinde: `audio_in_filter=DenoiseFilter(…) if settings.denoise else None` (satır 179).

**VAD → STT → kesme zinciri (Pipecat 1.14.0 kaynağı, `infra/voice-agent/.venv/.../pipecat`):**
- `LLMUserAggregator` VAD'ı kendi `VADController`'ıyla koşar; konuşma başlayınca `_on_vad_speech_started`
  (`processors/aggregators/llm_response_universal.py:1381`) `VADUserStartedSpeakingFrame`'i hem kendi kuyruğuna hem
  **yukarı** (STT'ye) iter (`_queued_broadcast_frame`, 1352).
- Kendi kuyruğundaki kare tur denetleyicisine gider; `VADUserTurnStartStrategy.process_frame` VAD başlangıcında hemen
  `trigger_user_turn_started()` çağırır → `_on_user_turn_started` (1396) `broadcast_interruption()` (1419). Yani
  **bot, Silero'nun `start_secs`'i (varsayılan 0,2 sn, `audio/vad/vad_analyzer.py:26`) dolar dolmaz kesilir**; sesin
  kime ait olduğuna bakılmaz.
- `HisarSTT` (`services.py:114`) Pipecat'in `SegmentedSTTService`'idir: konuşma yokken son 1 sn sesi tutar
  (`process_audio_frame`, `stt_service.py:977`), VAD başlangıcında tamponu büyütür, VAD bitişinde
  (`_handle_user_stopped_speaking`, 929) parçayı WAV yapıp kuyruğa koyar; `run_stt` (`services.py:123`) parçayı
  voice-service'e (Whisper) gönderir. **Akışlı değil, parçalı.** Arka plandaki konuşma da parça olur, yazıya dökülür,
  `TranscriptionFrame` olarak tura girer (ayrıca `TranscriptionUserTurnStartStrategy` bot konuşurken yazıyla da tur
  açar).
- Kullanıcı susturma stratejileri (`user_mute_strategies`) birleştiricide çalışır; VAD karesi yukarıya koşulsuz
  itildiği için (1352) susturma STT'nin parçayı yazıya dökmesini engellemez — bu sorun için kullanılamaz.

**Pipecat'te hazır parçalar (kaynak):**
- `pipecat/processors/audio/vad_processor.py::VADProcessor` (29): VAD'ı birleştiriciden ayrı, hattın herhangi bir
  yerinde koşturan resmi işlemci; `VADUserStartedSpeakingFrame` / `VADUserStoppedSpeakingFrame` / `UserSpeakingFrame`
  yayınlar (`broadcast_frame`). Tur başlangıç ve bitiş stratejileri yalnızca kareye bakar (ör.
  `turns/user_stop/turn_analyzer_user_turn_stop_strategy.py:176–184`: `VADUser*SpeakingFrame`, `InputAudioRawFrame`,
  `TranscriptionFrame`), VAD'ın birleştiricide koşmasına bağlı değildir.
- `turns/user_start/krisp_viva_ip_user_turn_start_strategy.py`: Pipecat'in kendi emsali — VAD'dan sonra sesi toplar,
  bir modelle puanlar, eşik aşılırsa turu başlatır. Krisp SDK'sı ticari ve yığında yok; desen emsaldir.
- `audio/filters/base_audio_filter.py::BaseAudioFilter`: `filter(audio) -> bytes`, parça başına (≈ 20 ms), VAD
  bağlamı yok; yalnızca sesi dönüştürebilir, kareyi düşüremez.
- Bot konuşma kareleri yukarı da yayılır: `transports/base_output.py:755–757, 860–862`
  (`BotStartedSpeakingFrame`, `BotStoppedSpeakingFrame` aşağı ve yukarı).
- Test yardımcısı: `pipecat/tests/utils.py::run_test` (123).

**sherpa-onnx 2.0.0 (`uv.lock`; kurulu pakette incelendi, `.venv/bin/python -I`):**
- `SpeakerEmbeddingExtractorConfig(model: str, num_threads=1, debug=False, provider='cpu')`, `validate()`.
- `SpeakerEmbeddingExtractor(config)`: `create_stream() -> OnlineStream`, `is_ready(stream) -> bool`,
  `compute(stream) -> list[float]`, `dim`. `OnlineStream.accept_waveform(sample_rate, waveform)` (float32 [-1, 1];
  model hızından farklıysa içeride yeniden örnekler), `input_finished()`.
- `SpeakerEmbeddingManager(dim)`: `add(name, v)` ve `add(name, embedding_list)`, `remove`, `score(name, v) -> float`,
  `verify(name, v, threshold) -> bool`, `search`, `num_speakers`, `all_speakers`, `dim`.
- **Kaynakta doğrulanan davranış (v2.0.0 etiketi, k2-fsa/sherpa-onnx):**
  - `python/csrc/speaker-embedding-extractor.cc:64–75`: kurucu, `create_stream`, `compute`, `is_ready`
    `py::call_guard<py::gil_scoped_release>()` ile — hesap GIL'i bırakır, `asyncio.to_thread` gerçek paralellik verir.
  - `csrc/speaker-embedding-extractor-general-impl.h:46`: `Compute(OnlineStream *s) const`; durum akışta, model
    `speaker-embedding-extractor-model.cc:54` `Compute(...) const` → `sess_->Run(...)` (ONNX Runtime `Run` aynı oturumda
    eşzamanlı çağrıya izin verir). **Tek çıkarıcı süreçte paylaşılabilir, her hesap kendi akışıyla.**
  - `csrc/speaker-embedding-manager.cc:35, 78, 124, 147, 180, 201`: eklenen iz ve sorgu normalize edilir; `score` kosinüs
    benzerliği ([-1, 1]); çok izli `add` toplamı normalize eder (ortalama yön).
  - Model türü ONNX üst verisindeki `framework`'ten (`wespeaker` / `3d-speaker` / `nemo`;
    `speaker-embedding-extractor-impl.cc:73–77`).

**Kısıtların voice-agent'a yolu (ölçüldü).** voice-agent `limits.toml` okumaz, veritabanına erişmez. Kurum kısıtı
biletle gelir: portal-api `backend/apps/portal_api/api/voice/agent.py::start` (`limits.get(…,
Limit.VOICE_CALLS_CONCURRENT_PER_TENANT)`, `VOICE_CALL_MAX_MINUTES`; satır 92–95) bileti Redis'e yazar;
`session.py::parse_ticket` (67) okur ve sınırlar (clamp). Süreç ayarları ortamdan (`agent/config.py`:
`VOICE_AGENT_MAX_SESSIONS`, `VOICE_AGENT_DENOISE`, `VOICE_AGENT_DENOISE_MODEL`); compose yalnızca bir kısmını geçirir
(`infra/compose.yml:1015–1016`). `TenantLimits` sözleşmesinde tek çağrıda hepsi var:
`modules/platform/contract/core.py:34` `effective(tenant_id)`. Operatör konsolu grubu
`modules/platform/domain/limits_admin.py:53` `"voice": (VOICE_CALL_RETENTION_DAYS, VOICE_CALL_ANALYSIS)`; etiketler
`frontend/src/lib/limits/labels.ts:84–89`; katalog = dosya testi
`backend/tests/core/test_limits_defaults.py::test_repo_defaults_cover_catalog`.

**Bellek ve CPU.** `infra/compose.yml:1007` `mem_limit: ${VOICE_AGENT_MEM_LIMIT:-1g}`, `cpus` sınırı yok; süreçte en
çok 8 görüşme (`agent/main.py` semafor). Oturum başına bugün: Silero VAD, Smart Turn v3 (varsayılan bitiş stratejisi,
oturum başına kurulur), açıksa DPDFNet (oturum başına `OnlineSpeechDenoiser`, `services.py:315`).

**Görüşme kaydı.** `CallStats.summary()` voice-service iç ucuna gider; ayrıştırıcı bilinen alanları alır
(`backend/modules/voice/domain/calls.py:117`); yeni alan kalıcı olmaz (göç ister). Süreç sonunda tek INFO satırı:
`agent/main.py` `voice.call_ended reason=… turns=…`. Loglar JSON, kütüphanelerden yalnızca WARNING
(`agent/__init__.py`).

**Model adayları (sherpa-onnx `speaker-recongition-models` sürümü — etiket adı bu yazımla; GitHub API, 2026-11-26):**

| Dosya | Bayt | SHA-256 | Yükleme | Kaynak lisansı |
|---|---|---|---|---|
| `3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx` | 29 596 979 | `98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5` | 2026-11-19 | Apache-2.0 (ModelScope `iic/speech_campplus_sv_en_voxceleb_16k` kartı; 3D-Speaker deposu Apache-2.0) |
| `3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx` | 28 281 165 | `53cab20ba8f2eb2f6e2d89ecc18e88ef3222169b61b4419cbc13666744a4574b` | 2026-11-19 | Apache-2.0 (ModelScope `iic/speech_campplus_sv_zh_en_16k-common_advanced`) |
| `3dspeaker_speech_eres2net_sv_en_voxceleb_16k.onnx` | 26 485 264 | `c4947caf150b8502fdd75bbe4089b971ab1ec42e90ee3ba547faca2cde44d9ee` | 2026-11-19 | Apache-2.0 (ModelScope `iic/speech_eres2net_sv_en_voxceleb_16k`) |
| `wespeaker_en_voxceleb_resnet34.onnx` | 26 534 365 | `5ef208a9da1453335308a6b6f4e6dfbd7e183a38b604de0a57664f45d257fe94` | 2026-11-19 | Kod Apache-2.0; ağırlık **veri kümesinin lisansı** — WeSpeaker `docs/pretrained.md` › Model License: VoxCeleb modeli CC BY 4.0 (atıf zorunlu) |

ModelScope lisansı `https://www.modelscope.cn/api/v1/models/iic/<ad>` yanıtındaki `License` alanından okundu; GitHub
depo lisansları GitHub API'sinden. VoxCeleb ile eğitilen 3D-Speaker modelleri için veri kümesi koşulu (CC BY 4.0,
atıf) ayrıca not edilir (K2).

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Konuşmacı izi çıkarma ve karşılaştırma | sherpa-onnx `SpeakerEmbeddingExtractor` + `SpeakerEmbeddingManager` (kurulu, 2.0.0); pyannote (torch, yığında yok, model erişimi kayıtlı); SpeechBrain (torch, yığında yok); Pipecat'te konuşmacı doğrulama işlemcisi (yok; incelendi) | **sherpa-onnx**, yığında ve imajda (DPDFNet'in çalışma zamanı, §8). Yeni bağımlılık yok, yalnızca model dosyası. Kosinüs puanı ve çok izli kayıt yöneticide hazır; kendi benzerlik kodumuz yok |
| Arka plan sesini VAD'dan önce bastırma | Krisp VIVA (Pipecat `krisp_viva_filter`, arka plan sesi bastırma; ticari SDK, lisans anahtarı); ai-coustics (`aic_filter`, ticari); DPDFNet (insan sesini ayırmaz) | **Hiçbiri.** Ticari SDK'lar yığında yok ve dış lisans / SDK ister (§8, §7.11); DPDFNet gürültü içindir. Gerekirse TL'ye ayrı teknoloji sorusu (K9) |
| Doğrulamanın hatta yeri | (a) `BaseAudioFilter` (VAD'dan önce); (b) birleştiricinin kullanıcı susturma stratejisi; (c) özel tur başlangıç stratejisi (Krisp IP emsali) + `HisarSTT.run_stt`'de ikinci denetim; (d) `VADProcessor` + VAD'dan sonra, STT'den önce kapı işlemcisi | **(d)**. (a) parça bağlamı yok, kareyi düşüremez, 20 ms'de iz çıkmaz. (b) STT'yi durdurmaz (yukarı yayın koşulsuz). (c) kesmeyi Pipecat'in strateji mekanizmasıyla çözer ama arka plan sesi yine STT'ye gider; iki ayrı karar (erken pencere kabul, tam parça ret) boş tur üretir ve Pipecat'in boş tur kurtarması (`empty_user_turn`) botu konuşturur. (d) tek karar noktası: ret edilen parça ne STT'ye ne tur denetleyicisine ulaşır, kesme de olmaz. `VADProcessor` Pipecat'in resmi işlemcisi; VAD'ı birleştiriciden almak desteklenen kurulum |
| Ses sayısı ve tampon | Pipecat `SegmentedSTTService` tamponu (özel alan); kendi küçük tamponumuz | Kapı kendi kararı için pencere kadar sesi tutar (numpy); STT'nin özel alanlarına dokunulmaz |
| Eşzamanlı hesap | Her oturuma ayrı çıkarıcı; süreçte tek çıkarıcı + `asyncio.to_thread` + semafor | **Tek çıkarıcı** (kaynakta `Compute const`, GIL bırakılıyor — Bugün); oturum başına model belleği ödenmez. Eşzamanlı hesap sayısı süreç ayarı (`VOICE_AGENT_SPEAKER_WORKERS`) |
| Model dosyasını imaja koyma | Çalışırken indirme; `ADD --checksum` | **`ADD --checksum=sha256:…`** (DPDFNet deseni, `infra/voice-agent/Dockerfile`); çalışırken ağ yok |

Yeni Python / npm paketi yok (§8). Yeni teknoloji: model ağırlığı (3D-Speaker CAM++) — DPDFNet'in §8'de kendi satırı
olduğu emsaliyle §8 satırı ve ADR eki (Anayasa / ADR etkisi).

## Tasarım

### Modül ve sınır (§2, ADR-089 eki)
İş voice-agent'ta (voice modülünün medya geçidi, iş kuralı yok). Ayar yolu bugünkü gibi: `limits.toml` → `Limit`
kataloğu → portal-api bileti → voice-agent. voice-agent'a yeni ağ, port, sır, Redis anahtarı gelmez. Ses izi hiçbir
servise gönderilmez.

### Hattın yeni sırası (`session.py::build_pipeline`)

```text
transport.input()           (DenoiseFilter açıksa girişte; değişmez)
VADProcessor(SileroVADAnalyzer(params=VADParams(stop_secs=0.3)))      ← VAD birleştiriciden buraya
SpeakerGate(…)              ← yeni; kapalıysa hatta hiç girmez
HisarSTT                    (değişmez)
user_agg                    (vad_analyzer=None; başlangıç ve bitiş stratejileri değişmez)
HisarAgent → HisarTTS → transport.output() → assistant_agg
```

- `VADProcessor` aynı `SileroVADAnalyzer` ve aynı `VADParams`'la kurulur; `audio_idle_timeout` bugünkü değerle
  (1,0, birleştiricinin varsayılanı). Kareleri aşağı akar; STT ve tur denetleyicisi bugün yukarıdan aldığı kareleri
  yukarıdan (akış yönünde) alır. Bu taşıma özellik kapalıyken de yapılır (tek hat biçimi); davranış eşdeğerliği testle
  korunur (Adım 4, test 1).
- Özellik bilette kapalıysa (`speaker is None`) ya da model süreçte yüklenemediyse `SpeakerGate` hatta eklenmez: hat
  bugünküyle aynı davranır.

### `SpeakerGate` (yeni, `infra/voice-agent/agent/speaker.py`, Pipecat `FrameProcessor`)

Durumlar: **kayıt** → **etkin** → (emniyet) **pasif**.

1. **Kayıt (enrollment):** kapı geçirgendir (bugünkü davranış: her ses geçer, bot kesilebilir). Bot konuşmuyorken
   başlayan (yukarı akan `BotStartedSpeakingFrame` / `BotStoppedSpeakingFrame` izlenir) ve en az `min_ms` süren her
   parçanın izi arka plan görevinde çıkarılır. İlk iz "aday"dır; sonraki parçanın izi adayla `threshold` ile
   karşılaştırılır. **Karşılaştırma da yöneticiyle yapılır, kendi ortalama / kosinüs kodumuz yok:** aday izleri
   listede tutulur; karşılaştırmada `manager.add("candidate", aday_listesi)` → `manager.score("candidate", yeni_iz)`
   → `manager.remove("candidate")` (yönetici aynı adı ikinci kez kabul etmediği için her karşılaştırma ekle / puanla
   / sil). Benziyorsa iz listeye eklenir, benzemiyorsa kayıt o parçadan baştan başlar (`enroll_restarts` sayacı).
   Toplam süre `enroll_ms`'e ulaşınca iz `SpeakerEmbeddingManager.add("user", aday_listesi)` ile yazılır, kapı
   **etkin** olur.
   - Bot konuşurken başlayan parça kayda girmez: tarayıcı yankı engellemesi kaçırırsa botun sesi kullanıcı diye
     kaydolmasın; karşılama sırasında araya giren kullanıcı da (kayıt öncesi) bugünkü gibi botu keser.
2. **Etkin:** `VADUserStartedSpeakingFrame` gelince kapı kareyi **tutar**, sesi (`InputAudioRawFrame`) ve
   `UserSpeakingFrame`'leri tamponlar (**iletim tamponu**: yalnızca `VADUserStartedSpeakingFrame`'den sonraki
   kareler).
   - **Konuşma başı yalnızca iz hesabına girer.** Kapı her durumda son `start_secs` kadar sesi ayrı bir halka tamponda
     tutar; iz hesabı bu konuşma başı + iletim tamponundaki sesle yapılır. Konuşma başı **aşağı yeniden iletilmez**:
     VAD kararından önce STT'ye zaten geçmiştir (`VADProcessor` sesi karardan önce iletir; `SegmentedSTTService`
     konuşma yokken son 1 sn'yi tutar, `stt_service.py:997–1002`). Böylece STT'nin aldığı ses özgün akışla aynı ve
     tekrarsızdır (test 5).
   - **Hesap `process_frame`'i bekletmez.** Tampon `window_ms`'e ulaşınca iz hesabı `self.create_task(...)` ile ayrı
     görevde başlar (`asyncio.to_thread`, süreç semaforu); `process_frame` beklemeden döner ve sonraki kareler
     (ses, `UserSpeakingFrame`, `VADUserStoppedSpeakingFrame`) iletim tamponuna eklenmeye devam eder. Görev sonucu
     yalnızca durum alanına yazar (aşağı kare itmez). Karar, sonuç hazır olduktan sonra gelen ilk karede
     `process_frame` içinde uygulanır: önce tampon sırasıyla boşaltılır, sonra o kare işlenir. Portal taşıyıcısı
     sessizlikte de ≈ 20 ms'de bir ses karesi verir (`frontend/public/voice-call/mic-worklet.js`; mikrofon kapalıyken
     de), bu yüzden karar en çok bir kare (≈ 20 ms) geç uygulanır. Sessizlikte ses göndermeyen bir istemcide gecikme
     `VADProcessor`'ın `audio_idle_timeout` (1 sn) karesine kadar uzar (bugün böyle bir istemci yok).
   - **Durum yalnızca giriş görevinde:** Pipecat'te `process_frame` iki görevde koşar — `SystemFrame`'ler giriş
     görevinde, öteki kareler süreç görevinde (`frame_processor.py:1338–1341, 1349–1367`). Kapının bütün durum okuma
     ve yazması (tamponlama, sonucu uygulama ve tampon boşaltma, yönetici çağrıları, sayaçlar) **yalnızca
     `SystemFrame` işlenirken**, yani giriş görevinde yapılır. Sistem dışı kareler durum okumaz, yazmaz, olduğu gibi
     geçer; sonuç hazırken gelen sistem dışı kare kararı uygulamaz, karar sonraki sistem karesinde (ses) uygulanır.
     Tek ayrık durum `EndFrame`'in ve `cleanup()`'ın beklemesiz `closed = True` atamasıdır (5. madde).
   - **Neden kilit gerekmez:** kapının tuttuğu ve işlediği bütün kareler (`InputAudioRawFrame`, `VAD*SpeakingFrame`,
     `UserSpeakingFrame`, `Bot*SpeakingFrame`, `InterruptionFrame`, `CancelFrame`, `StartFrame`) Pipecat'te
     `SystemFrame`'dir ve tek giriş görevinde sırayla işlenir (`frame_processor.py:1321–1347`). Bunun üç koşulu var,
     üçü de kuraldır (üçüncüsü yukarıdaki "durum yalnızca giriş görevinde"):
     - **Kapı başına en çok bir hesap görevi.** Görev sürerken yeni pencere dolarsa yeni görev açılmaz; o pencere
       atlanır (`windows_skipped` sayacı) ve sonuç uygulandıktan sonraki ilk dolu pencere puanlanır. Kayıtta da
       aynı: önceki parçanın izi uygulanmadan yeni parçanın hesabı başlamaz (parça atlanır, kayıt süresine sayılmaz).
     - **Görev yalnızca iz çıkarır** (`embedder.embed(samples)`, `to_thread` içinde). `SpeakerEmbeddingManager`
       çağrıları (`add` / `score` / `remove`), aday listesi ve sayaçlar yalnızca sonuç uygulanırken `process_frame`
       içinde, olay döngüsünde, eşzamanlı ve beklemesiz yapılır (yönetici çağrıları mikro saniyeler; GIL'i tutar ama
       ses hesabı değildir).
   - **Görev hatası:** Pipecat'in görev sarmalayıcısı istisnayı yutup yalnızca ERROR loglar
     (`utils/asyncio/task_manager.py:186–199`); bu yüzden görev gövdesi kendi `try/except`'iyle çevrilidir: hata
     olursa durum alanına "hata" yazar ve tek WARNING atar (`logger.opt(exception=…)`, `voice.speaker_failed`).
     Sonraki karede kapı **pasif** olur ve iletim tamponunu sırasıyla iletir (tutulan kare kaybolmaz, kullanıcı
     susturulmaz; 4. madde). İptal (`CancelledError`) hata sayılmaz, yeniden fırlatılır.
   - **Kabul** (`score ≥ threshold`): tutulan `VADUserStartedSpeakingFrame` + iletim tamponu sırasıyla iletilir,
     parçanın geri kalanı doğrudan geçer → STT parçanın tamamını alır, tur başlar, gerekiyorsa bot kesilir.
     **Ret:** kare ve ses iletilmez; parça sürdükçe sonraki her `window_ms` penceresi yeniden puanlanır (arka plandaki
     kişiden sonra kullanıcı aynı parçada konuşmaya başlarsa ilk kabul penceresinden itibaren açılır). Parça boyunca
     kabul gelmezse `VADUserStoppedSpeakingFrame` de iletilmez: STT parça görmez, tur açılmaz, bot kesilmez.
   - Parça `window_ms` dolmadan biterse: süre `≥ min_ms` ise tüm parça puanlanır (aynı kural); `< min_ms` ise K4
     kararına göre (öneri: geçer).
3. **Emniyet (pasif):** etkin durumda üst üste `reject_streak` parça reddedilirse (0 = kapalı) kapı görüşme boyunca
   geçirgen olur (`fallback` sayacı, tek WARNING `voice.speaker_fallback`). Yanlış kayıt ya da ortam değişimi kullanıcıyı
   görüşme boyunca susturmasın.
4. **Hata:** model yüklenemezse (dosya yok, `validate()` yanlış, ONNX hatası) süreç boyunca özellik pasif, tek
   WARNING `voice.speaker_unavailable` (DenoiseFilter deseni, §4.2.6: `logger.opt(exception=…)` ile loglanır, sonuç
   "pasif" olarak bildirilir). Hesap sırasında hata → o görüşmede pasif. Ses her iki durumda bugünkü gibi geçer.
5. **Sistem ve denetim kareleri.** `StartFrame`, `CancelFrame`, `InterruptionFrame` (sistem kareleri) tampona
   girmez, hemen aşağı geçer; `process_frame` hiçbir yerde hesap beklemez (2. madde). **`EndFrame` sistem karesi
   değildir** (`ControlFrame`, `frames.py:2311`): Pipecat'te ayrı süreç görevinde ve kuyrukta sistem karelerinin
   arkasında işlenir, bu sırada giriş görevinde ses kareleri gelmeyi sürdürebilir. Kapanış bu yüzden iki aşamalıdır:
   - **Beklemesiz kapanma:** `EndFrame` ve `CancelFrame` geldiğinde kapı ilk iş olarak, hiçbir `await`'ten önce,
     `closed = True` durumuna geçer. Kapalı kapıda giriş görevindeki her kare tampona girmeden doğrudan geçer;
     kapalı durumda iletim tamponu **iletilmez** (görüşme bitiyor, STT'ye yeni parça gönderilmez) ve tutulan bir
     başlangıç varken gelen `VADUserStoppedSpeakingFrame` de atılır (aşağıya eşsiz "durdu" karesi gitmez); sonuç
     uygulanmaz, yönetici çağrılmaz. Tamponun kendisi `cleanup()`'ta boşaltılır.
   - **Kaynak bırakma `cleanup()`'ta:** geçersiz kılma ilk iş olarak, hiçbir `await`'ten önce `closed = True` kurar
     (`cleanup()` öteki işlemcilerle eşzamanlı koşar ve kapıya `EndFrame` / `CancelFrame` ulaşmadan başlayabilir,
     `base_pipeline.py:98–105`); ardından hesap görevinin iptali (`cancel_task`), tamponun boşaltılması, `manager.remove("user")`, aday
     listesinin ve başvuruların `None` yapılması `FrameProcessor.cleanup()` geçersiz kılmasında yapılır (Pipecat'in
     `create_task` ile kurulan görevler için önerdiği yer, `frame_processor.py:672–684`); `super().cleanup()`
     çağrılır. `EndFrame` / `CancelFrame` işleyicisi `closed` dışında durum değiştirmez, böylece giriş görevindeki
     işleme ile bekleme noktalarında iç içe geçecek paylaşılan değişiklik kalmaz.

**Sayaçlar ve puan dağılımı (`SpeakerStats`, görüşme başına, içeriksiz):** `enrolled` (0/1), `enroll_restarts`,
`accepted`, `rejected`, `short_passed`, `fallback` (0/1), `failed` (0/1), `windows_skipped`, `compute_ms_avg`,
`compute_ms_max` ve **puan dağılımı**
`scores`: etkin durumda puanlanan her pencerenin kosinüs puanı 10 dilimden birinin sayacını artırır (dilim
`min(9, max(0, floor(score × 10)))`; negatif puan ilk dilime). Log biçimi on tamsayılık liste, ör.
`scores=[0,0,1,5,9,3,0,0,0,0]`. Parça başına puan, zaman damgası, sıra bilgisi tutulmaz; dilim sayımı izden ve
sesten geri çevrilemez.
- **Dağılım kalıcı ve içeriksiz bir tanı ölçüsüdür (K7):** ölçüm döneminden sonra kaldırılmaz; eşiği sonradan
  kurum ortamına göre ayarlamanın tek yolu budur. Geçici kod değildir, §15'e girmez; ADR eki bunu yazar.
- **Log yolu kayıt isteğine girmez:** `SpeakerStats` `CallStats`'ın parçası değildir. `run_call` kapı açıksa
  görüşme başına bir `SpeakerStats` kurar, `build_pipeline` üzerinden `SpeakerGate`'e verir ve görüşme sonunda,
  `record(client, summary)`'den **ayrı** olarak kendisi tek INFO satırı yazar: `voice.speaker enrolled=… accepted=…
  rejected=… short_passed=… fallback=… failed=… enroll_restarts=… windows_skipped=… compute_ms_avg=…
  compute_ms_max=… scores=[…]`. Satır yalnızca kapı hatta eklendiyse yazılır; bilette özellik kapalıysa ya da model
  "kullanılamaz" ise yazılmaz (model durumu süreçte bir kez `voice.speaker_unavailable` WARNING'iyle bilinir).
  `summary` sözlüğü (`session.py:224–226`) değişmez; `main.py` değişmez. Görüşme kaydına (voice-service) sayaç
  gitmez — kalıcı kayıt göç ister, ölçümden sonra ayrı karar.

### Model, süreç ve gecikme

- **Model (öneri, K2):** `3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx` (CAM++, 29,6 MB, Apache-2.0, 16 kHz —
  hattın giriş hızı zaten 16 kHz, `config.py: sample_rate_in`). İmajda `/app/models/` altında, `ADD --checksum`.
- **Yükleme:** süreçte tek `SpeakerModel` (çıkarıcı), özelliği açık ilk görüşmede yüklenir ve süreç boyunca kalır
  (özellik hiç açılmayan kurulumda bellek harcanmaz). Yer ve biçim: `run_call`, bilette `speaker` varsa
  `build_pipeline`'dan **önce** `await load_speaker_model(settings)` çağırır; bu, süreç düzeyinde bir `asyncio.Lock`
  altında, yüklenmemişse yüklemeyi `asyncio.to_thread` ile yapar (olay döngüsü ve öteki görüşmeler beklemez) ve
  sonucu (model ya da "kullanılamaz") süreç boyunca saklar. Eşzamanlı iki ilk görüşme tek yükleme yapar; ikincisi
  kilidi alınca saklanan sonucu görür. Sonuç "kullanılamaz" ise `build_pipeline` kapıyı eklemez (tek WARNING,
  4. madde). `num_threads=1`; hesap `asyncio.to_thread`'de, süreç semaforu
  `VOICE_AGENT_SPEAKER_WORKERS` (önerilen varsayılan 2) ile sınırlı — Silero ve Smart Turn olay döngüsünde koştuğu
  için CPU'yu toptan almaz.
- **Gecikme bütçesi (tahmin, ölçülmedi; TL sunucuda ölçer):** iz hesabı pencere başına ≤ 50 ms p95 hedef. Etkin
  durumda kesme ve tur başlangıcı `window_ms` (önerilen 800 ms) + hesap kadar gecikir (bugün 0,2 sn'de kesiyor);
  kullanıcı susunca ilk sese giden süre (ADR-089 bütçesi < 1,5 sn) **değişmez** — karar parçanın başında verilir,
  parça bitince STT bugünkü gibi hemen başlar. `window_ms`'den kısa parçada (ör. "evet") karar VAD bitişinde,
  yalnızca hesap süresi kadar ek bekleme.
- **Bellek:** model dosyası 29,6 MB; ONNX oturumu ile birlikte süreçte tek kopya (tahmin < 150 MB). Oturum başına iz
  (`dim` float; birkaç yüz, modelden okunur) ve en çok `window_ms` ses tamponu (16 kHz × 2 bayt × 0,8 sn ≈ 26 KB) — ihmal edilebilir.
  `mem_limit 1g` yeterliliği sunucuda 8 eşzamanlı görüşmeyle ölçülür (Doğrulama › Ölçüm).
- **Ses yankısı:** kapı etkinken tarayıcı yankı engellemesinin kaçırdığı bot sesi de (farklı konuşmacı) reddedilir;
  botun kendini kesmesi azalır (yan etki, ölçümde gözlenir).

### Ayarlar (`infra/limits.toml` `[tenant]`, panel: operatör konsolu "voice" grubu)

Kısıt değerleri tamsayıdır; kosinüs eşiği yüzde olarak tutulur. Değerler **önerilen varsayılan**dır, sunucu ölçümüyle
güncellenir.

| Anahtar | Önerilen varsayılan | Aralık (`BOUNDS`) | Anlam |
|---|---|---|---|
| `voice_speaker_check` | 0 | bayrak (`FLAGS`) | konuşmacı doğrulama açık / kapalı (kurum başına; ölçümle açılır) |
| `voice_speaker_threshold_pct` | 30 | 10–90 | kabul için en az kosinüs benzerliği × 100. Düşük başlangıç: yanlış ret kullanıcıyı susturur, yanlış kabul bugünkü davranıştır |
| `voice_speaker_enroll_ms` | 3000 | 1000–15000 | kayıt için toplanan kullanıcı konuşması (ms) |
| `voice_speaker_window_ms` | 800 | 300–2000 | karar penceresi; kesme en çok bu kadar gecikir |
| `voice_speaker_min_ms` | 400 | 200–2000 | puanlanabilir en kısa parça; daha kısası K4 kuralına göre |
| `voice_speaker_reject_streak` | 4 | 0–20 | üst üste bu kadar ret → görüşme boyunca pasif; 0 = emniyet kapalı |

Bilet alanı (portal-api, `agent.py::start`; `limits.effective(tenant_id)` tek çağrı):

```json
"speaker": {"threshold": 0.30, "enroll_ms": 3000, "window_ms": 800, "min_ms": 400, "reject_streak": 4}
```

Bayrak 0 ise alan yazılmaz. voice-agent `parse_ticket`: alan yoksa / bozuksa özellik kapalı (`speaker=None`);
değerler `BOUNDS` aralığına sınırlanır, `min_ms ≤ window_ms`. Eski portal + yeni voice-agent → kapalı; yeni portal +
eski voice-agent → bilinmeyen alan yok sayılır (`parse_ticket` yalnızca bilinen anahtarları okur). Adım sırası serbesttir.

Süreç ayarları (ortamdan, `agent/config.py`): `VOICE_AGENT_SPEAKER_MODEL` (varsayılan
`/app/models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx`), `VOICE_AGENT_SPEAKER_WORKERS` (2; compose'dan
geçirilir).

### Gizlilik (§7, §4.3.6)
- Ses izi (embedding) **biyometrik veri sayılabilir**: yalnızca oturum belleğinde tutulur; diske, Redis'e, veritabanına,
  loga, görüşme kaydına, başka servise **yazılmaz**; görüşme bitince (`EndFrame` / `CancelFrame`) başvurular bırakılır.
  Python belleği açıkça sıfırlanmaz; süreç belleğinde çöp toplayıcıya kadar kalabilir — kalıcı saklama yoktur.
- Reddedilen parçanın sesi STT'ye gitmez, yazıya dökülmez, görüşme metnine (denetim izi, ADR-089 ek 3) girmez.
- Loga yalnızca içeriksiz sayaçlar, hesap süresi ve görüşme başına 10 dilimlik puan sayımı (K7, TL onaylı; kalıcı
  tanı ölçüsü); parça başına puan, zaman damgası, kişi / kurum kimliği yok. Satır görüşme kaydına gitmez (Sayaçlar).
  **Loglama davranışı değiştiği için adım 4 `security` veto alanındadır** (onay commit'ten önce).
- KVKK: kurum adına geçici biyometrik işleme; aydınlatma / hukuki dayanak kurumun (veri sorumlusu) sorumluluğundadır.
  Özellik varsayılan kapalı ve kurum başına açılır (K8).

### Bilinçli sınırlar
- Aynı anda konuşma: kullanıcıyla arka plandaki kişi üst üste konuşursa iz karışır; karar pencerenin baskın sesine
  göre verilir. Ses ayrıştırma kapsam dışı.
- Kayıt öncesi (ilk ~3 sn kullanıcı konuşması) arka plan sesi bugünkü gibi geçer.
- VAD kararından önceki ≤ `start_secs` ses STT'nin ön tamponuna girer (konuşma başı yeniden iletilmez kuralının
  sonucu); reddedilen parçadan hemen sonra (1 sn içinde) kabul edilen parçanın başına bir hece kadar eklenebilir.
- Arka plandaki kişi görüşmeyi ilk o açarsa kayıt yanlış kişiye yapılabilir; tutarlılık denetimi ve emniyet sayacı
  hafifletir, ortadan kaldırmaz (K3).

**Yama değildir, çünkü:** Pipecat'in kendi parçaları kendi mekanizmasıyla kullanılıyor — VAD resmi `VADProcessor`'la
ayrı işlemcide, kapı Pipecat'in genişletme noktası olan `FrameProcessor`, tur ve kesme kararları değişmeyen Pipecat
stratejilerinde. Pipecat'in özel alanına (`_audio_buffer`, `_handle_user_stopped_speaking`) dokunulmuyor, sınıfı
alt sınıflanıp iç davranışı ezilmiyor; belirti (yanlış tur) sonradan silinmiyor, karar verinin oluştuğu yerde
(STT'den önce) veriliyor.

### Dosya listesi

| Dosya | Değişiklik | Adım |
|---|---|---|
| `docs/adr/README.md`, `docs/ANAYASA.md` | ADR-089 ek 6, §8 satırı | 0 |
| `backend/hisar_core/limits/catalog.py`, `backend/modules/platform/domain/limits_admin.py`, `docs/11-kisitlar.md` | altı `Limit`, `FLAGS`, `BOUNDS`, "voice" grubu, altı satır | 1 |
| `infra/limits.toml` (bağlı dosya) | altı satır, yorumlu | 1 |
| `frontend/src/lib/limits/labels.ts`, `frontend/src/lib/limits/labels.test.ts`, `frontend/src/locales/en/*.json` | altı etiket ve çevirisi | 2 |
| `backend/apps/portal_api/api/voice/agent.py`, `backend/tests/portal_api/api/test_voice_agent_api.py`, `docs/03-api-sozlesmesi.md` | bilette `speaker` | 3 |
| `infra/voice-agent/agent/speaker.py` (yeni), `agent/session.py` (hat, yükleme, `voice.speaker` satırı), `agent/config.py`, `infra/voice-agent/Dockerfile`, `infra/voice-agent/tests/test_speaker.py` (yeni), `tests/test_agent.py`, `tests/test_config.py`, `docs/08-dagitim.md`, `docs/mimari-harita.md` | kapı, hat, model | 4 |
| `infra/compose.yml` | `VOICE_AGENT_SPEAKER_WORKERS` satırı | 5 |

`services.py` bugün 358 satır: kapı oraya değil yeni dosyaya (400 satır sınırı).

## Adımlar (adım başı commit)

**Yürütme (TL istisnası, yalnızca KV: `docs/denetim/2026-11-26-tl-karar-kv-ana-oturum.md`):** kod adımlarını ana
oturum (yönetici) yazar; aşağıdaki sahip adı, o adımda okunacak rol dosyası (`.claude/agents/<sahip>.md`) ve
kayıttaki sahiptir. `reviewer` ve `auditor` alt ajan olarak çağrılır. Danışma ve veto (devops, security) değişmez.
Her kod adımı commit'i şu satırı taşır (adım 0 ADR / anayasa commit'i hariç; yönetici zaten yazar):

```text
TL istisnası: 2026-11-26 — "Kapılar alt ajanla, kod ana oturumda (Önerilen)" — <adımın yolları> (sahip: <rol>, yönetici yazdı; kayıt docs/denetim/2026-11-26-tl-karar-kv-ana-oturum.md)
```

Sıra: 0 → 1 → 1b → (2 ∥ 3) → 4 → 5 → 4b. Adım 1 başka sahiplerin (2, 3) girdisidir: `reviewer` adım 1'i 2 ve 3 başlamadan
inceler (ADR-098 ek 5 madde 2); geri kalanı hat sonunda toplu.

0. **ADR-089 ek 6 ve §8 satırı — yönetici** (TL onaylı metin, anayasa değişikliği incelemesi; §10). Taslak metin
   aşağıda (Anayasa / ADR etkisi). Commit yalnızca ADR / anayasa: `Denetim:` istemez, `TL onayı:` ister.
1. **Kısıt anahtarları — `platform-engineer`** (`Limit`, `FLAGS`, `BOUNDS`, `GROUPS["voice"]`, docs/11) +
   `infra/limits.toml` altı satırı (`Bağlı dosya: infra/limits.toml (sahip: devops, danışıldı)`); RM adım 2 emsali.
   - Test: `tests/core/test_limits_defaults.py` (katalog = dosya, aralık içi varsayılan); `tests/portal_api/api/
     test_ops_api.py` altı anahtar "voice" grubunda, bayrak 0 / 1 dışı reddedilir.
   - Belge: docs/11 altı satır (kapsam `tenant`, önerilen varsayılan, anlam, uygulama noktası
     `infra/voice-agent/agent/speaker.py`, "KV — uygulanıyor"); eşik satırında `max_allowed` iki kat kuralı
     (`limits_admin.py:84–88`: panelden tek seferde en çok varsayılanın iki katı, 30 → 60).
   - İşletim: yeni kısıt anahtarı → `make up-app` (bütün uygulama servisleri yeniden kurulur, §7.10).
1b. **Bayrağın konsol tavanı — `platform-engineer`** (adım 1 incelemesi, reviewer YÜKSEK; adım 2 ve 3'ten önce).
   Sorun: `limits_admin.max_allowed` tavanı `etkin × 2` (etkin 0 ise 0) hesaplıyor ve bayrakları ayırmıyor;
   varsayılanı 0 olan `voice_speaker_check` için tavan 0 dönüyor. Konsol diyaloğu değeri `0..max_allowed`
   aralığında doğruladığı için (`frontend/src/features/ops/schemas.ts:151`, `limit-dialog.tsx:41`) operatör bayrağı
   panelden 1 yapamıyor (sunucu kabul ederdi: `hisar_core/limits/service.py:56` bayrakları iki kat kuralından muaf
   tutuyor). K6 kararı (panelden kurum başına) ve ölçüm akışı bu yüzden yürümez. Ops gruplarında varsayılanı 0 olan
   ilk bayrak bu.
   - Düzeltme: `max_allowed` başında `if limit in FLAGS: return 1` (`FLAGS` `hisar_core.limits.catalog`'dan; bayrağın
     anlamlı tek üst değeri 1, sunucu kuralıyla aynı). Öteki bayrakların (`voice_call_analysis`, varsayılan 1) tavanı
     2'den 1'e iner: davranış daha doğru, sunucu zaten 0/1 dışını reddediyor.
   - Test: `test_ops_api.py` konsol testinde `rows["voice_speaker_check"]["max_allowed"] == 1` ve
     `rows["voice_call_analysis"]["max_allowed"] == 1`.
   - Belge: docs/11 `voice_speaker_reject_streak` satırına "0'a indirilirse panelden yükseltilemez (iki kat kuralı);
     geri dönüş önerilene dönüşle".
   - İleti: `TL istisnası:` satırında yalnızca bu adımın sahibine ait yollar; `infra/limits.toml` yalnızca
     `Bağlı dosya:` satırında (adım 1 incelemesi DÜŞÜK; sonraki bütün adımlar için geçerli).

2. **Panel etiketleri — `frontend-engineer`.** `labels.ts`'e altı satır (`unit: "count"`; müşteri ayarlarında yok,
   `CUSTOMER_LIMITS`'e girmez), `locales/en` karşılıkları.
   - Test: `labels.test.ts` "konuşmacı doğrulama kısıtlarının panel adı var" (RM testi deseni);
     `npx vitest run src/lib/limits src/i18n-keys.test.ts`, `npx tsc -b --noEmit`.
3. **Bilette `speaker` — `voice-engineer`** (`backend/apps/portal_api/api/voice/agent.py`). Kısıtlar
   `limits.effective(tenant_id)` tek çağrıyla okunur (mevcut iki `get` de oradan); bayrak 1 ise alan yazılır.
   Yanıt şeması (`SessionOut`) değişmez → `gen:api` ve dış yüz etkisi yok.
   - Test (API): `test_voice_agent_api.py` — bayrak 0 → bilette `speaker` yok; bayrak 1 → değerler ve eşik
     (`threshold_pct / 100`); sahte `TenantLimits` `effective`'i de uygular.
   - Belge: docs/03 › Portal: sesli dene'ye bir cümle ("kurumda konuşmacı doğrulama açıksa (`voice_speaker_check`)
     kullanıcıdan başka sesin parçası yazıya dökülmez ve botu kesmez; ADR-089 ek 6").
4. **Kapı ve hat — `voice-engineer`** (danışılan `devops`: Dockerfile; **veto `security`**: loglama davranışı —
   onay commit'ten önce, ileti satırı `Güvenlik onayı:`).
   - `agent/speaker.py`: `SpeakerModel` (süreçte tek, tembel yükleme, `Embedder` protokolü: `embed(samples) ->
     list[float]`; testte sahtesi), `SpeakerGate(FrameProcessor)`, `SpeakerStats`.
   - `session.py`: `Ticket.speaker: SpeakerParams | None = None`, `parse_ticket` (yok / bozuk → `None`, sınırlama),
     `build_pipeline`'da `VADProcessor` + (açıksa) `SpeakerGate`; `user_agg` `vad_analyzer`'sız.
   - `session.py::run_call`: bilette `speaker` varsa `build_pipeline`'dan önce `await load_speaker_model(settings)`
     (Tasarım › Yükleme); `SpeakerStats` kurulur ve kapıya verilir; görüşme sonunda `record`'dan ayrı
     `voice.speaker …` INFO satırı (Tasarım › Sayaçlar). `summary` ve `main.py` değişmez; `CallStats` değişmez.
   - `config.py`: `speaker_model`, `speaker_workers`.
   - `Dockerfile`: `ADD --checksum=sha256:98daf9bc…a88bb5 https://github.com/k2-fsa/sherpa-onnx/releases/download/
     speaker-recongition-models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx /app/models/…` (kaynak ve lisans
     yorumu DPDFNet satırı gibi; yoruma VoxCeleb atfı: "eğitim verisi VoxCeleb1/2, CC BY 4.0 — Nagrani ve ark.,
     Chung ve ark."); üst yorum "Silero VAD + DPDFNet + CAM++ konuşmacı doğrulama".
   - Test (birim, `infra/voice-agent/tests/test_speaker.py`, sahte `Embedder` — ses örneğine gömülü "konuşmacı"
     kimliğinden belirli iz; Pipecat `run_test`):
     1. Özellik kapalıyken hat `VADProcessor` + `HisarSTT` + `user_agg` sırasında, kapı yok; VAD karesi STT ve
        `user_agg`'a ulaşır, tur başlar ve kesme yayınlanır (bugünkü davranışın eşdeğeri).
     2. Kayıt dolana kadar her parça geçer; `enroll_ms` dolunca kapı etkin.
     3. Bot konuşurken başlayan parça kayda girmez.
     4. Kayıtta benzemeyen parça kaydı baştan başlatır (`enroll_restarts`).
     5. Eşik üstü: `VADUserStartedSpeakingFrame` + iletim tamponu sırayla ve eksiksiz iletilir; sahte istemcide
        `transcribe` bir kez çağrılır. STT'ye ulaşan `InputAudioRawFrame` baytlarının birleşimi, girişe verilen ses
        akışıyla **bayt bayt aynıdır ve tekrarsızdır** (konuşma başı yeniden iletilmez). Hesap sürerken gelen
        `CancelFrame` / `InterruptionFrame` beklemeden aşağı geçer (sahte `Embedder` bir olayı bekleyerek yavaşlatılır).
     6. Eşik altı: VAD kareleri ve ses aşağı geçmez, `transcribe` çağrılmaz, `InterruptionFrame` yok, tur olayı yok.
     7. Ret sonrası aynı parçada kabul penceresi → o pencereden itibaren iletilir.
     8. `window_ms`'den kısa parça: `≥ min_ms` puanlanır; `< min_ms` K4 kuralı.
     9. Üst üste `reject_streak` ret → pasif; 0 iken pasife düşmez.
     10. Model dosyası yok / yükleme hatası → kapı hatta yok, ses geçer, tek uyarı; **ilk görüşmede başarısız
         yükleme** de (sonuç saklanır, ikinci görüşme yeniden yüklemez, uyarı bir kez); eşzamanlı iki ilk görüşme tek
         yükleme yapar (sahte yükleyici çağrı sayısı 1). **Hesap hatası:** sahte `Embedder` görevde istisna fırlatır
         → kapı sonraki karede pasif, tutulan `VADUserStartedSpeakingFrame` ve ses sırasıyla iletilir, `transcribe`
         çağrılır, `failed=1`, tek `voice.speaker_failed` WARNING.
     11. `EndFrame` / `CancelFrame` sonrası (`cleanup()` dahil) yöneticide konuşmacı yok, tampon boş, görev iptal.
         **Hesap sürerken `EndFrame`** gelir, ardından ses kareleri gelmeyi sürdürür (yavaş sahte `Embedder`): hata
         yok, kareler tampona girmeden geçer, geciken sonuç uygulanmaz. **`EndFrame` / `CancelFrame` gelmeden
         çağrılan `cleanup()`** hata vermez; ardından gelen ses karesi tampona girmeden geçer.
     12. Log ve kayıt: `voice.speaker` satırında yalnızca sayaçlar ve 10 elemanlı `scores` dağılımı (toplamı
         puanlanan pencere sayısı); parça başına puan, zaman, ses, metin yok (mevcut
         `test_log_lines_are_json_without_local_values` deseni). Sahte istemcinin `record_call` gövdesinde `speaker`
         ya da `speaker_` önekli anahtar ve `scores` **yoktur**; `voice.call_ended` satırı değişmez.
     13. `parse_ticket`: alan yok / bozuk → kapalı; aralık dışı değer sınırlanır; `min_ms > window_ms` düzeltilir.
     14. Tek hesap görevi: yavaş sahte `Embedder` ile hesap sürerken ikinci pencere dolar → yeni görev açılmaz
         (`embed` çağrı sayısı 1 kalır, `windows_skipped=1`); kayıtta ardışık iki kısa parçada da tek görev.
         **Sonuç hazırken sistem dışı kare** (ör. bir `DataFrame` / `ControlFrame`) gelir → karar uygulanmaz, kare
         olduğu gibi geçer; karar sonraki ses karesinde uygulanır.
     `test_config.py`: iki yeni ortam ayarının varsayılanı. `test_agent.py::test_pipeline_is_built_from_pipecat_parts`
     yeni sırayla.
   - Kapılar: `cd infra/voice-agent && uv sync --frozen && uv run --frozen ruff check . && uv run --frozen pytest -q`;
     `cd backend && uv run --frozen ruff check --config pyproject.toml ../evals ../infra`.
   - Belge: docs/08 voice-agent satırı (CAM++ modeli SHA-256 ile imajda, iki ortam ayarı, kısıtlar biletle) ve model
     satırında kaynak + **VoxCeleb atfı** (K2: "eğitim verisi VoxCeleb1/2, CC BY 4.0"; Nagrani ve ark. 2017,
     Chung ve ark. 2018);
     `docs/mimari-harita.md` voice-agent satırı ve değişiklik tablosu (+ etkileşimli harita artifact'i, yönetici).
4b. **Kapı düzeltmeleri — `voice-engineer`** (hat sonu incelemesi, b56c4f96; adım 5'ten sonra, teslim kapısından
   önce; veto `security`: loglama ve gözlemci davranışı değişir, onay commit'ten önce).
   - **Sıralı karar (YÜKSEK 1; TL: "Sıralı karar").** İletim tamponu tek sıralı kare listesidir; parçanın kareleri
     parça numarasıyla işaretlenir, iki parça arasındaki kareler (VAD bitişinden sonraki sessizlik) numarasızdır.
     Bir karar yalnızca kendi parçasına uygulanır: **kabul** → listenin başından o parçanın "durdu" karesine kadar
     (aradaki numarasız kareler dahil) sırasıyla iletilir; **ret** → o parçanın kareleri düşer, aradaki numarasız
     kareler sırasıyla iletilir. Karar beklenirken başlayan sonraki parça (B) silinmez: kareleri listede arkada
     kalır, kendi sesi ayrı birikir; önceki karar uygulanınca B güncel parça olur ve kendi penceresi dolunca (ya da
     bitişinde) puanlanır. Tek görev kuralı korunur. Böylece "durdu"dan sonra gelen kareler de "durdu"nun ardından
     iletilir (ORTA 1: kare sırası).
   - **Aynı parçada ret → kabul (DÜŞÜK, atlanan pencere).** Pencere reddedilince parçanın o ana kadar tutulan bütün
     kareleri (atlanan pencereler dahil) düşer, başlangıç karesi tutulur; sonraki pencere ret anından sonraki sesten
     dolar. Kabulde iletim "kabul edilen pencereden itibaren".
   - **İz sesi sınırlı (ORTA 2).** Ses yalnızca iz hesabı gerektiğinde biriktirilir: kayda uygun parçada en çok
     `enroll_ms` kadar, etkin ve karar bekleyen parçada en çok bir pencere; pasif durumda, kabul edilmiş parçanın
     geri kalanında ve kayda girmeyen parçada biriktirilmez. Konuşma başı halkası `PRE_ROLL_MAX_S` (1 sn) ile sınırlı.
   - **Gözlemciler kapının çıkışını görür (YÜKSEK 2; TL: "Gözlemci kapının çıkışını görsün").** Pipecat
     gözlemcileri (`UserBotLatencyObserver`, `SpeakingObserver`, `observe_every_push=False`) kareyi ilk itişinde
     görür; ilk itiş `VADProcessor`'ın olduğu için kapının düşürdüğü arka plan konuşması gecikme, kırılım ve konuşma
     süresine girer. Kapı hattaysa `run_call` bu iki gözlemciyi **`GateObserver`** ile sarar (Pipecat'in gözlemci
     uzantı noktası `BaseObserver`; `observe_every_push=True`): `VADUserStartedSpeakingFrame`,
     `VADUserStoppedSpeakingFrame` ve `UserSpeakingFrame` için iç gözlemciye yalnızca **kapının ittiği** itiş, öteki
     karelerin yalnızca ilk itişi (`data.first_push`) iletilir; `on_process_frame`, `on_processor_setup` ve öteki
     kancalar olduğu gibi aktarılır. Kapı yoksa sarmalayıcı yoktur (bugünkü davranış). Pipecat'in özel alanına
     dokunulmaz, gözlemci alt sınıflanmaz (§1.1).
   - **Kayıt gövdesi ve log yolu test edilebilir (ORTA 3).** `run_call`'ın sonu `finish_call(client, ticket, stats,
     speaker_stats, started, reason) -> dict` işlevine taşınır (özet, `record`, ayrı `voice.speaker` satırı);
     davranış aynı.
   - **Dosya bölünmesi (denetmene notu; §4.2 400 satır).** `agent/speaker.py` kapı (`SpeakerGate`) ve parametreler;
     `agent/speaker_model.py` model, yükleme, semafor, `SpeakerStats`, `GateObserver`.
   - **Tip (DÜŞÜK).** İş türü `Literal["enroll", "window"]`; `manager`, `loader`, `new_manager` tipli; tip
     daraltması `assert` yerine erken dönüş.
   - **Testler (YÜKSEK 3, ORTA 3, DÜŞÜK).** Hat testleri `infra/voice-agent/tests/test_speaker_pipeline.py`'de gerçek
     Pipecat hattıyla: `VADProcessor` (Pipecat'in `VADAnalyzer` uzantı noktasında, genliğe bakan sahte çözümleyici)
     → (kapı) → `HisarSTT` (sahte istemci, `transcribe` sayılır) → `user_agg` (tur olayları dinlenir):
     - test 1 (kapı yok): VAD başlangıcında `on_user_turn_started`, bot konuşurken `InterruptionFrame`, bitişte
       `transcribe` bir kez — bugünkü davranışın eşdeğeri;
     - test 5: kabulde `transcribe` bir kez, STT'ye inen ses bayt bayt aynı ve tekrarsız, kare sırası (ses ve denetim
       kareleri birlikte) korunur;
     - test 6: retle `transcribe` çağrılmaz, `InterruptionFrame` ve tur olayı yok;
     - test 10: hesap hatasında kapı pasif, tutulanlar iletilir, `transcribe` çağrılır;
     - yeni test 15 (sıralı karar): karar beklenirken ikinci parça başlar → iki parça da kendi kararını alır, hiçbir
       kare kaybolmaz (kullanıcı + kullanıcı: 2 `transcribe`; arka plan + kullanıcı: 1);
     - yeni test 16 (gözlemci): kapı açıkken reddedilen arka plan parçası `SpeakingObserver` konuşma süresine ve
       `UserBotLatencyObserver` gecikmesine girmez; kabul edilen parça girer;
     - test 11 güçlenir: sahte yöneticide `remove("user")` çağrıldı, görev `cancelled()`, geciken sonuç uygulanmadı
       (`accepted == 0`);
     - test 12: `finish_call` sahte istemciyle; `record_call` gövdesinde `speaker` / `speaker_` / `scores` yok,
       `voice.speaker` satırı JSON ve yalnızca sayaçlar, `voice.call_ended` satırı değişmez (`main.py`).
     - Sahte `Embedder` meşgul beklemez (`threading.Event.wait`).
   - Kapılar: voice-agent `uv run --frozen ruff check .` ve `pytest -q`; backend ruff `../evals ../infra`.
   - Belge: Bilinçli sınırlar ve ADR-089 ek 6'ya bir cümle (security DÜŞÜK): "VAD kararından önceki ≤ `start_secs`
     ses STT'nin ön tamponuna girer; reddedilen parçadan hemen sonra (1 sn içinde) kabul edilen parçanın başına bir
     hece kadar eklenebilir." ADR eki yönetici commit'i (TL onaylı metin, bu sürüm).

5. **Compose — `devops`.** `infra/compose.yml` voice-agent ortamına
   `VOICE_AGENT_SPEAKER_WORKERS: ${VOICE_AGENT_SPEAKER_WORKERS:-2}`. `mem_limit` değişmez (ölçüme göre ayrı karar).
   - Test: `cd infra && docker compose --env-file .env.example -f compose.yml --profile '*' config -q` (CI'daki
     compose doğrulaması, `.github/workflows/ci.yml:144`).

Ölçümden sonra (ayrı küçük plan sürümü): önerilen varsayılanların ölçülen değerle güncellenmesi, gerekirse model
değişimi (K2), kalıcı ölçü (görüşme kaydına sayaç, göç) ve asistan başına ayar (K5).

## Anayasa / ADR etkisi

**§8 satırı (taslak, `docs/ANAYASA.md` › teknoloji yığını, "Gürültü bastırma" satırının altına):**

```markdown
| | Konuşmacı doğrulama | 3D-Speaker CAM++ (`3dspeaker_speech_campplus_sv_en_voxceleb_16k`, Apache-2.0; ağırlık sabit + SHA-256) + sherpa-onnx 2.0.0 (`SpeakerEmbeddingExtractor`) | yürürlükte (KV, ADR-089 ek 6) | voice-agent hattında VAD'dan sonra, STT'den önce kapı; ses izi yalnızca oturum belleğinde; varsayılan kapalı |
```

**ADR-089 ek 6 (taslak):**

```markdown
**Ek 6 (2026-11-xx, KV; TL: "<söz>"): konuşmacı doğrulama.**
- **Sorun:** Silero VAD her insan sesini kullanıcı sayıyor; kullanıcının yanındaki kişilerin sesi yazıya dökülüyor ve
  botu kesiyor (kesme VAD başlangıcında, `VADUserTurnStartStrategy`).
- **Karar:** görüşmenin ilk kullanıcı konuşmasından (bot susarken, `voice_speaker_enroll_ms`) oturum içi ses izi; VAD
  Pipecat'in `VADProcessor`'ına taşınır, ardından `SpeakerGate` her konuşma parçasının ilk penceresini
  (`voice_speaker_window_ms`) izle karşılaştırır (kosinüs ≥ `voice_speaker_threshold_pct`). Ret edilen parça STT'ye ve
  tur denetleyicisine ulaşmaz: yazıya dökülmez, botu kesmez. Üst üste ret emniyeti kapıyı görüşme boyunca açar. Model
  3D-Speaker CAM++ (Apache-2.0), çalışma zamanı sherpa-onnx (süreçte tek çıkarıcı, oturum başına akış). Kurum başına
  bayrak `voice_speaker_check`, varsayılan kapalı; değerler önerilen varsayılan, sunucu ölçümüyle güncellenir.
- **Gizlilik:** ses izi biyometrik veri sayılır; yalnızca oturum belleğinde, görüşme bitince bırakılır; diske, loga,
  görüşme kaydına yazılmaz. Logda yalnızca içeriksiz sayaçlar ve görüşme başına 10 dilimlik puan sayımı (kalıcı
  tanı ölçüsü, eşik ayarı için; parça başına puan ve zaman yok); bu satır görüşme kaydına gitmez.
- **Bedel:** etkin durumda kesme `window_ms` kadar gecikir; kullanıcı susunca ilk ses bütçesi değişmez.
- **Reddedilenler:** ses filtresi (`BaseAudioFilter`; parça bağlamı yok) · kullanıcı susturma stratejisi (STT'yi
  durdurmaz) · tur başlangıç stratejisi + STT'de ikinci denetim (arka plan sesi STT'ye gider, iki karar boş tur
  üretir) · Krisp / ai-coustics (ticari SDK, yığında yok) · pyannote / SpeechBrain (torch, yığında yok) · WeSpeaker
  VoxCeleb ağırlığı (veri kümesi lisansı CC BY 4.0 atıf, 3D-Speaker'a üstünlüğü yok).
```

Kural kapsamı (`arch_rules.py`, taban listeleri) değişmez.

## Doğrulama

- Adım kapıları: `backend-gates` (adım 1, 3: `uv run pytest -q tests/core/test_limits_defaults.py
  tests/portal_api/api/test_ops_api.py tests/portal_api/api/test_voice_agent_api.py tests/test_architecture.py`),
  `frontend-gates` (adım 2), voice-agent ayrı servis kapısı (adım 4), CI compose doğrulaması (adım 5).
  Tam koşu yalnızca teslim kapısından önce bir kez (backend `pytest -q`, ön yüz `vitest run`, voice-agent `pytest -q`,
  iki ruff, `infra/security/pip-audit.sh`, `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına).
- Görsel doğrulama: operatör konsolu "Ses" grubunda altı satır, etiketli (ekran görüntüsü; adım 2).
- Yerel ölçüm yok. E2E yok (TL istemedikçe).
- **Ölçüm (TL, sunucuda, uygulama sonunda; kurumda `voice_speaker_check = 1`):**
  - Senaryolar: (1) sessiz odada tek kişi, ≥ 20 görüşme — **yanlış ret** = `rejected / (accepted + rejected)` (log
    sayaçları); (2) yanda sayılı cümleler söyleyen ikinci kişi — **yanlış kabul** = görüşme metnine (Analitik › Sesli
    görüşmeler) giren arka plan cümlesi / söylenen arka plan cümlesi, ve bu cümlelerde botun kesilip kesilmediği;
    (3) televizyon / radyo; (4) hoparlörden konuşma (yankı); (5) kayıt sırasında ikinci kişinin önce konuşması (K3
    riski); (6) kısa cevaplar ("evet", "hayır") — K4 kuralının etkisi.
  - **Duman denemesi, bayrak 0 (önce):** VAD taşıması bütün kurumların hattını değiştirdiği için kurumda özellik
    kapalıyken birkaç görüşme: bekleme kırılımı (`latency_parts`) ve bot kesme davranışı eskisiyle aynı mı.
  - Senaryo 2'de ayrıca: önce reddedilip aynı parçada sonra kabul edilen durumda STT'nin 1 sn'lik ön tamponunda
    reddedilen bölümden ses kalıyor mu (görüşme metninde arka plan kelimesi).
  - Gecikme: `compute_ms` ortalama / en yüksek (log), kesme gecikmesi (konuşma başı → bot susması, dinleyerek), bekleme
    kırılımı (`latency_parts`, değişmemeli).
  - Kaynak: 8 eşzamanlı görüşmede `docker stats` (CPU, bellek; `mem_limit 1g`), `VOICE_AGENT_SPEAKER_WORKERS` 1 / 2 / 4.
    Not: iptal edilen hesapta `to_thread` iş parçacığı durmaz; semafor `async with` ile bırakıldığı için kısa süre
    işçi sayısının üstünde hesap koşabilir — ölçümde CPU tepesine bakılır.
  - Çıktı: eşik, kayıt süresi, pencere, en kısa parça ve emniyet sayacının ölçülen değerleri → `limits.toml`
    "önerilen varsayılan" güncellemesi (ayrı küçük adım); DENOISE açıkken / kapalıyken ayrı.
- Teslim kapısı: `auditor`, aşama sonunda, push'tan önce.

## TL kararları / soruları

- **K1 — Hatta yer: `VADProcessor` + STT'den önce kapı mı?** Öneri: evet (Tasarım; tek karar, arka plan sesi STT'ye
  gitmez, kesme olmaz). Alternatif: Pipecat'in tur başlangıç stratejisi (Krisp IP emsali) + `HisarSTT.run_stt`'de
  tam parça denetimi — VAD birleştiricide kalır, ama arka plan sesi STT'ye gider ve iki karar boş tur üretebilir.
- **K2 — Model.** Öneri: `3dspeaker_speech_campplus_sv_en_voxceleb_16k` (CAM++, Apache-2.0, VoxCeleb — çok dilli,
  gerçek kayıt koşulları). Alternatif: `…_zh_en_16k-common_advanced` (aynı mimari, büyük Çince-İngilizce veri; Türkçede
  hangisinin iyi olduğu bilinmiyor) — ölçüm kötü çıkarsa ikinci aday olarak denenir. Türkçe riski: iki model de
  Türkçe ile eğitilmedi; konuşmacı izi büyük ölçüde dilden bağımsızdır ama dil uyumsuzluğu eşiği kaydırır — bu yüzden
  eşik ölçümle belirlenir. Ek not: dosyalar 2026-11-19'da yeniden yüklendi (bir haftalık); SHA-256 içeriği sabitler,
  yeniden yüklenirse derleme kırılır (sessiz değişmez). VoxCeleb veri kümesi CC BY 4.0: atıf docs/08'e yazılsın mı?
  Öneri: evet, model satırında kaynak ve atıf.
- **K3 — Kayıt.** Öneri: ilk 3 sn kullanıcı konuşması, yalnızca bot susarken başlayan parçalardan, tutarlılık
  denetimiyle; kayıt dolana kadar kapı geçirgen; görüşme boyunca güncelleme yok (kayma riski); üst üste 4 ret →
  görüşme boyunca pasif. Alternatifler: (a) kayıt sonrası yüksek puanlı parçalarla izi güncelleme (uzun görüşmede
  ses değişimine dayanır, arka plana kayma riski); (b) emniyet sayacı yok (yanlış kayıtta kullanıcı görüşme boyunca
  susar); (c) karşılamada kullanıcıdan cümle istemek (deneyimi uzatır).
- **K4 — Pencereden kısa, `min_ms`'den de kısa parça.** Öneri: geçer (kısa "evet / hayır" kaybolmasın; yanlış kabul
  bugünkü davranış). Alternatif: düşer (arka plandaki kısa sesler botu hiç kesmez, ama kullanıcının kısa cevabı
  kaybolabilir).
- **K5 — Asistan başına ayar.** Öneri: ilk sürümde yok; kurum başına bayrak ve değerler operatör konsolundan
  (ölçümden önce asistan ayarı açmak yanlış eşiklerin yayılması demek). Alternatif: ses kanalına
  `speaker_check` alanı (studio tanımı, sihirbaz, docs/03 asistan alanları; `platform-engineer` + `frontend-engineer`
  ek adımları).
- **K6 — Bayrağın yeri.** Öneri: kurum kısıtı (`voice_speaker_check`, panelden kurum başına, yeniden başlatmasız;
  pilot kurumda açılır). Alternatif: DENOISE gibi süreç ortam değişkeni (`VOICE_AGENT_SPEAKER_CHECK`; kurum ayrımı yok,
  değişiklik yeniden başlatma ister).
- **K7 — Puan dağılımı loglansın mı?** (TL: önerilen; sürüm 2'de kalıcı, TL: "Onayla, dağılım kalıcı".) Öneri:
  görüşme başına 10 dilimlik puan sayımı (ör. `0.2–0.3: 5`), parça başına puan ve zaman yok; sürüm 1 "yalnızca ölçüm
  dönemi" diyordu, sürüm 2 kalıcı tanı ölçüsü olarak tanımlar (Tasarım › Sayaçlar). Eşik ayarı için gerekli; tek bir sayı
  izden geri çevrilemez. Alternatif: yalnızca kabul / ret sayaçları (eşik ayarı daha kaba). `security` danışması
  adım 4'te.
- **K8 — KVKK.** Ses izi geçici de olsa biyometrik işlemedir. Öneri: özellik kurum başına açılır; açmadan önce
  kurumun aydınlatma metninde yer alması kurum sorumluluğu olarak docs/11 satırına ve operatör konsolu ipucuna yazılır;
  hukuk görüşü TL'de. Alternatif: görüşme başında kullanıcıya ayrıca bildirim / onay (portal "Sesli dene" ekranında
  metin; ön yüz adımı eklenir).
- **K9 — Hazır çözüm yeterli olmazsa.** Ölçümde yanlış kabul / ret kabul edilemezse yama yerine seçenekler TL'ye:
  ikinci model, arka plan sesi bastırma için ayrı teknoloji (ör. ticari SDK — yığın dışı, ayrı karar) ya da özelliğin
  kapalı kalması.

## İzleme

| İstek | Madde |
|---|---|
| "API'nin varlığı ve kullanım biçimi" | Bugün › sherpa-onnx (kurulu paket + v2.0.0 kaynağı), Tasarım › `SpeakerGate` |
| "Model seçimi: lisans, kaynak, SHA-256, boyut, imaja ekleme; Türkçe riski" | Bugün › Model adayları, Tasarım › Model, Adım 4 Dockerfile, K2 |
| "Boru hattında yer … kesme … Pipecat'in kendi mekanizması" | Bugün › VAD → STT → kesme zinciri, Hazır çözüm › hatta yer, Tasarım › Hattın yeni sırası, K1 |
| "Kayıt (enrollment) … bot karşılaması … ilk konuşan arka plandaki kişiyse" | Tasarım › `SpeakerGate` 1, 3; Bilinçli sınırlar; K3 |
| "Eşik, kayıt süresi, en kısa parça `limits.toml`'dan … varsayılan kapalı" | Tasarım › Ayarlar, Adım 1, 3; K4, K6 |
| "Asistan başına ayar gerekip gerekmediği" | K5 |
| "CPU gecikme bütçesi … eşzamanlı oturum … num_threads … mem_limit … paylaşım / thread-safe" | Bugün › sherpa-onnx (kaynak kanıtı), Tasarım › Model, süreç ve gecikme; Doğrulama › Ölçüm |
| "Gizlilik … ses izi saklanmaz … puan loglanabilir mi … security veto" | Tasarım › Gizlilik, Adım 4 (veto), K7, K8 |
| "Testler … sahte extractor … model yoksa pasif … test_config … ölçüm planı … E2E yok" | Adım 4 testleri 1–13, Doğrulama |
| "Belgeler: SES.md, ADR-089 … docs/04 … mimari-harita" | Anayasa / ADR etkisi, Adım 1–4 belgeleri (docs/04 değişmez: yerel kurulumda özellik kapalı, imaj aynı) |
| "Sahip ajan voice-engineer; limits.toml / compose / Dockerfile" | Adımlar (sahip, danışılan, bağlı dosya) |
| "Toplu transkripsiyon konuşmacı ayrımı kapsam dışı" | Kaynak › Kapsam dışı |

## Sürüm notu

**Sürüm 2 (2026-11-26)** — tasarım kapısı `docs/denetim/2026-11-26-kv-tasarim.md` (ŞARTLI UYGUN) şartları:
1. Bulgu 1 (K7): puan dağılımı `SpeakerStats.scores`, dilim formülü ve log biçimiyle adım 4'e ve test 12'ye işlendi;
   kalıcı ve içeriksiz tanı ölçüsü olarak tanımlandı (§15'e girmez), ADR eki taslağına cümle (Tasarım › Sayaçlar,
   Gizlilik, ADR-089 ek 6, K7).
2. Bulgu 2: sayaçlar `CallStats` / `summary` dışında; `run_call` `record`'dan ayrı `voice.speaker` satırı yazar;
   test 12 `record_call` gövdesinde anahtar olmadığını denetler.
3. Bulgu 3: konuşma başı yalnızca iz hesabına girer (halka tampon), aşağı yeniden iletilmez; test 5 bayt bayt aynı
   ve tekrarsız olduğunu ölçer.
4. Bulgu 4: hesap ayrı görevde, `process_frame` beklemez; karar sonraki karede uygulanır, sistem kareleri tampona
   girmez (Tasarım › `SpeakerGate` 2, 5; test 5). Bulgu 5: yükleme `run_call`'da `build_pipeline`'dan önce,
   `to_thread` + süreç kilidi, sonuç saklanır (test 10). Bulgu 6: kayıttaki aday karşılaştırması
   `SpeakerEmbeddingManager` ile (ekle / puanla / sil). Bulgu 7: VoxCeleb CC BY 4.0 atfı docs/08 ve Dockerfile yorumu.
5. Bu sürüm TL onay satırıyla commit'lenir; denetmen yeniden çağrılır.

Öneriler de işlendi: bayrak 0 duman denemesi ve ret→kabul ön tampon gözlemi (Doğrulama › Ölçüm), `max_allowed`
notu (adım 1 docs/11). Ek: yürütme biçimi (Adımlar başı, TL kararı).

**Sürüm 3 (2026-11-26)** — tasarım kapısı 2. tur `docs/denetim/2026-11-26-kv-tasarim-2.md` (ŞARTLI UYGUN) şartları:
1. Bulgu 1: `EndFrame` denetim karesi; beklemesiz `closed` durumu, kaynak bırakma `cleanup()` geçersiz kılmasında
   (Tasarım › `SpeakerGate` 5); test 11 "hesap sürerken `EndFrame`, ardından ses" durumunu kapsar.
2. Bulgu 2: kapı başına en çok bir hesap görevi (`windows_skipped`); görev yalnızca iz çıkarır, yönetici çağrıları
   `process_frame` içinde olay döngüsünde (Tasarım › `SpeakerGate` 2, "Neden kilit gerekmez"); test 14.
3. Bulgu 3: görev içi `try/except`, "hata" durumu, `voice.speaker_failed`, sonraki karede pasif ve tampon iletimi;
   test 10 görevde istisnayı ölçer.
4. Bulgu 4: KV ile sınırlı TL istisnası kaydı (`2026-11-26-tl-karar-kv-ana-oturum.md`: sapılan maddeler, süre,
   ileti satırı); Yürütme paragrafı ona ve `TL istisnası:` satırına bağlandı. Eski kayıt değiştirilmedi. Kalıcı
   kullanım için ADR-098 eki ayrı iş (KV önkoşulu değil).
5. Bu sürüm TL onay satırıyla commit'lenir; denetmen yeniden çağrılır.

Öneriler de işlendi: sessizlikte ses göndermeyen istemci notu, `voice.speaker` satırının ne zaman yazıldığı,
iptal edilen hesapta semafor notu (Ölçüm).

**Sürüm 4 (2026-11-26)** — tasarım kapısı 3. tur `docs/denetim/2026-11-26-kv-tasarim-3.md` (ŞARTLI UYGUN) şartları:
1. Bulgu 1: durum okuma / yazma, karar ve yönetici çağrıları yalnızca `SystemFrame` yolunda (giriş görevi); sistem
   dışı kareler durum okumaz (Tasarım › `SpeakerGate` 2, "Durum yalnızca giriş görevinde"); `cleanup()` ilk iş
   `closed` kurar (5. madde); test 11 ve 14'e kalem.
2. Bu sürüm TL onay satırıyla commit'lenir; denetmen yeniden çağrılır.

Öneriler de işlendi: kapalı durumda tampon iletilmez, boşaltma `cleanup()`'ta; tutulan başlangıç varken
`VADUserStoppedSpeakingFrame` atılır. İleti satırı biçimi kalıcı ADR-098 ekinde tanımlanacak (ayrı iş).

**Sürüm 5 (2026-11-26)** — adım 1 incelemesi (reviewer, 565123dc): YÜKSEK (bayrağın konsol tavanı 0) ve ORTA (testte
`max_allowed` denetlenmiyor) için adım 1b; DÜŞÜK'ler: docs/11 emniyet satırı notu (1b), `TL istisnası:` satırında
yalnızca adımın sahibinin yolları (Yürütme ve 1b). TL: "Plan sürüm 5 ve denetmen". Ek: "iki koşulu var, üçü de"
yazım tutarsızlığı düzeltildi (4. tur önerisi). Kapsam dışı not: docs/11 `voice_call_retention_days` satırındaki
"aralık içinde iki kat kuralı yok" ifadesi konsol yoluyla çelişiyor (KV'den önce de vardı; İleride).

**Sürüm 6 (2026-11-26)** — hat sonu incelemesi (reviewer, adım 1b–5) ve adım 4 security DÜŞÜK'leri için adım 4b:
YÜKSEK 1 bekleyen parça kayboluyor → sıralı karar (TL); YÜKSEK 2 gözlemciler reddedilen konuşmayı sayıyor →
`GateObserver` (TL); YÜKSEK 3 test 1 davranışı ölçmüyor → hat testi; ORTA kare sırası, iz sesi sınırı, testler 5 / 6 /
10 / 12; DÜŞÜK test 11, atlanan pencere, tip, sahte embedder; denetmene: `speaker.py` bölünmesi. Bilinçli sınırlara
ve ADR eki taslağına VAD öncesi baş cümlesi. Kapsam dışı (İleride): bilet kurma ve eşik dönüşümü router'da (mevcut
desen; reviewer "denetmene" notu).

