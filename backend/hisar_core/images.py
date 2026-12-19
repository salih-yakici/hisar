"""Yüklenen görseli güvenli açma ve meta verisiz yeniden kodlama (Pillow). Kurala özgü denetim (biçim, boyut, kırpma)
ve hata kodu çağıranın modülündedir; burası yalnızca okunamayan görseli `UnreadableImageError`'a çevirir.
Saf fonksiyonlar: çağıran `to_thread` ile.

`Image.MAX_IMAGE_PIXELS` Pillow'un süreç genelindeki ayarıdır; açılışta `MAX_PIXELS`'e çekilir (ADR-039'dan bu yana
aynı davranış)."""
from __future__ import annotations

import io
import warnings
from collections.abc import Generator, Sequence
from contextlib import contextmanager

from PIL import Image, UnidentifiedImageError

MAX_PIXELS = 25_000_000             # açılmadan önce: sıkıştırma bombasına karşı (≈ 5000×5000)


class UnreadableImageError(Exception):
    """Görsel okunamadı: tanınmayan biçim, bozuk veri ya da piksel tavanını aşan (bomba) görsel."""


@contextmanager
def open_image(data: bytes) -> Generator[Image.Image]:
    """Görseli piksel tavanıyla açar; bomba uyarısı hata sayılır. Gövdede Pillow'un okuma hatası da (`OSError`)
    `UnreadableImageError` olur; gövdenin kendi hataları olduğu gibi geçer."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            Image.MAX_IMAGE_PIXELS = MAX_PIXELS
            with Image.open(io.BytesIO(data)) as img:
                yield img
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError):
        raise UnreadableImageError from None


def encode_webp(image: Image.Image, max_bytes: int, qualities: Sequence[int] = (85, 70, 55)) -> bytes:
    """WebP'ye yeniden kodlar; meta veri yazılmaz (exif / icc verilmez). Sınıra sığan ilk kalite, sığmazsa sonuncusu."""
    out = io.BytesIO()
    for quality in qualities:
        out.seek(0)
        out.truncate()
        image.save(out, "WEBP", quality=quality, method=4)
        if out.tell() <= max_bytes:
            break
    return out.getvalue()
