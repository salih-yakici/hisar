"""Şablon logosu (SM adım 6; security koşul 8): yalnızca PNG / JPEG, güvenli açıcıdan (piksel tavanı, bomba) geçer,
meta verisiz PNG'ye yeniden kodlanır; SVG / GIF / WebP red."""
import io

import pytest
from PIL import Image

from hisar_core.errors import AppError
from hisar_core.images import MAX_PIXELS
from modules.docgen.adapters.pillow_logo import MAX_SIDE, clean_logo


def image(fmt: str, size=(40, 20), **save) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(out, fmt, **save)
    return out.getvalue()


def test_png_and_jpeg_are_reencoded_without_metadata():
    exif = Image.Exif()
    exif[0x010F] = "Kamera Uretici"                                   # Make
    jpeg = image("JPEG", exif=exif.tobytes(), icc_profile=b"\x00" * 128)
    with Image.open(io.BytesIO(jpeg)) as before:
        assert before.info.get("exif") and before.info.get("icc_profile")          # kırmızı örnek: kaynakta var
    for source in (jpeg, image("PNG", pnginfo=None)):
        out = clean_logo(source)
        with Image.open(io.BytesIO(out)) as img:
            assert img.format == "PNG" and img.size == (40, 20)
            assert not {"exif", "icc_profile", "dpi"} & set(img.info)
        assert b"Kamera" not in out


def test_large_logo_is_scaled_down():
    with Image.open(io.BytesIO(clean_logo(image("PNG", size=(3000, 1000))))) as img:
        assert max(img.size) == MAX_SIDE


@pytest.mark.parametrize("data", [
    b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
    image("GIF"), image("WEBP"), image("BMP"), b"", b"rastgele",
])
def test_other_formats_are_rejected(data):
    with pytest.raises(AppError) as caught:
        clean_logo(data)
    assert caught.value.code == "logo_invalid"


def test_decompression_bomb_is_rejected():
    """Başlıkta dev boyut bildiren PNG: piksel tavanı (`MAX_PIXELS`) açmadan önce reddeder."""
    side = int(MAX_PIXELS ** 0.5) + 100
    out = io.BytesIO()
    Image.new("1", (side, side)).save(out, "PNG")
    with pytest.raises(AppError) as caught:
        clean_logo(out.getvalue())
    assert caught.value.code == "logo_invalid"
    assert Image.MAX_IMAGE_PIXELS == MAX_PIXELS
