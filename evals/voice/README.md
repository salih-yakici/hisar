# Ses PoC — 0. aşama ölçümü (docs/planlar/SES.md)

STT (Whisper large-v3-turbo) ve TTS (VoxCPM2, vLLM-Omni) modellerinin Türkçe kalitesi, gecikmesi, eşzamanlılığı ve
GPU belleği **GPU sunucusunda** ölçülür. Servisler geçicidir (`compose.voice-poc.yml`); karar ADR'ye girince
modeller `infra/models.toml`'a taşınır, bu düzenek kalkar. Betikler yalnızca standart kütüphane (Python ≥ 3.10).

## 0. Kodu getir (GPU sunucusu; seyrek klona bu klasörü ekle, docs/15 › Adım 3)

```bash
cd ~/hisar && git pull && git sparse-checkout add evals/voice
```

## 1. Modelleri indir (GPU sunucusu)

`make gpu-fetch`'in kurduğu araç ortamıyla (`~/.cache/hisar-hf-venv`):

```bash
~/.cache/hisar-hf-venv/bin/hf download openai/whisper-large-v3-turbo --local-dir /data/models/whisper-large-v3-turbo
~/.cache/hisar-hf-venv/bin/hf download openbmb/VoxCPM2 --local-dir /data/models/VoxCPM2
docker pull vllm/vllm-omni:v0.26.0
docker compose -f ~/hisar/evals/voice/compose.voice-poc.yml build voxcpm2   # + voxcpm model kodu (voxcpm/Dockerfile)
```

IPv6 çıkışı olmayan sunucuda `docker pull` IPv6 adresine gidip düşerse: kayıt adlarının IPv4 adresini geçici
olarak `/etc/hosts`'a yaz (`# hisar-gecici` işaretiyle), çek, satırları sil.

Lisanslar: Whisper MIT, VoxCPM2 Apache-2.0 (ticari kullanım ve hizmet olarak sunma serbest).

## 2. Ölçüm kipi seç

**A. Paylaşımlı (üretim açıkken):** üretim modelleri ~108 GB kullanıyor (ana model 0,56, koruma 0,15); PoC %3 + %11 ile sığar. İşlevi,
tek akış gecikmesini ve bellek ayak izini ölçer. Eşzamanlılık sonucu düşük çıkar (KV önbelleği küçük).

```bash
cd ~/hisar/evals/voice && docker compose -f compose.voice-poc.yml up -d
```

**B. Bakım penceresi (üretim durdurulmuş):** gerçek kapasite. Önce `cd ~/hisar/infra && make gpu-down`, sonra:

```bash
cd ~/hisar/evals/voice && VOICE_STT_MEM=0.10 VOICE_TTS_MEM=0.40 docker compose -f compose.voice-poc.yml up -d
```

Bitince PoC'u kapat ve üretimi geri aç: `docker compose -f compose.voice-poc.yml down && cd ~/hisar/infra && make gpu-up`.

Açılış ~1–2 dk (derleme). Sağlık: `curl -s 127.0.0.1:8011/health; curl -s 127.0.0.1:8012/health`.
VoxCPM2 eşzamanlılığı vLLM-Omni'nin sahne ayarında `max_num_seqs: 4` (varsayılan); yükseltmek ölçümün parçası.

## 3. Ölç

```bash
nvidia-smi --query-gpu=memory.used,memory.total --format=csv > out-gpu-oncesi.csv   # servisler açılmadan önce
python3 measure_tts.py --url http://127.0.0.1:8012 --model hisar-voxcpm2 --concurrency 1,4,8
python3 measure_stt.py --url http://127.0.0.1:8011 --model hisar-whisper
nvidia-smi --query-gpu=memory.used,memory.total --format=csv > out-gpu-sonrasi.csv
```

Çıktılar `out/`: `tts/tts_report.md`, `stt/stt_report.md`, her cümlenin `.48k.wav` ve telefon benzetimli
`.8k.wav` dosyası, `tts/dinleme.csv` (puanlama tablosu).

**Gerçek kayıt (önerilir):** birkaç kişi `sentences_tr.txt` cümlelerini telefonla / bilgisayarla okusun, dosyalar
`kayitlar/05-sayi.wav` gibi (16 bit tek kanal) adlandırılsın → `python3 measure_stt.py --recordings kayitlar`.

## 4. Dinle ve puanla

`out/tts/dinleme.csv`: her cümle için doğallık, telaffuz ve telefonda anlaşılırlık (1–5). En az iki kişi.

## 5. Sonuçları geri getir

`out/tts/tts_report.md`, `out/stt/stt_report.md`, doldurulmuş `dinleme.csv`, iki `nvidia-smi` çıktısı ve kipi (A / B)
paylaş; ADR (docs/planlar/SES.md › 0. aşama kararı) bunlarla yazılır. Ses dosyaları sunucuda kalabilir.

## Kabul eşikleri (öneri, ADR'de kesinleşir)

| Ölçüt | Eşik |
|---|---|
| STT WER, 48 kHz | ≤ 0,10 |
| STT WER, telefon 8 kHz | ≤ 0,15 |
| TTS ilk ses (TTFA) p95, eşzamanlı 4 | ≤ 500 ms |
| TTS RTF p95, eşzamanlı 4 | < 0,5 |
| Dinleme ortalaması (doğallık, telaffuz) | ≥ 4 / 5 |
