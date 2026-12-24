"""Güvenli görsel açma ve meta verisiz yeniden kodlama (`hisar_core.images`; SM adım 3, avatar'dan taşındı) ve genel
temizleme (GR adım 5): biçim izin listesi, ilk kare, yön, küçültme, EXIF / konum yok, bomba, süre ve eşzamanlılık."""
import asyncio
import io
import os
import warnings

import pytest
from PIL import Image

from hisar_core.images import (
    MAX_PIXELS,
    BoundedImageCleaner,
    ImageBusyError,
    ImageRule,
    ImageTimeoutError,
    UnreadableImageError,
    clean_image,
    encode_webp,
    open_image,
)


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


def test_bomb_is_rejected_even_when_warning_filter_is_lost(monkeypatch):
    """Uyarı süzgeci süreç genelidir: başka iş parçacığı onu geri yüklerse Pillow tavanın 1–2 katında yalnızca uyarır.
    Açık boyut denetimi yine reddeder (süzgecin kaybı, `simplefilter`'ın etkisiz kalmasıyla canlandırılır)."""
    monkeypatch.setattr(warnings, "simplefilter", lambda *args, **kwargs: None)
    bomb = _png((MAX_PIXELS // 4000 + 1, 4000), mode="1")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=Image.DecompressionBombWarning)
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


# --- GR adım 5: genel temizleme (biçim izin listesi, ilk kare, yön, küçültme, meta verisiz WebP; security koşul 11) ---
RULE = ImageRule(frozenset({"PNG", "JPEG", "WEBP"}), max_side=64, max_bytes=10**6)
ORIENTATION, GPS_IFD, XMP = 0x0112, 0x8825, b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><gizli/></x:xmpmeta>'


def _save(img: Image.Image, fmt: str, **params: object) -> bytes:
    out = io.BytesIO()
    img.save(out, fmt, **params)
    return out.getvalue()


def _located_jpeg(size: tuple[int, int] = (8, 4), orientation: int = 1) -> bytes:
    """Konum (GPS IFD) ve yön etiketi taşıyan JPEG; açılınca etiketleri gerçekten taşıdığı doğrulanır."""
    exif = Image.Exif()
    exif[ORIENTATION] = orientation
    gps = exif.get_ifd(GPS_IFD)
    gps[1], gps[2] = "N", (41.0, 0.0, 0.0)
    data = _save(Image.new("RGB", size, "red"), "JPEG", exif=exif)
    with Image.open(io.BytesIO(data)) as check:
        assert check.getexif().get_ifd(GPS_IFD) and check.getexif()[ORIENTATION] == orientation
    return data


def _opened(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return img


def test_clean_writes_webp_without_exif_location_icc_or_xmp():
    src = _save(Image.new("RGB", (8, 8), "blue"), "PNG", exif=Image.Exif(), icc_profile=b"icc")
    for data in (_located_jpeg(), src, _save(Image.new("RGB", (8, 8)), "WEBP", exif=_located_exif(), xmp=XMP)):
        out = _opened(clean_image(data, RULE))
        assert out.format == "WEBP"
        assert not out.getexif() and not out.getexif().get_ifd(GPS_IFD)
        assert not {"exif", "icc_profile", "xmp"} & set(out.info)


def _located_exif() -> Image.Exif:
    exif = Image.Exif()
    exif.get_ifd(GPS_IFD)[1] = "N"
    return exif


def test_clean_applies_orientation_and_shrinks_long_side():
    upright = _opened(clean_image(_located_jpeg((8, 4), orientation=6), RULE))   # 6: 90° döndür
    assert upright.size == (4, 8)
    big = _opened(clean_image(_save(Image.new("RGB", (640, 320)), "PNG"), RULE))
    assert big.size == (64, 32)                                                 # en / boy korunur
    small = _opened(clean_image(_save(Image.new("RGB", (20, 10)), "PNG"), RULE))
    assert small.size == (20, 10)                                               # büyütülmez


def test_clean_keeps_only_the_first_frame():
    frames = [Image.new("RGB", (8, 8), color) for color in ("red", "lime", "blue")]
    for fmt in ("PNG", "WEBP"):                                                 # APNG, animasyonlu WebP
        data = _save(frames[0], fmt, save_all=True, append_images=frames[1:], lossless=True)
        assert _opened(data).n_frames == 3
        out = _opened(clean_image(data, RULE))
        assert getattr(out, "n_frames", 1) == 1
        red, green, blue = out.convert("RGB").getpixel((4, 4))                  # type: ignore[misc]
        assert red > 200 and green < 60 and blue < 60, fmt


def test_clean_keeps_transparency():
    out = _opened(clean_image(_save(Image.new("RGBA", (8, 8), (0, 0, 0, 0)), "PNG"), RULE))
    assert out.mode == "RGBA"


@pytest.mark.parametrize("fmt", ["GIF", "TIFF", "BMP"])
def test_clean_rejects_formats_outside_the_allow_list(fmt):
    data = _save(Image.new("RGB", (8, 8)), fmt)
    with open_image(data) as img:                                               # izin listesi yokken açılır
        assert img.format == fmt
    with pytest.raises(UnreadableImageError):
        clean_image(data, RULE)


def test_clean_rejects_svg_and_text_with_an_image_name():
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><script>alert(1)</script></svg>'
    for data in (svg, b"<html><body>resim degil</body></html>", _save(Image.new("RGB", (8, 8)), "PNG")[:40]):
        with pytest.raises(UnreadableImageError):
            clean_image(data, RULE)


def test_clean_rejects_decompression_bomb():
    bomb = _png((MAX_PIXELS // 4000 + 1, 4000), mode="1")
    with pytest.raises(UnreadableImageError):
        clean_image(bomb, RULE)


def test_rule_formats_narrow_the_allow_list():
    jpeg_only = ImageRule(frozenset({"JPEG"}), max_side=64, max_bytes=10**6)
    assert _opened(clean_image(_located_jpeg(), jpeg_only)).format == "WEBP"
    with pytest.raises(UnreadableImageError):
        clean_image(_save(Image.new("RGB", (8, 8)), "PNG"), jpeg_only)


def _noise(side: int) -> bytes:
    """Çözmesi zaman alan (sıkışmayan) büyük PNG."""
    return _save(Image.frombytes("RGB", (side, side), os.urandom(side * side * 3)), "PNG", compress_level=1)


async def test_bounded_cleaner_cleans_in_a_thread():
    cleaner = BoundedImageCleaner(concurrency=2, timeout_s=30)
    out = _opened(await cleaner.clean(_located_jpeg(), RULE))
    assert out.format == "WEBP" and not out.getexif()
    assert cleaner.in_flight == 0
    with pytest.raises(UnreadableImageError):
        await cleaner.clean(b"resim degil", RULE)
    assert cleaner.in_flight == 0


async def test_bounded_cleaner_times_out_and_holds_the_slot_until_the_thread_ends():
    cleaner = BoundedImageCleaner(concurrency=1, timeout_s=0)
    with pytest.raises(ImageTimeoutError):
        await cleaner.clean(_noise(2000), RULE)
    assert cleaner.in_flight == 1                                    # süre aştı ama iş parçacığı sürüyor
    with pytest.raises(ImageBusyError):                              # yer boşalmadan yeni çözme yok
        await cleaner.clean(_located_jpeg(), RULE)
    for _ in range(600):
        if cleaner.in_flight == 0:
            break
        await asyncio.sleep(0.05)
    assert cleaner.in_flight == 0


async def test_bounded_cleaner_refuses_beyond_concurrency_without_waiting():
    cleaner = BoundedImageCleaner(concurrency=1, timeout_s=30)
    first = asyncio.create_task(cleaner.clean(_noise(2000), RULE))
    await asyncio.sleep(0)
    assert cleaner.in_flight == 1
    with pytest.raises(ImageBusyError):
        await cleaner.clean(_located_jpeg(), RULE)
    assert _opened(await first).size == (64, 64)
    assert cleaner.in_flight == 0
    assert _opened(await cleaner.clean(_located_jpeg(), RULE)).format == "WEBP"


@pytest.mark.parametrize("kwargs", [{"concurrency": 0, "timeout_s": 1}, {"concurrency": 1, "timeout_s": -1}])
def test_bounded_cleaner_rejects_meaningless_settings(kwargs):
    with pytest.raises(ValueError):
        BoundedImageCleaner(**kwargs)
