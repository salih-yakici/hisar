"""Yüklenen asistan avatarını doğrula ve normalleştir (ADR-039): PNG / JPEG / WebP, en az 256 kenar, kareye yakın;
ortadan kare kırpılır, 256×256 WebP'ye yeniden kodlanır — EXIF ve bütün meta veri atılır, çok kareli (animasyon)
görselde yalnızca ilk kare. SVG / GIF kabul edilmez (betik ve animasyon). Saf fonksiyon: çağıran `to_thread` ile."""
from __future__ import annotations

import hashlib
import io
import warnings

from PIL import Image, UnidentifiedImageError

from hisar_core.errors import AppError
from modules.studio.contract.avatar import FORMATS, MAX_ASPECT, MIN_SIDE, OUTPUT_SIDE, STORED_MAX_BYTES

_MAX_PIXELS = 25_000_000            # açılmadan önce: sıkıştırma bombasına karşı (≈ 5000×5000)


def normalize_avatar(data: bytes) -> tuple[bytes, str]:
    """(webp baytları, sha256). Kurala uymazsa AppError(avatar_invalid, 422)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            Image.MAX_IMAGE_PIXELS = _MAX_PIXELS
            with Image.open(io.BytesIO(data)) as img:
                if img.format not in FORMATS:
                    raise AppError("avatar_invalid", 422, "Yalnızca PNG, JPEG ya da WebP görsel yüklenebilir")
                width, height = img.size
                if min(width, height) < MIN_SIDE:
                    raise AppError("avatar_invalid", 422, f"Görsel en az {MIN_SIDE}×{MIN_SIDE} piksel olmalı")
                if max(width, height) / min(width, height) > MAX_ASPECT:
                    raise AppError("avatar_invalid", 422, "Görsel kareye yakın olmalı (en / boy en çok 1,25)")
                img.seek(0)
                frame = img.convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError):
        raise AppError("avatar_invalid", 422, "Görsel okunamadı; PNG, JPEG ya da WebP yükle") from None
    side = min(frame.size)
    left, top = (frame.width - side) // 2, (frame.height - side) // 2
    square = frame.crop((left, top, left + side, top + side)).resize((OUTPUT_SIDE, OUTPUT_SIDE),
                                                                     Image.Resampling.LANCZOS)
    out = io.BytesIO()
    for quality in (85, 70, 55):
        out.seek(0)
        out.truncate()
        square.save(out, "WEBP", quality=quality, method=4)      # meta veri yazılmaz (exif / icc verilmedi)
        if out.tell() <= STORED_MAX_BYTES:
            break
    webp = out.getvalue()
    return webp, hashlib.sha256(webp).hexdigest()
