"""Şablon logosu (SM, security koşul 8): yalnızca `hisar_core.images`'ın güvenli açıcısından geçer (piksel tavanı,
bomba uyarısı hata), yalnızca PNG / JPEG (SVG, GIF, WebP red), uzun kenarı `MAX_SIDE`'a küçültülür ve meta verisiz
PNG'ye yeniden kodlanır (EXIF, ICC, metin parçaları atılır; çok kareli görselde ilk kare). Yüklemede ve çizimde
aynı yol: saklanan logo da çizimden önce yeniden açılır. Saf: çağıran `to_thread` ile."""
from __future__ import annotations

import io

from PIL import Image

from hisar_core.errors import AppError
from hisar_core.images import UnreadableImageError, open_image

FORMATS = frozenset({"PNG", "JPEG"})
MAX_SIDE = 1024
INVALID = ("logo_invalid", 422, "Logo okunamadı; PNG ya da JPEG yükleyin")


def clean_logo(data: bytes) -> bytes:
    try:
        with open_image(data) as img:
            if img.format not in FORMATS:
                raise AppError("logo_invalid", 422, "Logo yalnızca PNG ya da JPEG olabilir")
            img.seek(0)
            frame = img.convert("RGBA")
    except UnreadableImageError:
        raise AppError(*INVALID) from None
    frame.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    clean = Image.new("RGBA", frame.size)          # yeni görüntü: kaynağın `info`'su (exif, icc, metin) taşınmaz
    clean.paste(frame)
    out = io.BytesIO()
    clean.save(out, "PNG", optimize=True)
    return out.getvalue()


class PillowLogoCleaner:
    def clean(self, data: bytes) -> bytes:
        return clean_logo(data)
