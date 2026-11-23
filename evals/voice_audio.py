"""Ses ölçümü ortak araçları (evals/voice; yalnızca standart kütüphane; GPU sunucusunda ek kurulum gerekmez).

WAV okuma / yazma, 48 kHz → 8 kHz telefon benzetimi (kaba alçak geçiren + G.711 μ-law gidiş-dönüş), Türkçe metin
normalleştirme ve kelime hata oranı (WER).
"""
from __future__ import annotations

import array
import math
import re
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE_BYTES = 2             # 16 bit PCM


def sentences(path: Path = HERE / "voice" / "sentences_tr.txt") -> list[tuple[str, str]]:
    """(kategori, cümle) listesi."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#") and "|" in line:
            category, text = line.split("|", 1)
            out.append((category.strip(), text.strip()))
    return out


def write_wav(path: Path, pcm: bytes, rate: int) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)


def read_wav(path: Path) -> tuple[bytes, int]:
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != SAMPLE_BYTES:
            raise ValueError(f"{path}: tek kanal 16 bit bekleniyor")
        return w.readframes(w.getnframes()), w.getframerate()


def duration_s(pcm: bytes, rate: int) -> float:
    return len(pcm) / 2 / rate


def _samples(pcm: bytes) -> array.array:
    a = array.array("h")
    a.frombytes(pcm)
    if sys.byteorder == "big":
        a.byteswap()
    return a


def _bytes(a: array.array) -> bytes:
    if sys.byteorder == "big":
        a = array.array("h", a)
        a.byteswap()
    return a.tobytes()


def _mulaw_roundtrip(x: int) -> int:
    """G.711 μ-law kodla ve geri çöz (telefon hattının nicemleme kaybı)."""
    mu = 255.0
    v = max(-1.0, min(1.0, x / 32768.0))
    y = math.copysign(math.log1p(mu * abs(v)) / math.log1p(mu), v)
    y = round(y * 127) / 127                                 # 8 bit
    back = math.copysign((math.pow(1 + mu, abs(y)) - 1) / mu, y)
    return max(-32768, min(32767, int(back * 32768)))


def telephone(pcm: bytes, rate: int) -> tuple[bytes, int]:
    """Telefon hattı benzetimi: 8 kHz'e indir (pencere ortalaması) + μ-law. Kesin değil; anlaşılırlık eğilimi için."""
    if rate % 8000:
        raise ValueError(f"{rate} Hz 8 kHz'in katı değil")
    step, src = rate // 8000, _samples(pcm)
    out = array.array("h", (
        _mulaw_roundtrip(sum(src[i:i + step]) // step) for i in range(0, len(src) - step + 1, step)))
    return _bytes(out), 8000


_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def normalize(text: str) -> list[str]:
    """Türkçe küçük harf (I → ı, İ → i), noktalama atılır; sayı biçimleri ölçümde ayrıca raporlanır."""
    lowered = text.replace("I", "ı").replace("İ", "i").lower()
    return _PUNCT.sub(" ", lowered).split()


def wer(reference: str, hypothesis: str) -> float:
    """Kelime hata oranı: (değiştirme + silme + ekleme) / referans kelime sayısı (Levenshtein)."""
    ref, hyp = normalize(reference), normalize(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1] / len(ref)


def percentile(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)
