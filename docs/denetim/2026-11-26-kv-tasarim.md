PLAN SÜRÜMÜ: `b65d6677aa7b450f85f414bab3c18b46bdf1ad04` — `docs/planlar/KV.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Mimari yön doğru: VAD Pipecat'in resmî `VADProcessor`'ına taşınıyor, ardından `FrameProcessor` olarak bir kapı
geliyor; ses izi sherpa-onnx ile çıkarılıyor; yeni paket yok, yalnızca SHA'lı bir model dosyası ve onun ADR eki ile §8
satırı ekleniyor; ayarlar limits.toml'dan biletle geliyor. Yetenek iddialarının hepsi kurulu paketten, v2.0.0
kaynağından ve modeli indirip yükleyerek doğrulandı. Ancak planda dört eksik var: TL'nin onayladığı K7 adımlara
işlenmemiş ve "geçici kod" olarak kalıyor; sayaçların yalnızca loga gidip kayda gitmeyeceği yol belirsiz; kabulde ses
başı iki kez gönderilebilir; bir Pipecat davranış iddiası yanlış. Şartlar plana işlenip TL'ye gösterilmeden kod izni
yoktur.

Önkoşul:
- `git rev-parse b65d6677` → `b65d6677aa7b450f85f414bab3c18b46bdf1ad04`. Commit yalnızca `docs/planlar/KV.md`'yi
  ekliyor (+449). İletide `TL onayı: 2026-11-26 — "Önerilerle onayla" (K1–K9 önerilen)` satırı var.
- `python3 .github/scripts/tl_approval.py 948cf765 b65d6677` → "1 commit denetlendi, 0 sorunlu", çıkış 0.
- Plan bu SHA'dan beri değişmemiş (HEAD = b65d6677).

Doğrulananlar (Pipecat 1.14.0 ve sherpa-onnx 2.0.0, voice-agent `.venv`):
- **Bugünkü hat** (`infra/voice-agent/agent/session.py:112–131`): VAD birleştiricinin içinde
  (`vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.3))`). Başlangıç stratejileri plandaki gibi.
- **Birleştirici** (`llm_response_universal.py`): 813–825 VAD yalnızca `vad_analyzer` verilirse kuruluyor, `None`
  desteklenen bir durum; 1352–1363 `_queued_broadcast_frame` VAD karesini hem kendi kuyruğuna hem yukarı itiyor;
  1381, 1396–1419 tur başlangıcında `broadcast_interruption()`; 184 `audio_idle_timeout` varsayılanı 1,0.
- **`VADProcessor`** (`processors/audio/vad_processor.py`): resmî işlemci; `broadcast_frame` ile kareyi iki yöne
  gönderiyor; `speech_activity_period=0.2` ve `audio_idle_timeout=1.0` birleştiricideki değerlerle aynı;
  `SpeechControlParamsFrame` aynı denetleyiciden (`vad_controller.py:142`) iki yöne yayılıyor. Pipecat belgesi
  `VADProcessor`'ı birleştirici dışında VAD koşturmak için öneriyor (external turn management sayfası).
- **Kapalıyken eşdeğerlik:** `STTService.process_frame` (`stt_service.py:481–486`) VAD karelerini geldiği yönde
  iletiyor; `SegmentedSTTService` (917–930) yönden bağımsız işliyor; tur bitiş stratejisi yalnızca kareye bakıyor
  (`turn_analyzer_user_turn_stop_strategy.py:176–184`). Kaynak düzeyinde davranış farkı yok; fark kare sırasında
  (STT VAD başlangıcını sesten önce, bitişi birleştiriciden önce görür). Planın test 1'i bunu koruyor.
- **Hazır parça olmadığı:** Pipecat'te konuşmacı doğrulama işlemcisi yok (yalnızca xtts TTS).
  `ProposedUserStartedSpeakingFrame` / `ExternalUserTurnStartStrategy` yalnızca tur kararı veriyor, STT'ye giden sesi
  durdurmuyor; `TranscriptionUserTurnStartStrategy` arka plan konuşmasının yazısından da tur açar, planın (d)
  gerekçesi doğru. Kapı `FrameProcessor` genişletme noktasında, özel alanlara dokunmuyor; "yama değildir" gerekçesi
  tutuyor (§1.1).
- **sherpa-onnx 2.0.0:** imzalar plandaki gibi (`SpeakerEmbeddingExtractorConfig(model, num_threads=1, debug=False,
  provider='cpu')`; çıkarıcıda `create_stream / compute / is_ready / dim`; yöneticide `add / score / verify /
  remove`). v2.0.0 `python/csrc/speaker-embedding-extractor.cc` kurucu, `create_stream`, `compute`, `is_ready`'de
  `gil_scoped_release`; `speaker-embedding-manager.cc`'de `Add` normalize ediyor, `Score` kosinüs, bilinmeyen adda
  -2.0; model türü `framework` üst verisinden (`speaker-embedding-extractor-impl.cc`).
- **Model dosyası:** GitHub API `3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx`, 29 596 979 bayt, digest
  `sha256:98daf9bc…a88bb5`, güncelleme 2026-11-19; ModelScope `License`: "Apache License 2.0". Dosya indirildi,
  `shasum` aynı; sherpa-onnx 2.0.0 ile `validate()` True, `dim` 512; 0,4 / 0,8 / 3 sn ses için 9 / 7 / 17 ms (Mac;
  sunucu ölçümünün yerine geçmez). `add("user", …)` aynı adla ikinci kez False.
- **Kısıtlar ve bilet:** `catalog.py` `FLAGS` (229) ve `BOUNDS` (235) plandaki gibi; `limits_admin.py:53` "voice"
  grubu, 84–88 `max_allowed`; `agent.py:92–98` bilet kuruluşu; `TenantLimits.effective` sözleşmede (`core.py:34`);
  `labels.ts` üretilen tipe bağlı değil; `parse_ticket` yalnızca bilinen anahtarları okuyor.
- **Süreç:** sahiplik matrisine uyuyor (voice-agent, Dockerfile, `agent.py`, docs/08 → voice-engineer; catalog,
  limits_admin, docs/11 → platform-engineer, limits.toml bağlı dosya; compose → devops). Adım 1, 2 ve 3 başlamadan
  incelenecek (ek 5 madde 2). Yeni teknoloji kod adımından önce ADR eki ve §8 satırıyla (adım 0); ADR-089'da sıradaki
  ek 6. Kural kapsamı, taban, göç, dış yüzey yok; E2E yok; security veto adımı planda (`security.md:29`).

BULGULAR (önem sırasıyla):
1. [ANAYASA §1.1 madde 3; §10 (onaylı plan = uygulanan plan)] `docs/planlar/KV.md:184–186, 242, 306, 325–326,
   422–425` — TL K1–K9'u "önerilen" ile onayladı; K7 önerisi görüşme başına 10 dilimlik puan dağılımı (yalnızca ölçüm
   dönemi, sonra kaldırılır). Plan hâlâ "K7'de TL ve security kararına bağlı" diyor (242); adım 4 `main.py` satırında
   yalnızca `speaker_accepted/rejected` (306); test 12 "puan yok" (325). Uygulayan ajan davranışı plandan çıkaramaz;
   "ölçümden sonra kaldırılır" §15'te yazılı olmayan geçici kod. Düzeltme: K7 sonucunu adım 4'e somut yazın
   (`SpeakerStats` alanı, log anahtarı ve dilim biçimi, test 12 dağılımı kapsar ve parça başına puan / zaman olmadığını
   denetler, security veto kapsamı). Dağılım ya kalıcı ve içeriksiz tanı ölçüsü olarak tanımlansın ya da kaldırma
   koşuluyla §15'e girsin (ADR eki taslağına bir cümle).
2. [ANAYASA §7.7, ADR-089 ek 3 (kayıt yalnızca tanımlı alanlar)] `docs/planlar/KV.md:186–187, 305–306` — Sayaçların
   "özet sözlüğüne girmeyip yalnızca log satırına gideceği" ve `main.py`'nin loglayacağı söyleniyor; oysa
   `main.py:56` yalnızca `run_call`'ın döndürdüğü `summary`'yi görüyor ve bu, `session.py:220–223`'te
   `record(client, summary)` ile voice-service'e giden sözlüğün kendisi. Bu yolla sayaç kayıt isteğine girer.
   Düzeltme: yolu yazın (log satırı `run_call` içinde, ya da `record`'a gitmeyen ayrı dönüş değeri); test 12 sahte
   istemcinin `record_call` gövdesinde `speaker` anahtarı olmadığını doğrulasın.
3. [ANAYASA §4.2, §9] `docs/planlar/KV.md:165–169, 317–318` — "Tampona `start_secs` kadar önceki ses de katılır";
   kabulde aşağı iletilip iletilmeyeceği belirsiz. `VADProcessor` sesi VAD kararından önce iletiyor; kapı boştayken o
   ses STT'ye zaten geçmiş, `SegmentedSTTService` konuşma yokken son 1 sn'yi tutuyor (`stt_service.py:997–1002`).
   Yeniden iletilirse STT parçasında iki kez bulunur. Düzeltme: konuşma başı yalnızca iz hesabına girsin; kabulde
   yalnızca `VADUserStartedSpeakingFrame`'den sonra tutulan kareler iletilsin. Test 5, STT'nin aldığı sesin özgün sesle
   bayt bayt aynı ve tekrarsız olduğunu ölçsün.
4. [ANAYASA §12] `docs/planlar/KV.md:167, 181` — "Sistem kareleri bekletilmez" ile "iz `process_frame` içinde
   beklenir" birlikte kurulamaz: sistem kareleri (`InputAudioRawFrame`, `CancelFrame`, `InterruptionFrame`) tek giriş
   görevinde sırayla işleniyor (`frame_processor.py:1321–1339`); `process_frame` içinde bekleme (semafor dahil) bunları
   da bekletir. Düzeltme: hesabı ayrı görevde başlatın, sonuç gelene kadar kareleri tamponlayın, sırayı bozmadan
   boşaltın; ya da iddiayı düzeltip gecikmenin üst sınırını yazın.
5. [ANAYASA §4.2.6] `docs/planlar/KV.md:151–152, 193, 323` — Model "açık ilk görüşmede yüklenir" ve "yüklenemediyse
   kapı hatta eklenmez"; `build_pipeline` eşzamanlı (`session.py:112`), yükleme yeri ve biçimi yok. Olay döngüsünde
   yüklenirse ilk görüşme tüm görüşmeleri bekletir; eşzamanlı iki görüşme iki kez yükleyebilir. Düzeltme: `run_call`'da
   `build_pipeline`'dan önce `asyncio.to_thread` ile, süreç düzeyinde tek seferlik kilitle. Test 10 ilk görüşmede
   başarısız yüklemeyi de kapsasın.
6. [ANAYASA §6, §1.1 madde 1] `docs/planlar/KV.md:119, 160–162` — "Kendi benzerlik kodumuz yok" deniyor, ama kayıttaki
   "adayın ortalamasına benziyorsa" denetiminin hesabı yazılmamış; yönetici aynı adı ikinci kez kabul etmiyor. Elle
   ortalama / kosinüs riski. Düzeltme: aday karşılaştırmasının da `SpeakerEmbeddingManager` ile yapıldığını yazın (ör.
   `add("candidate", liste)` → `score` → `remove`).
7. [ANAYASA §10] `docs/planlar/KV.md:332–333, 405–406` — K2 önerisi (VoxCeleb CC BY 4.0 atfı docs/08 model satırına)
   onaylandı, adım 4 belge kalemi içermiyor. Düzeltme: atfı adım 4 belge listesine ve Dockerfile kaynak yorumuna ekleyin.

Şartlar (UYGUN için):
1. Bulgu 1: K7 sonucu adım 4'e ve test 12'ye işlenir; dağılım kalıcı tanımlanır ya da §15'te kaldırma koşuluyla yer alır.
2. Bulgu 2: sayaçların log yolu kayıt isteğine girmeyecek biçimde yazılır ve testle doğrulanır.
3. Bulgu 3: konuşma başının yalnızca iz hesabına girdiği yazılır; test 5 tekrarsızlığı ölçer.
4. Bulgu 4–7 plan metninde düzeltilir.
5. Yeni plan sürümü TL onay satırıyla commit edilir ve denetmen yeniden çağrılır.

Şartların durumu: önceki kayıt yok (ilk tasarım kapısı).

ÖNERİLER (karar etkilemez):
- VAD taşıması bayrak kapalıyken de bütün kurumların hattını değiştiriyor; sunucu ölçümüne bayrak 0 iken kısa duman
  denemesi ekleyin (bekleme kırılımı `latency_parts` ve kesme davranışı eskisiyle aynı mı).
- Önce reddedilip aynı parçada sonra kabul edilen durumda (test 7) STT'nin 1 sn'lik ön tamponunda reddedilen bölümden
  önceki ses kalabilir; ölçüm senaryosu 2'de gözlenmeli.
- `max_allowed` iki kat kuralı (`limits_admin.py:84–88`) eşiği tek seferde 30'dan en çok 60'a çıkarabiliyor; docs/11
  satırında belirtilebilir.

Kaynaklar: Pipecat external turn management ve 1.0 migration belgeleri; GitHub API `k2-fsa/sherpa-onnx`
releases/tags/speaker-recongition-models; sherpa-onnx v2.0.0 kaynağı (speaker-embedding-extractor.cc,
speaker-embedding-manager.cc, speaker-embedding-extractor-impl.cc); ModelScope
`iic/speech_campplus_sv_en_voxceleb_16k`.
