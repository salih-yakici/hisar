"""knowledge `DocumentReader`: dosyadan düz metin (ADR-038; ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye
(`FakeDocumentReader`, yalnızca metin türleri) ve gerçek uygulamaya (`ParsingDocumentReader`, knowledge'ın
ayrıştırıcıları; süreç içi). Ayrıştırıcıların tür başına ayrıntısı tests/modules/knowledge'ta.

Kullanıcı tarafı — conversations (sohbet eki) şuna dayanır:
- tür uzantı ve içerikle birlikte tanınır (uzantının harf büyüklüğü önemsiz); desteklenmeyen uzantı, uzantısıyla
  uyuşmayan içerik ya da ikili veri → None (çağıran `unsupported_document_type` 415 verir); içeriği okuduysa dosyayı
  başa sarar (çağıran aynı nesneyi okur);
- düz metin başlığı `#` ile korur, baştaki / sondaki boşluk atılır; bozuk UTF-8 Türkçe kod sayfasıyla okunur;
- okunamayan dosya `DocumentUnreadableError` (kodu çağıran hata koduna çevirir).
"""
from __future__ import annotations

import io

import pytest

from modules.knowledge.adapters.parsing_document_reader import ParsingDocumentReader
from modules.knowledge.contract import DocumentReader, DocumentUnreadableError
from tests.contracts.knowledge.fakes import FakeDocumentReader


@pytest.fixture(params=["sahte", "gercek"])
def reader(request) -> DocumentReader:
    return FakeDocumentReader() if request.param == "sahte" else ParsingDocumentReader()


@pytest.mark.parametrize(("name", "data", "kind"), [
    ("izin.md", b"# Izin\n\nYillik izin.", "md"),
    ("NOT.TXT", "çalışan".encode(), "txt"),
    ("bos.txt", b"", "txt"),
    ("program.exe", b"MZ", None),
    ("adsiz", b"metin", None),
    ("sahte.pdf", b"duz metin", None),
    ("ikili.txt", b"\x00\x01\x02", None),
])
def test_detect(reader, name, data, kind):
    f = io.BytesIO(data)
    assert reader.detect(name, f) == kind
    assert f.tell() == 0                                                     # okuduysa başa sarar


def test_plain_text(reader):
    assert reader.plain_text("md", b"  # Izin\n\nYillik izin 14 gun.\n\n") == "# Izin\n\nYillik izin 14 gun."
    assert reader.plain_text("txt", "satır bir\nsatır iki".encode()) == "satır bir\nsatır iki"
    assert reader.plain_text("txt", "çalışan izni\n".encode("cp1254")) == "çalışan izni"


def test_unreadable(reader):
    with pytest.raises(DocumentUnreadableError) as e:
        reader.plain_text("pdf", b"%PDF-bozuk")
    assert e.value.code == "parse_failed"
