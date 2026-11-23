"""Zip bombası denetimi (güvenlik incelemesi 2026-10): OOXML (docx/xlsx/pptx) bir zip'tir; 1,5 MB'lık dosya
açılınca GB'larca XML olabilir. Ayrıştırıcı (openpyxl, python-docx, python-pptx) açmadan ÖNCE merkez dizindeki
açılmış boyutlar toplanır. Bildirilen boyuta güvenmek yeterli: zipfile her üyeyi bildirilen boyutta keser ve
CRC tutmazsa hata verir, yani yalan söyleyen başlık daha fazla bellek açtıramaz. Sınırlar limits.toml'dan."""
from __future__ import annotations

import io
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, BinaryIO

if TYPE_CHECKING:
    from hisar_core.limits import Limit


@dataclass(frozen=True)
class ArchiveBounds:
    max_unpacked_bytes: int
    max_members: int


class ArchiveTooLargeError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def check_archive(data: bytes | BinaryIO, bounds: ArchiveBounds) -> None:
    """Zip değilse dokunmaz (tür tespiti ve ayrıştırıcı ayrıca reddeder). Dosya nesnesinde yalnızca merkez dizin
    okunur; konum çağırana aittir."""
    source = io.BytesIO(data) if isinstance(data, bytes | bytearray) else data
    try:
        with zipfile.ZipFile(source) as z:
            members = z.infolist()
    except (zipfile.BadZipFile, OSError, ValueError):
        return
    if len(members) > bounds.max_members:
        raise ArchiveTooLargeError(f"{len(members)} üye (en çok {bounds.max_members})")
    total = 0
    for m in members:
        total += m.file_size
        if total > bounds.max_unpacked_bytes:
            raise ArchiveTooLargeError(f"açılmış boyut {bounds.max_unpacked_bytes} baytı aşıyor")


def bounds_from(limits: Mapping[Limit, int]) -> ArchiveBounds:
    """Etkin kısıtlardan (Mapping[Limit, int]); anahtarlar global, kiracı değiştiremez."""
    from hisar_core.limits import Limit

    return ArchiveBounds(limits[Limit.ARCHIVE_MAX_UNPACKED_BYTES], limits[Limit.ARCHIVE_MAX_MEMBERS])
