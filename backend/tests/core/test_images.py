"""Güvenli görsel açma ve meta verisiz yeniden kodlama (`hisar_core.images`; SM adım 3, avatar'dan taşındı)."""
import io

import pytest
from PIL import Image

from hisar_core.images import MAX_PIXELS, UnreadableImageError, encode_webp, open_image


def _png(size: tuple[int, int], mode: str = "RGB", **params: object) -> bytes:
    out = io.BytesIO()
    Image.new(mode, size).save(out, "PNG", **params)
    return out.getvalue()


def test_opens_image_and_sets_pixel_ceiling():
    with open_image(_png((4, 3))) as img:
        assert (img.format, img.size) == ("PNG", (4, 3))
    assert Image.MAX_IMAGE_PIXELS == MAX_PIXELS


@pytest.mark.parametrize("data", [b"not an image", _png((4, 4))[:40]], ids=["unknown", "truncated"])
def test_unreadable_data_raises(data):
    with pytest.raises(UnreadableImageError), open_image(data) as img:
        img.convert("RGBA")


def test_decompression_bomb_warning_is_an_error():
    bomb = _png((MAX_PIXELS // 4000 + 1, 4000), mode="1")       # tavanın hemen üstü: Pillow yalnızca uyarır
    with pytest.raises(UnreadableImageError), open_image(bomb):
        pass


def test_body_errors_pass_through():
    with pytest.raises(ValueError, match="kural"), open_image(_png((4, 4))):
        raise ValueError("kural")


def test_encode_webp_writes_no_metadata_and_falls_back_in_quality():
    exif = Image.Exif()
    exif[0x010E] = "açıklama"
    with open_image(_png((64, 64), exif=exif)) as img:
        assert img.getexif()
        frame = img.convert("RGBA")
    webp = encode_webp(frame, max_bytes=1)                       # hiçbir kalite sığmaz: sonuncusu döner
    assert webp == encode_webp(frame, max_bytes=10**6, qualities=(55,))
    with Image.open(io.BytesIO(webp)) as out:
        assert out.format == "WEBP"
        assert not out.getexif() and "exif" not in out.info and "icc_profile" not in out.info
