# SES — Ses platformu: hizmet olarak STT/TTS, ses stüdyosu, klonlama, ses ajanları ve dijital santral

TL (2026-11-06): STT ve TTS modellerini hizmet olarak sunmak; sesli asistanlar için altyapı; portal asistanlarında
istenirse sesle çalışma; Asterisk ile dijital santral, isteyen müşteri kendi santralini bağlar. TTS seçimi TL:
"VoxCPM2 … Bunu kullan bence". 0. aşama onayı: "Evet başla".

TL (2026-11-07): STT turbo ile devam ("Bildiğim bir model … şimdilik ölçmeyelim … Gerekirse modelleri ilerde
değişiriz"); uçlar modelden bağımsız; platformda ses stüdyosu, kütüphane, klonlama (rıza + dört göz + filigran),
sözlük, ses ajanları (harness), toplu transkripsiyon, kullanım ve denetim. Plan onayı: "onaylıyorum mevcut renklerle
devam et, ancak ses stüdyosuna magenta gibi biraz böyle renklerde ekle."

Durum: **0. aşama bitti** (ölçüm aşağıda); **S1–S8 planı onaylı; S1 kodu bitti** (ADR-088; TL 2026-11-07 "onaylıyorum başla") — sunucuda doğrulama bekliyor
(`make gpu-fetch` + `gpu-pull` + `gpu-up`, `models-sync`, `up-app`, `gpu-smoke`, uçların API anahtarıyla denemesi).
S1 kapsam notu: eşzamanlı akış sınırı (`voice_concurrent_streams`, yeni Redis kullanıcısı) S6'ya kaydı.
S1 sunucuda doğrulandı (2026-11-07: TTS, STT, ses listesi API anahtarıyla). **S2 kodu bitti** (Türkçe okunuş kendi kodumuz,
okunuş önizlemesi, Ses Stüdyosu); TTS harcaması 0 yazılıyor — karar S8'de (ADR-088 eki).
**S3 kodu bitti** (kurum sözlüğü: telaffuz + tanınacak kelime, `voice_lexicon_entries`, Ses › Sözlük).
**S4 planı onaylı** (TL 2026-11-08: "A ile devam auidoSeal'ı onaylıyorum. s4a'dan başla"; klonlama yolu
"onaylıyorum karışık yol ile devam et" — ADR-088 eki); **S4a kodu bitti** (kurum sesleri, rıza sayfası, dört göz,
geri çekme; `voice_profiles`, `voice_consents`, Ses › Kütüphane) — sunucuda klon denemesi bekliyor; **S4b kodu bitti** (her seslendirmede AudioSeal filigranı, `voice_syntheses`,
`/v1/audio/detect`, Ses › Doğrulama, kullanım geçmişi) — sunucuda filigran gecikmesi ve kurulum denemesi bekliyor. Her aşama kendi ayrıntılı planıyla (dosya dosya
adımlar) → TL onayı → kod → adım başı commit.

## Modelden bağımsızlık

- Kod yalnızca **rolü** bilir: `stt`, `tts` (değişmez: model rolü, ADR-026). Rol → model `infra/models.toml`'da.
- Modele özgü farklar (klon parametresi, örnekleme hızı, ses listesi, zaman damgası biçimi) `voice` modülündeki
  `SpeechEngine` portunun **bağdaştırıcısında**; bağdaştırıcı `models.toml` `family` alanıyla seçilir
  (`whisper`, `voxcpm`). Model değişince: `models.toml` + gerekirse yeni bağdaştırıcı. Dış API, portal, rıza ve
  sözlük kodu değişmez.

## Mimari

- **Modül `voice`** (anayasa §2'ye eklenir): sesler, rızalar, örnek kayıtlar, sözlük, toplu işler, ses kanalı
  ayarları, santral eşlemesi ve sentez denetim kaydı tabloları onun. Yalnızca contract'larla konuşur: inference
  (rol ve katalog), harness (ajan koşusu), studio (asistan tanımı), platform (kurum, kullanıcı, anahtar, denetim).
  Durum değişikliği outbox olayıyla (ör. `voice.revoked` → ajan ve API sesi anında kapatır).
- **Süreç `voice-service`** (anayasa §2 süreç listesine eklenir): OpenAI uyumlu `/v1/audio/transcriptions`,
  `/v1/audio/speech`, `/v1/audio/voices` ve toplu iş uçları. API LiteLLM'e doğrudan gitmez: sözlük, Türkçe metin
  düzeltme, ses izni, rıza, filigran ve denetim API'de ve ajanlarda aynı yoldan uygulanır. Arkada LiteLLM rol adıyla;
  harcama / bütçe LiteLLM'in mekanizması.
- **Port arkasında:** toplu iş kuyruğu (DBOS), ses dosyaları (kurumun nesne deposu), filigran (`Watermarker`).
- **Değişmezler:** ses içeriktir, loglanmaz; denetimde yalnızca üst veri (kim, hangi ses, ne zaman, kaç karakter /
  saniye). Klon ses biyometrik veri: açık rıza, dört göz onayı, geri çekme. Kısıtlar `limits.toml`; her tabloda
  kiracı süzgeci + RLS.
- **Arayüz:** tek konsol, kenar menüde "Ses" › Stüdyo · Kütüphane · Sözlük · Toplu işler · Kullanım; ses ajanı
  asistan ekranında sekme (ayrı ajan tasarımcısı yok). Renkler mevcut tasarım DNA'sı; **Ses Stüdyosu'na magenta
  vurgu** (TL) — S2'de `docs/design-dna.md`'ye ses vurgu tokenı olarak eklenir (açık/koyu tema, kontrast denetimi).

## Aşamalar (S1–S8)

| # | Aşama | İçerik |
|---|---|---|
| S1 | Temel ve API | ADR-088 + anayasa (voice modülü, voice-service, §8 vLLM-Omni); `models.toml` `stt` (Whisper large-v3-turbo, 0,03) ve `tts` (VoxCPM2, 0,11) — toplam pay 0,92; `SpeechEngine` bağdaştırıcıları; OpenAI uyumlu uçlar; hazır sesler (etiketli); dakika / karakter ölçümü ve fiyat; kısıtlar; Traefik; `gpu-smoke` ses denemesi; PoC compose silinir |
| S2 | Ses Stüdyosu + Türkçe okunuş | Türkçe metin düzeltme (tutar, tarih, saat, kısaltma, IP) ve okunuş önizlemesi; TTS denemesi (ses, hız, ton); STT (mikrofon / dosya, kelime zamanlaması, güven); "Kodu göster" (curl / Python); magenta vurgu |
| S3 | Sözlük ve telaffuz | TTS: ürün adı, kısaltma, sayı okuma kuralı; STT: kurum kelimeleri (Whisper ipucu metni); bir kez tanımlanır, API ve ajanlarda geçerli |
| S4 | Kütüphane, klonlama, rıza, filigran | Kurum sesleri (Taslak / Rıza bekliyor / Onaylı / Askıda), kullanım izni (proje, anahtar), kullanım geçmişi; sihirbaz: ses sahibine bağlantı → kendi cihazında rıza + rastgele doğrulama cümlesini sesli okuma (STT doğrular) → örnek kayıt (canlı kalite) → önizleme → ikinci yönetici onayı; geri çekme her yerde anında; her sentezde filigran + denetim; "Bu ses bizde mi üretildi?" |
| S5 | Toplu transkripsiyon ve analitik (kodu bitti; sunucuda deneme bekliyor) | DBOS kuyruğu, yükleme / bağlı kaynak, indirimli gece penceresi; transkript + `strong` rolüyle özet, duygu, konu |
| S6 | Ses ajanları (harness) (sürüyor) | Asistanda "Ses kanalı": ses, araya girme, sessizlik süresi, insana aktarma; Pipecat oturumu; tarayıcıdan test çağrısı (WebSocket); STT / LLM / TTS ayrı ms göstergesi; sesli kanalda yazma aracı yok |
| S7 | Telefon | Asterisk (ayrı profil), müşteri SIP trunk'ı (operatör onaylı, IP izin listesi, TLS/SRTP), numara → asistan, temsilciye aktarma, kayıt varsayılan kapalı |
| S8 | Kullanım ve maliyet | Dakika / karakter, eşzamanlı kanal – paket sınırı, zirve saat grafiği (sayaçlar S1'den birikir) |

### S4 ayrıntısı (TL onayı 2026-11-08)

**S4a — Kütüphane, rıza, dört göz, geri çekme** (adım başı commit):
1. ADR-088 eki (karışık yol) ve bu plan.
2. Tablolar (göç 0086): `voice_profiles` (ad, durum, ses sahibi, örnek, izinli anahtarlar, isteyen / onaylayan,
   geri çekme), `voice_consents` (imzalı bağlantının özeti, rıza metni sürümü, doğrulama cümlesi, STT puanı, rıza
   kaydı). Kayıtlar `voice` kovasında. Kısıtlar: `voice_profiles_per_tenant`, `voice_sample_min_seconds`,
   `voice_sample_max_seconds`, `voice_consent_link_hours`. `VoiceLibraryService` durum makinesi (Taslak → Rıza
   bekliyor → Onay bekliyor → Onaylı ⇄ Askıda → Geri çekildi), onaylayan ≠ isteyen; inference `SpeakerRegistry`
   (vLLM-Omni ses yükle / sil); seslendirmede klonun durumu her istekte okunur.
3. Portal uçları `/api/voice/library` (okuma üye, yazma owner/admin) ve girişsiz rıza uçları
   `/api/voice/consent/{bağlantı}` (tek kullanımlık, süreli; doğrulama cümlesi STT ile, örnek kayıt, reddet);
   Traefik yalnızca bu yolu açar.
4. Ekranlar: Ses › Kütüphane (liste, durum, sihirbaz, onay, askıya al, geri çek), rıza sayfası (ses sahibinin
   cihazında), stüdyoda onaylı klon sesler. Belgeler.

Kapsam notları: bağlantı yönetici tarafından kopyalanıp iletilir (e-postayla gönderim sonra); `voice.revoked` olayı
ilk tüketicisiyle (S6 ses ajanı) eklenir — bugün seslendirme durumu her istekte okuduğu için geri çekme zaten anında.

**S4b — Filigran ve kullanım geçmişi** (TL onayı 2026-11-09, adım başı commit):
1. ADR-088 eki (AudioSeal, ayrı CPU konteyneri), anayasa §8 satırı, `infra/watermark` imajı ve compose servisi
   (yalnızca `watermark` ağı; voice-service ve portal-api erişir).
2. voice `Watermarker` portu ve HTTP bağdaştırıcısı; her seslendirmede iz (modelden WAV → iz → istenen biçim; servis
   yoksa `watermark_unavailable`). `voice_syntheses` (göç 0087; kim, hangi ses, kanal, karakter, süre, zaman — metin
   ve ses yok; saklama `voice_synthesis_retention_days`). Tespit servisi ve `/v1/audio/detect` (sonuç: iz var mı,
   olasılık, bu kurum / başka Hisar kurumu / iz yok; bu kurumsa süresi yakın üretim kayıtları).
3. Portal uçları (`/api/voice/detect`, sesin kullanım geçmişi) ve ekranlar: Ses › Doğrulama (dosya yükle), kütüphane
   ayrıntısında kullanım geçmişi. Belgeler, mimari harita.

### S5 ayrıntısı (TL onayı 2026-11-09: bağlı kaynak yok, konuşmacı ayrımı yok, saklama 90 gün)

Adım başı commit:
1. ADR-088 eki (S5), bu plan, inference `ChatGateway` (LiteLLM, JSON şeması).
2. Tablolar (göç 0088): `voice_batches` (ad, kanal api · portal, durum queued · waiting_window · running · done ·
   failed · canceled, gece işareti, kurumun soruları, şifreli anahtar, sayaçlar), `voice_batch_items` (dosya adı, süre,
   durum, hata kodu, transkript nesne anahtarı, analiz: özet, duygu, konular, cevaplar). Kısıtlar
   `voice_batch_files_max` (50), `voice_batch_concurrency` (global, 1), `voice_batches_per_tenant` (açık iş, 5),
   `voice_batch_retention_days` (90), `voice_batch_window_start` / `_end` (22 / 6). `BatchService` (oluştur, liste,
   ayrıntı, iptal, sil, sonuçlar), iş akışı (kayıt kayıt: yazıya dök → kaydet → analiz → kaydet; kurtarmada biten
   kayıt atlanır), `voice-worker` süreci, compose, nesne deposu kullanıcısı ve politikası, saklama işi.
3. Uçlar: `/v1/audio/batches` (voice-service; çok parçalı dosyalar, durum, sonuçlar JSON / CSV, iptal, sil) ve portal
   `/api/voice/batches` (okuma üye, oluşturma üye — kendi adına anahtar, silme oluşturan ya da yönetici);
   `CallKeys.batch_key`.
4. Ekran Ses › Toplu (yükleme, sorular, gece işareti, iş listesi ve ilerleme, kayıt başına transkript + analiz, duygu /
   konu süzgeci, CSV), belgeler, mimari harita.

### S6 ayrıntısı (TL onayı 2026-11-09: Pipecat + Silero + client-js + DPDFNet; içerik saklanmaz; ilk sürüm portal)

Adım başı commit:
1. ADR-089, anayasa §8 satırları, bu plan.
2. Asistanda "Ses kanalı": ses (hazır / tasarlanmış / klon), karşılama cümlesi, araya girme açık / kapalı, sessizlik
   süresi, en uzun görüşme, insana aktarma cümlesi; sihirbaz adımı; harness'ta ses kanalı (yazma araçları kapalı,
   konuşma dili kuralı).
3. `voice-agent` ayrı ince servis (ADR-089 eki; kendi `uv.lock`'u, Pipecat `protobuf<7`): Pipecat hattı (FastAPI
   WebSocket + protobuf, Silero VAD, `SegmentedSTTService` → voice-service `/v1/audio/transcriptions`, harness'ı
   akışlı çağıran LLM işlemcisi, `TTSService` → `/v1/audio/speech`), DPDFNet filtre yuvası (sherpa-onnx, varsayılan
   kapalı), oturum bileti (portal → Redis, 60 sn, tek kullanım), göç 0091 `voice_calls` (üst veri, voice-service iç
   ucu), kısıtlar (`voice_calls_concurrent_per_tenant` 3, `voice_call_max_minutes` 10, süreç eşzamanlılığı 8),
   compose servisi, Traefik WebSocket yolu.
4. Portal "Sesli dene" (asistan sayfasında): mikrofon (yankı engelleme açık), başlat / bitir, canlı yazı (kullanıcı ve
   asistan), tur başına STT / LLM / TTS ms, araya girme göstergesi.
   Taşıyıcı (ADR-089 ek 2): `@pipecat-ai/client-js` + kendi WebSocket taşıyıcımız (Daily SDK'sız, CSP aynen).
5. Ölçüm (TL, sunucuda): gecikme bütçesi, filigranın cümle başına payı (aşarsa GPU planı), gürültülü kayıtla DPDFNet
   ölçümü (Whisper hata oranı + gecikme) → filtre varsayılanı.

Ek (TL onayı 2026-11-10): sesli konuşma Playground ve Sohbet'te de (ses kanalı açık, yayındaki asistanda yazı
kutusunda mikrofon; sesli görüşme sohbete yazılmaz), konuşurken küre animasyonu (ses seviyesine göre; azaltılmış
harekette durur). Ortak bileşen `components/shared/voice-call/`. Harness: art arda gelen kullanıcı iletileri tek soru
(`current_question`; sesli görüşmede duraklayıp sürdürülen söz).

### S6b — Sesli görüşme analitiği (TL onayı 2026-11-10; ADR-089 ek 3)
Metin her görüşmede saklanır (denetim izi), ses saklanmaz; saklama `voice_call_retention_days` 30 (operatör kuruma özel
değiştirir). Ekran Analitik › Sesli görüşmeler (yönetici). Adım başı commit:
1. ADR-089 ek 3, bu plan.
2. Göç 0092 (`voice_call_turns`, `voice_calls`'a konuşma ölçüleri, analiz, kalite puanı, şifreli anahtar), voice
   modülü (kayıt, transkript, saklama işi), kısıtlar (`voice_call_retention_days` 30, `voice_call_turns_max` 400,
   `voice_call_transcript_chars` 100000, `voice_call_analysis` 1).
3. voice-agent: turlar ve konuşma ölçüleri (Pipecat olayları ve gözlemcileri), görüşme sonunda gönderme.
4. Kalite kontrol listesi (ses kanalı ayarı, sihirbaz) ve görüşme analizi (voice-worker `voice-call` kuyruğu).
5. Portal API: `GET /voice/calls` (liste), `/voice/calls/{id}` (transkript + analiz; denetim kaydı),
   `/voice/calls/summary` (çağrı adedi, ortalama süre, ortalama tur, hata oranı ve kırılımı, gecikmeler, araya girme,
   konuşma / sessizlik, günlük seri, duygu, konular, madde uyumu).
6. Ön yüz: Analitik › Sesli görüşmeler (özet, eğilim, tablo, ayrıntı: Sanal temsilci / Kullanıcı balonları, analiz,
   kontrol listesi), analitik kartları, sesli görünüm notu.
7. Belgeler: docs/02, 03, 10, 11, mimari harita + artifact.
Kapsam dışı: ses kaydı, yüklenen kayıtlarda konuşmacı ayrımı, telefon (S7), konu kümeleme.

Bilinçli sınırlar: yalnızca portal / tarayıcı (telefon S7, genel API WebSocket'i sonra); görüşmede yazma işlemi yok;
konuşmacı ayrımı yok.

**Hazır sesler (TL onayı 2026-11-09):** VoxCPM2'de adı konmuş hazır ses yok. Hazır ses = katalogda örnek kayıt
(`catalog/voices/samples/<ad>.wav`) + YAML (`sample`, `engine_voice: hp-<ad>`, `gender: kadin | erkek`); örnek ilk
kullanımda modelin ses kayıt defterine yüklenir (kurum sesleriyle aynı yol), her istekte aynı ses. Kayıt defteri
olmayan kurulumda (yerel) listelenmez. Örnek üretimi (sunucuda, TL):
1. Ses tasarımı denemesi: metnin başına parantez içinde tarif, ör. `(Genç bir kadın, sıcak ve sakin bir ses)Merhaba…`,
   `normalize: false` ile `/v1/audio/speech`; her tarif için birkaç deneme, iki farklı ses duyuluyorsa yol çalışıyor
   (parantez okunuyorsa tarif modele ulaşmıyor — seçenekler TL'ye, yama yok). Türkçe tarif işe yaramazsa İngilizce
   tarif, okunan metin Türkçe.
2. En iyi deneme 10–20 sn, temiz, tek kanal WAV olarak `samples/<ad>.wav`; YAML dosyası; commit → güncelleme.
Betik: `infra/scripts/hazir-sesler.py uret` (her ses için denemeler, Hisar'ın ses API'sinden) → dinle →
`hazir-sesler.py sec ebru=2 emre=1 …` (WAV + YAML kataloğa) → commit → güncelleme. Sesler: Ebru, Duru, Zeynep (kadın);
Emre, Mert, Can (erkek).

Sıra: S1 → S8 tablo sırasıyla (S8, S5'ten sonra). Demo önceliği ses ajanıysa S3'ten sonra S6'ya geçilebilir.

Aday hazır çözümler (aşamasında lisans ve olgunluk doğrulanarak TL'ye): filigran AudioSeal (MIT), konuşmacı ayrımı
pyannote (model erişimi kayıtlı; gerekirse S2 sonrası), Türkçe sayı okuma `num2words` (LGPL, kütüphane), ses oturumu
Pipecat (BSD-2), santral Asterisk (GPLv2, ayrı süreç).

## 0. aşama ölçümü (2026-11-06, GPU sunucusu, paylaşımlı kip)

- TTS VoxCPM2 (pay 0,11): TTFA p50 / p95 tek 179 / 202 ms, eşzamanlı 4 206 / 338 ms, 8 348 / 594 ms; RTF p95 4'te
  0,19, 8'de 0,26. TL dinleme: "sesler düzgün", sayı / kısaltma okunuşu doğru. Eşik geçti.
- STT Whisper large-v3-turbo (pay 0,03; girdi TTS çıktısı): WER 48 kHz 0,141, telefon 8 kHz 0,149; rakam ↔ yazı
  farkı hariç 0,107 / 0,114, tek uydurma ("Altyazı M.K.") hariç 0,076 / 0,083. Hatalar kısaltma ve sayıda (KVKK,
  SGK, VPN, IP); TL kararı turbo ile devam, kısaltmalar S3 sözlüğüyle (ipucu metni) iyileştirilir.

## Eski katmanlar (0. aşama taslağı; yerini yukarıdaki mimari aldı)

| Katman | Ne | Nerede |
|---|---|---|
| 1. Model | STT: Whisper large-v3-turbo (vLLM). TTS: VoxCPM2 (vLLM-Omni). | GPU sunucusu, `infra/models.toml` rolleri `stt`, `tts` |
| 2. Speech-as-a-Service | OpenAI uyumlu `/v1/audio/transcriptions`, `/v1/audio/speech`; kurum anahtarı, kısıt, ölçüm | LiteLLM üzerinden inference; kullanım `usage.recorded` |
| 3. Ses oturumu | Gerçek zamanlı akış: VAD, söz kesme, STT → asistan → TTS | yeni `voice` modülü (anayasa §2), Pipecat |
| 4. Telefon | Asterisk dijital santral; müşteri SIP trunk'ı, DID → asistan eşlemesi | ayrı servis, ARI denetim + medya WebSocket / AudioSocket |

Model adı kodda geçmez (değişmez: model rolü); asistan yalnızca harness'ın bugünkü koşu yolundan çalışır, ses yalnızca
giriş/çıkış kanalıdır (ADR-086 deseni: kanal tetikler, koşu tek runner'da).

## Model seçimi ve lisans

| Bileşen | Seçim | Lisans | Not |
|---|---|---|---|
| STT | Whisper large-v3-turbo | MIT | vLLM'de yerleşik; Türkçe iyi, telefon 8 kHz ölçülecek |
| TTS | VoxCPM2 (2B, 48 kHz) | Apache-2.0 | Türkçe resmî destekli; ~5 GiB ağırlık; vLLM-Omni `--omni`, akışlı ham PCM |
| TTS yedek | Chatterbox Multilingual | MIT | filigran ekler; VoxCPM2 Türkçe eşiği geçmezse |
| Türkçe ince ayar (ops.) | Ahenk LoRA | CC BY 4.0 | atıf zorunlu; yalnızca gerekirse |
| Elenen | XTTS-v2, MMS-TTS, Fish Speech | ticari olmayan | hizmet olarak sunulamaz |
| Ses oturumu | Pipecat | BSD-2 | çerçeve; kendi akış kodumuzu yazmayız (§6) |
| Santral | Asterisk | GPLv2 | ayrı süreç / konteyner, bağlanmayız (ARI, ağ üzerinden) — kod lisansımıza bulaşmaz |

`pipecat-asterisk` topluluk paketinin lisansı belirsiz: kullanılmaz; Asterisk bağlantısı Pipecat'in WebSocket
taşıyıcısı + Asterisk'in yerleşik `chan_websocket` / AudioSocket'iyle.

## Güvenlik ve uyum

- Ses verisi içerik sayılır: loglanmaz; kayıt varsayılan kapalı, açılırsa kurumun nesne deposunda ve saklama süresiyle.
- Ses klonlama yalnızca yazılı rıza kaydıyla (KVKK, biyometrik veri) — 4. aşamaya kadar kapalı.
- SIP yalnızca müşteri IP izin listesi + TLS/SRTP; Asterisk yönetim arayüzü (ARI) dışa kapalı.
- Kısıtlar `limits.toml`'dan (değişmez: kısıtlar yapılandırmadan).

## GPU

Bugün paylar toplamı 0,91 (strong 0,66 …); serbest ~12,7 GB. Whisper turbo ~3 GB, VoxCPM2 ~5 GB ağırlık + önbellek.
Paylaşımlı çalışma sığar ama eşzamanlılık sınırlı; telefon trafiği için **ikinci GPU** büyük olasılıkla gerekir.
Kesin pay 0. aşama bellek ölçümünden.

## Kabul eşikleri (0. aşama)

STT WER 48 kHz ≤ 0,10, telefon 8 kHz ≤ 0,15 · TTS TTFA p95 ≤ 500 ms ve RTF p95 < 0,5 (eşzamanlı 4) · dinleme
ortalaması ≥ 4/5. Geçmezse: TTS için Chatterbox ölçülür; STT telefonda geçmezse 8 kHz ince ayar / large-v3 ölçülür.

## ADR-088 taslağı (0. aşama sonucu ile kesinleşir)

**Başlık:** Ses hizmetleri: Whisper + VoxCPM2 (vLLM / vLLM-Omni), Pipecat, Asterisk.

**Bağlam:** STT/TTS hizmet olarak, sesli asistan, telefon santrali istendi; veri binadan çıkmamalı.

**Karar:**
- Modeller kendi GPU'muzda, inference rolleri `stt` / `tts`, LiteLLM arkasında.
- §8'e: vLLM-Omni (platform / altyapı, TTS sunumu), Pipecat (çerçeve, ses oturumu), Asterisk (platform, santral).
- Yeni modül `voice`: ses oturumu ve telefon eşlemesi tabloları onun; harness'ı contract'ından çağırır.

**Reddedilenler:** bulut STT/TTS (veri çıkar) · XTTS / Fish (lisans) · kendi akış döngümüz (§6, Pipecat var) ·
FreeSWITCH (Asterisk'in ARI + WebSocket medyası yeterli, ekipte bilinirlik).

**Sonuçlar:** ikinci GPU ihtiyacı; Asterisk işletme yükü (SIP güvenliği); telefonda yazma aracı yok.

**Ölçüm:** `evals/voice/out/*_report.md` (kip, tarih, GPU payı) buraya eklenir.
