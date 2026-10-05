"""Zip bombası denetimi: açmadan, merkez dizinden."""
import io
import zipfile

import pytest

from hisar_core.documents.archive import ArchiveBounds, ArchiveTooLarge, check_archive

BOUNDS = ArchiveBounds(max_unpacked_bytes=1000, max_members=3)


def _zip(**members: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_within_bounds_and_non_zip_pass():
    check_archive(_zip(a=b"x" * 500, b=b"y" * 500), BOUNDS)
    check_archive(b"%PDF-1.7 zip degil", BOUNDS)
    check_archive(io.BytesIO(_zip(a=b"x")), BOUNDS)            # dosya nesnesi


@pytest.mark.parametrize("members", [{"a": b"0" * 1001}, {"a": b"0" * 600, "b": b"0" * 600},
                                     {"a": b"", "b": b"", "c": b"", "d": b""}])
def test_unpacked_size_and_member_count_are_bounded(members):
    with pytest.raises(ArchiveTooLarge):
        check_archive(_zip(**members), BOUNDS)


def test_lying_header_cannot_unpack_more_than_declared():
    """Denetim bildirilen boyuta güvenir: zipfile fazlasını açmaz (kesip CRC hatası verir)."""
    data = bytearray(_zip(a=b"0" * 5000))
    cd = data.rfind(b"PK\x01\x02")                               # merkez dizin kaydı: açılmış boyut +24
    data[cd + 24:cd + 28] = (10).to_bytes(4, "little")
    check_archive(bytes(data), BOUNDS)                            # 10 bayt bildiriyor: geçer
    with zipfile.ZipFile(io.BytesIO(bytes(data))) as z, pytest.raises(zipfile.BadZipFile):
        z.read("a")
