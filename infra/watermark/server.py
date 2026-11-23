"""Filigran servisi (SES S4b, ADR-088 eki): AudioSeal (MIT) ile sese iz gömer ve izi okur. Yalnızca iç ağda
(voice-service, portal-api), servis belirteciyle (SG F0.4); veri tutmaz, içerik loglanmaz. Mantık backend'de
(`Watermarker` portu): kimin kodu, kayıt, hata eşlemesi orada. Burada yalnızca ses işleme.

AudioSeal 16 kHz'te eğitildi (0.2 sürümünden beri içeride yeniden örneklemiyor): iz 16 kHz'e indirilmiş seste
üretilir, özgün örnekleme hızına çıkarılıp sese eklenir; okumada ses 16 kHz'e indirilir."""
from __future__ import annotations

import hmac
import io
import os
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from audioseal import AudioSeal
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from scipy.signal import resample_poly

MODEL_RATE = 16_000
MIN_TOKEN_CHARS = 32           # servis belirteci (secrets.token_urlsafe)
BIT_THRESHOLD = 0.5            # dedektör çıktısı: olasılık / bit eşiği
NBITS = 16
MAX_BYTES = int(os.environ.get("WATERMARK_MAX_BYTES", str(64 * 1024 * 1024)))
WEIGHTS = os.environ.get("WATERMARK_WEIGHTS", "/app/weights")
# yanıt biçimi → (soundfile biçimi, alt tür, içerik türü); pcm: başlıksız 16 bit little-endian
FORMATS = {
    "wav": ("WAV", "PCM_16", "audio/wav"),
    "flac": ("FLAC", "PCM_16", "audio/flac"),
    "mp3": ("MP3", "MPEG_LAYER_III", "audio/mpeg"),
    "opus": ("OGG", "OPUS", "audio/ogg"),
    "pcm": ("RAW", "PCM_16", "audio/pcm"),
}
OPUS_RATES = (8_000, 12_000, 16_000, 24_000, 48_000)

torch.set_num_threads(int(os.environ.get("WATERMARK_THREADS", "2")))
_generator = AudioSeal.load_generator(f"{WEIGHTS}/generator_base.pth", nbits=NBITS).eval()
_detector = AudioSeal.load_detector(f"{WEIGHTS}/detector_base.pth", nbits=NBITS).eval()

app = FastAPI(title="Hisar watermark", docs_url=None, redoc_url=None, openapi_url=None)


def _secret(name: str) -> str:
    """Kasadan (DZ3 C8): kasa okuyucu yan konteyner tmpfs'e yazar, `<AD>_FILE` açılışta okunur (dosya yoksa servis
    başlamaz, konteyner yeniden başlar); `_FILE` yoksa ortam değişkeni (yerel deneme)."""
    if path := os.environ.get(f"{name}_FILE"):
        return Path(path).read_text(encoding="utf-8").strip()
    return os.environ.get(name, "")


# Servis belirteçleri (SG F0.4, F1.4): çağıran başına — voice-service ve portal-api; tanımsızsa servis başlamaz
TOKENS = {name: _secret(f"WATERMARK_TOKEN_{name.upper()}") for name in ("portal", "voice")}
if any(len(t) < MIN_TOKEN_CHARS for t in TOKENS.values()):
    raise RuntimeError("WATERMARK_TOKEN_PORTAL / WATERMARK_TOKEN_VOICE tanımlı değil ya da kısa (make bao-import)")


@app.middleware("http")
async def require_service_token(request: Request, call_next):
    given = request.headers.get("x-hisar-service-token", "").encode()
    ok = [hmac.compare_digest(given, t.encode()) for t in TOKENS.values()]      # hepsi denenir (sabit süre)
    if request.url.path != "/health" and not any(ok):
        return JSONResponse({"detail": "not_authenticated"}, status_code=401)
    return await call_next(request)


def _resample(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst:
        return x
    g = gcd(src, dst)
    return resample_poly(x, dst // g, src // g).astype(np.float32)


def _read(body: bytes, input_rate: int | None = None) -> tuple[np.ndarray, int]:
    """WAV / FLAC / MP3 / OGG; `input_rate` verilirse gövde başlıksız 16 bit little-endian tek kanal PCM (akışlı TTS
    parçası, ADR-089 ek 4)."""
    if not body:
        raise HTTPException(422, "empty_audio")
    if len(body) > MAX_BYTES:
        raise HTTPException(413, "audio_too_large")
    if input_rate is not None:
        if len(body) % 2:
            raise HTTPException(422, "unreadable_audio")
        return np.frombuffer(body, dtype="<i2").astype(np.float32) / 32768.0, input_rate
    try:
        data, rate = sf.read(io.BytesIO(body), dtype="float32", always_2d=True)
    except (sf.LibsndfileError, RuntimeError, TypeError):
        raise HTTPException(422, "unreadable_audio") from None
    if data.shape[0] == 0:
        raise HTTPException(422, "empty_audio")
    return data.mean(axis=1), int(rate)          # tek kanal (TTS zaten tek kanal)


def _bits(message: int) -> torch.Tensor:
    return torch.tensor([(message >> (NBITS - 1 - i)) & 1 for i in range(NBITS)], dtype=torch.int64)


def _duration_ms(samples: int, rate: int) -> str:
    return str(round(samples * 1000 / rate))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/embed")
async def embed(request: Request, message: int = Query(ge=0, lt=2**NBITS),
                format: str = Query("wav", pattern="^(wav|flac|mp3|opus|pcm)$"),
                input_rate: int | None = Query(None, ge=8_000, le=96_000)) -> Response:
    """Gövde: ses (WAV) ya da `input_rate` ile ham PCM parçası. Yanıt: izli ses istenen biçimde; X-Audio-Duration-Ms
    süre. Parça başına iz: akışta her parça kendi başına izlenir, doğrulama bütün kayıtta çalışır."""
    x, rate = _read(await request.body(), input_rate)
    if format == "opus" and rate not in OPUS_RATES:
        raise HTTPException(422, "unsupported_rate")
    with torch.inference_mode():
        low = torch.from_numpy(_resample(x, rate, MODEL_RATE)).view(1, 1, -1)
        wm = _generator.get_watermark(low, message=_bits(message)).view(-1).numpy()
    wm = _resample(wm, MODEL_RATE, rate)
    wm = np.pad(wm, (0, max(0, x.size - wm.size)))[: x.size]
    out = np.clip(x + wm, -1.0, 1.0)
    kind, subtype, media = FORMATS[format]
    buf = io.BytesIO()
    sf.write(buf, out, rate, format=kind, subtype=subtype)
    return Response(buf.getvalue(), media_type=media,
                    headers={"X-Audio-Duration-Ms": _duration_ms(x.size, rate)})


@app.post("/detect")
async def detect(request: Request) -> dict[str, float | int]:
    """Gövde: ses (WAV, FLAC, MP3, OGG). Yanıt: iz olasılığı (karelerin izli payı), çözülen 16 bit, süre."""
    x, rate = _read(await request.body())
    with torch.inference_mode():
        low = torch.from_numpy(_resample(x, rate, MODEL_RATE)).view(1, 1, -1)
        result, bits = _detector(low)                 # detect_watermark 0.2.0'da kullanılamıyor (bağlam yöneticisi)
    probability = float((result[:, 1, :] > BIT_THRESHOLD).float().mean())
    value = 0
    for bit in (bits.view(-1) > BIT_THRESHOLD).tolist():
        value = (value << 1) | int(bit)
    return {"probability": round(probability, 4), "message": value,
            "duration_ms": int(_duration_ms(x.size, rate))}
