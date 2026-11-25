"""Yüklenen avatarın normalleştirilmesi (ADR-039; SON P3 `ImageOps.fit`): kare, WebP, ortadan kırpılmış, meta verisiz."""
import io

import pytest
from PIL import Image

from modules.studio.adapters.avatar_image import normalize_avatar
from modules.studio.contract.avatar import MAX_ASPECT, OUTPUT_SIDE

BAND = 20                                   # kırpılması gereken kenar şeridi (her iki yanda)
CENTER, LEFT, RIGHT = (0, 0, 255), (255, 0, 0), (0, 255, 0)


def _banded(*, wide: bool) -> bytes:
    """Ortası mavi kare; iki yanında farklı renkte şerit (geniş görselde sol / sağ, uzun görselde üst / alt)."""
    long_side = OUTPUT_SIDE + 2 * BAND
    assert long_side / OUTPUT_SIDE <= MAX_ASPECT
    size = (long_side, OUTPUT_SIDE) if wide else (OUTPUT_SIDE, long_side)
    img = Image.new("RGB", size, CENTER)
    first = (0, 0, BAND, OUTPUT_SIDE) if wide else (0, 0, OUTPUT_SIDE, BAND)
    last = (long_side - BAND, 0, long_side, OUTPUT_SIDE) if wide else (0, long_side - BAND, OUTPUT_SIDE, long_side)
    img.paste(LEFT, first)
    img.paste(RIGHT, last)
    exif = Image.Exif()
    exif[0x010E] = "kamera açıklaması"      # ImageDescription: çıktıya taşınmamalı
    out = io.BytesIO()
    img.save(out, "PNG", exif=exif)
    return out.getvalue()


def _close(pixel: tuple[int, ...], color: tuple[int, int, int]) -> bool:
    return all(abs(a - b) <= 40 for a, b in zip(pixel[:3], color, strict=True))


@pytest.mark.parametrize("wide", [True, False])
def test_upload_is_center_cropped_square_webp_without_metadata(wide):
    source = _banded(wide=wide)
    assert Image.open(io.BytesIO(source)).getexif()           # örnek gerçekten meta veri taşıyor

    webp, digest = normalize_avatar(source)

    with Image.open(io.BytesIO(webp)) as out:
        assert (out.format, out.size) == ("WEBP", (OUTPUT_SIDE, OUTPUT_SIDE))
        assert not out.getexif() and "exif" not in out.info and "icc_profile" not in out.info
        pixels = out.convert("RGB")
        last = OUTPUT_SIDE - 1
        corners = [(0, 0), (last, 0), (0, last), (last, last), (0, last // 2), (last, last // 2), (last // 2, 0)]
        assert all(_close(pixels.getpixel(xy), CENTER) for xy in corners)      # iki yan şerit de kırpıldı
    assert len(digest) == 64
