"""ADR-017 md. 3: tür = uzantı + içerik imzası; uyuşmazlık reddedilir."""
import io
import uuid
import zipfile

import pytest

from modules.knowledge.domain.documents.keys import object_key
from modules.knowledge.domain.documents.types import DocType, detect


def _zip(*names: str) -> io.BytesIO:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in names:
            z.writestr(n, "x")
    buf.seek(0)
    return buf


@pytest.mark.parametrize(("name", "data", "expected"), [
    ("sozlesme.pdf", io.BytesIO(b"%PDF-1.7\n..."), DocType.PDF),
    ("Rapor.PDF", io.BytesIO(b"%PDF-1.4"), DocType.PDF),
    ("ik.docx", _zip("[Content_Types].xml", "word/document.xml"), DocType.DOCX),
    ("tablo.xlsx", _zip("[Content_Types].xml", "xl/workbook.xml"), DocType.XLSX),
    ("sunum.pptx", _zip("[Content_Types].xml", "ppt/presentation.xml"), DocType.PPTX),
    ("not.md", io.BytesIO("# Başlık\nŞirket içi not".encode()), DocType.MARKDOWN),
    ("a.txt", io.BytesIO("düz metin çğıöşü".encode()), DocType.TEXT),
    ("s.html", io.BytesIO(b"<html><body>x</body></html>"), DocType.HTML),
])
def test_detects_supported(name, data, expected):
    assert detect(name, data) is expected
    assert data.tell() == 0          # başa sarıldı


@pytest.mark.parametrize(("name", "data"), [
    ("sahte.pdf", io.BytesIO(b"PK\x03\x04 zip aslinda")),           # uzantı PDF, içerik zip
    ("sahte.docx", _zip("[Content_Types].xml", "xl/workbook.xml")), # docx adı, xlsx içeriği
    ("bozuk.docx", io.BytesIO(b"PK\x03\x04 bozuk zip")),
    ("ikili.txt", io.BytesIO(b"\x00\x01\x02 ikili")),
    ("gizli.txt", io.BytesIO(b"%PDF-1.7 metin gibi davranan pdf")),
    ("program.exe", io.BytesIO(b"MZ")),
    ("uzantisiz", io.BytesIO(b"%PDF-1.7")),
    ("eski.doc", io.BytesIO(b"\xd0\xcf\x11\xe0")),
])
def test_rejects_unsupported_or_mismatched(name, data):
    assert detect(name, data) is None


def test_object_key_has_no_user_input():
    t, c, d = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    assert object_key(t, c, d, 3) == f"t/{t}/c/{c}/d/{d}/v3"
