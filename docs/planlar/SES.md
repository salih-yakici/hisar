# SES — Ses hizmetleri, sesli asistan ve dijital santral

TL (2026-11-06): STT ve TTS modellerini hizmet olarak sunmak; sesli asistanlar için altyapı; portal asistanlarında
istenirse sesle çalışma; Asterisk ile dijital santral, isteyen müşteri kendi santralini bağlar. TTS seçimi TL:
"VoxCPM2 … Bunu kullan bence". 0. aşama onayı: "Evet başla".

Durum: **0. aşama (ölçüm) hazır**; sonraki aşamalar ölçüm raporu ve ADR-088 kararından sonra ayrı plan onayıyla.

## Katmanlar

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

## Aşamalar

0. **Ölçüm (bu commit):** `evals/voice/` — Türkçe 30 cümlelik set, TTS gecikme / eşzamanlılık / dinleme, STT WER
   (48 kHz, telefon benzetimi, gerçek kayıt), GPU belleği. TL GPU sunucusunda koşar (`evals/voice/README.md`).
1. **Speech-as-a-Service:** `models.toml` `stt` / `tts` rolleri, `compose.gpu.yml` servisleri, LiteLLM yolları, kurum
   kısıtları (`stt_minutes_per_month`, `tts_chars_per_month`, eşzamanlı akış), API anahtarı kapsamı, portal kullanım
   kartı, docs/03.
2. **Portal sesi:** Playground ve sohbet ekranında mikrofon (bas-konuş, sonra sürekli), cevap seslendirme; asistan
   ayarında "Sesle çalışır" ve ses seçimi. WebRTC yerine ilk sürümde WebSocket.
3. **Telefon:** Asterisk servisi (compose, ayrı profil), müşteri SIP trunk tanımı (operatör onaylı), DID → asistan,
   çağrı kaydı yok (varsayılan), çağrı özeti sohbet olarak. Telefonda yazma araçları **yok** (onay kartı gösterilemez);
   aktarım ve "insana bağla" var.
4. **Genişleme:** dış aramalı kampanya, ses klonlama (izinli, kurum başına), çoklu dil.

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
