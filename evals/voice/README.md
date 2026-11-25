# Ses ölçümü (docs/planlar/SES.md, ADR-088)

STT (`stt` rolü, Whisper large-v3-turbo) ve TTS (`tts` rolü, VoxCPM2, vLLM-Omni) modellerinin Türkçe kalitesi,
gecikmesi ve eşzamanlılığı **GPU sunucusunda**, üretim servislerine doğrudan (LiteLLM'siz) ölçülür. Modeller
`infra/models.toml`'dan `make gpu-up` ile açılır (0. aşamanın geçici `compose.voice-poc.yml` düzeneği kalktı).
Betikler yalnızca standart kütüphane (Python ≥ 3.10); ortak `evals/voice_audio.py` `PYTHONPATH=..` ile bulunur.
Model değişince aynı set yeniden koşulur.

## 0. Kodu getir (GPU sunucusu; seyrek klona bu klasörü ekle, docs/15 › Adım 3)

```bash
cd ~/hisar && git pull && git sparse-checkout add evals/voice
```

## 1. Ölç

`HOST_IP` `infra/.env.gpu`'dakiyle aynı; portlar models.toml'da (STT 8006, TTS 8007).

```bash
cd ~/hisar/evals/voice
PYTHONPATH=.. python3 run_tts.py --url http://$HOST_IP:8007 --model hisar-voxcpm2 --concurrency 1,4,8
PYTHONPATH=.. python3 run_stt.py --url http://$HOST_IP:8006 --model hisar-whisper-large-v3-turbo
nvidia-smi --query-gpu=memory.used,memory.total --format=csv > out-gpu.csv
```

Çıktılar `out/`: `tts/tts_report.md`, `stt/stt_report.md`, her cümlenin `.48k.wav` ve telefon benzetimli
`.8k.wav` dosyası, `tts/dinleme.csv` (puanlama tablosu). STT girdisi TTS çıktısıdır: hata kaynağını ayırmak için
**gerçek kayıt** — birkaç kişi `sentences_tr.txt` cümlelerini telefonla / bilgisayarla okusun, dosyalar
`kayitlar/05-sayi.wav` gibi (16 bit tek kanal) → `PYTHONPATH=.. python3 run_stt.py --recordings kayitlar`.

## 2. Dinle ve puanla

`out/tts/dinleme.csv`: her cümle için doğallık, telaffuz ve telefonda anlaşılırlık (1–5). En az iki kişi.

## Kabul eşikleri (ADR-088; 0. aşama sonucu SES.md'de)

| Ölçüt | Eşik |
|---|---|
| STT WER, 48 kHz | ≤ 0,10 |
| STT WER, telefon 8 kHz | ≤ 0,15 |
| TTS ilk ses (TTFA) p95, eşzamanlı 4 | ≤ 500 ms |
| TTS RTF p95, eşzamanlı 4 | < 0,5 |
| Dinleme ortalaması | ≥ 4/5 |

VoxCPM2 doğrudan ölçümde akışlıdır (SSE); API'de LiteLLM akışsız iletir (ADR-088 bilinen sınır, S6'da karar).
