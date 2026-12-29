"""Yüklenen görseli güvenli açma ve meta verisiz yeniden kodlama (Pillow). Kurala özgü denetim (biçim, boyut, kırpma)
ve hata kodu çağıranın modülündedir; burası yalnızca okunamayan görseli `UnreadableImageError`'a çevirir.
Saf fonksiyonlar: çağıran `to_thread` ile; süre ve eşzamanlılık sınırıyla `BoundedImageCleaner`.

`Image.MAX_IMAGE_PIXELS` Pillow'un süreç genelindeki ayarıdır; açılışta `MAX_PIXELS`'e çekilir (ADR-039'dan bu yana
aynı davranış)."""
from __future__ import annotations

import asyncio
import io
import warnings
from collections.abc import Collection, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 25_000_000             # açılmadan önce: sıkıştırma bombasına karşı (≈ 5000×5000)

STORED_IMAGE_MAX_BYTES = 65_536     # tabloda saklanan küçük görsel (avatar, kurum logosu; sütunların CHECK'i)


class UnreadableImageError(Exception):
    """Görsel okunamadı: tanınmayan ya da izin listesinde olmayan biçim, bozuk veri ya da piksel tavanını aşan (bomba)
    görsel."""


class ImageBusyError(Exception):
    """Süreçteki eşzamanlı çözme sınırı dolu; çağıran 503 / 429'a çevirir (yeniden denenebilir)."""


class ImageTimeoutError(Exception):
    """Temizleme süre sınırını aştı."""


@contextmanager
def open_image(data: bytes, formats: Collection[str] | None = None) -> Generator[Image.Image]:
    """Görseli piksel tavanıyla açar: başlıktaki boyut `MAX_PIXELS`'i aşarsa açılmaz (bomba). Kural açılıştan sonraki
    açık boyut denetimidir; uyarı süzgeci süreç genelidir ve iş parçacıkları arasında güvenli değildir, yalnızca
    Pillow'un uyarısını susturur (`BoundedImageCleaner` çözmeyi iş parçacığında koşar). `formats` (Pillow biçim
    adları, ör. "PNG") verilirse Pillow yalnızca bu eklentileri dener: listede olmayan biçim (GIF, TIFF …) tanınmayan
    veriyle aynı hatadır. Gövdede Pillow'un okuma hatası da (`OSError`) `UnreadableImageError` olur; gövdenin kendi
    hataları olduğu gibi geçer."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            Image.MAX_IMAGE_PIXELS = MAX_PIXELS
            with Image.open(io.BytesIO(data), formats=None if formats is None else tuple(formats)) as img:
                if img.width * img.height > MAX_PIXELS:
                    raise UnreadableImageError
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


@dataclass(frozen=True)
class ImageRule:
    """Çağıranın temizleme kuralı: izinli Pillow biçimleri, uzun kenar (piksel) ve çıktı bayt hedefi."""
    formats: frozenset[str]
    max_side: int
    max_bytes: int


def clean_image(data: bytes, rule: ImageRule) -> bytes:
    """Genel temizleme: yalnızca kuralın biçimleriyle açar (piksel tavanı, bomba), ilk kareyi alır, EXIF yönünü
    uygular, uzun kenarı `max_side`'a küçültür ve meta verisiz WebP'ye yeniden kodlar (EXIF, konum, ICC, XMP
    yazılmaz). Okunamazsa `UnreadableImageError`."""
    with open_image(data, rule.formats) as img:
        img.seek(0)                                     # çok kareli görselde yalnızca ilk kare
        upright = ImageOps.exif_transpose(img)          # yön etiketi piksele işlenir (kopya)
        mode = "RGBA" if "A" in upright.getbands() or "transparency" in upright.info else "RGB"
        frame = upright.convert(mode)
    frame.thumbnail((rule.max_side, rule.max_side), Image.Resampling.LANCZOS)
    return encode_webp(frame, rule.max_bytes)


class BoundedImageCleaner:
    """Süreç başına tek örnek: `clean_image`'ı iş parçacığında, eşzamanlı çözme sınırı ve süre sınırıyla koşar. Sınır
    doluysa beklemez (`ImageBusyError`); süre aşılınca `ImageTimeoutError` döner, ama iş parçacığı bitene dek yeri
    tutulur (aşan iş yeni çözmeye yer açmaz). Değerler çağıranın yapılandırmasından."""

    def __init__(self, *, concurrency: int, timeout_s: float) -> None:
        if concurrency < 1 or timeout_s < 0:
            raise ValueError("eşzamanlılık en az 1, süre negatif olamaz")
        self._limit, self._timeout, self._in_flight = concurrency, timeout_s, 0

    @property
    def in_flight(self) -> int:
        """Süren (süresi aşılmış olanlar dahil) çözme sayısı."""
        return self._in_flight

    async def clean(self, data: bytes, rule: ImageRule) -> bytes:
        if self._in_flight >= self._limit:
            raise ImageBusyError
        self._in_flight += 1
        work = asyncio.get_running_loop().run_in_executor(None, partial(clean_image, data, rule))
        work.add_done_callback(self._release)
        try:
            return await asyncio.wait_for(asyncio.shield(work), self._timeout)
        except TimeoutError:
            raise ImageTimeoutError from None

    def _release(self, work: asyncio.Future[bytes]) -> None:
        self._in_flight -= 1
        if not work.cancelled():
            work.exception()                            # süresi aşılmış işin hatası "alınmadı" uyarısı vermesin
