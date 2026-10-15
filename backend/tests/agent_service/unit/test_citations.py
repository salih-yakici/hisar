import uuid

from apps.agent_service.domain.agent import Source
from apps.agent_service.domain.citations import repair_citations

IZIN, SOZ = uuid.uuid4(), uuid.uuid4()
SOURCES = [
    Source(1, IZIN, "izin-yonetmeligi.md", ("İzin Yönetmeliği", "Madde 4 — İzin talebi ve onay süreci"), None),
    Source(2, SOZ, "is-sozlesmesi.md", ("Belirsiz Süreli İş Sözleşmesi", "Madde 4 — Fazla çalışma ücreti"), None),
    Source(3, IZIN, "izin-yonetmeligi.md", ("İzin Yönetmeliği", "Madde 3 — İznin bölünerek kullanılması"), None),
]


def test_text_citation_becomes_numbered_using_document_name():
    assert repair_citations("15 gün önce. [İzin Yönetmeliği, Madde 4]", SOURCES) == "15 gün önce. [1]"
    assert repair_citations("Yüzde elli. [İş Sözleşmesi, Madde 4]", SOURCES) == "Yüzde elli. [2]"


def test_unique_article_without_document_name():
    assert repair_citations("Üç parça [Madde 3]", SOURCES) == "Üç parça [3]"


def test_ambiguous_or_unknown_left_as_is():
    assert repair_citations("x [Madde 4]", SOURCES) == "x [Madde 4]"            # iki dokümanda Madde 4
    assert repair_citations("x [Madde 9]", SOURCES) == "x [Madde 9]"
    assert repair_citations("x [1] ve [not]", SOURCES) == "x [1] ve [not]"
    assert repair_citations("x [Madde 3]", []) == "x [Madde 3]"
