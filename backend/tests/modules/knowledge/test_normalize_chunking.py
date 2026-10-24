import pytest

from modules.knowledge.domain.chunking import MAX_TOKENS, chunk, embedding_input, estimate_tokens
from modules.knowledge.domain.documents.blocks import Heading, Paragraph, Table
from modules.knowledge.domain.normalize import fix_mojibake, normalize


@pytest.mark.parametrize(("raw", "clean"), [
    ("sözleş-\nme şartları", "sözleşme şartları"),                    # tireli satır sonu
    ("Ã§alÄ±ÅŸan haklarÄ±", "çalışan hakları"),                          # bozuk kodlama
    ("so\u0308zles\u0327me", "sözleşme"),                              # NFC: ayrık işaretler birleşir
    ("a\x00b\x07c   d\t\te", "abc d e"),                               # kontrol karakteri + boşluk
    ("x\n\n\n\n y", "x\n\ny"),
])
def test_normalize(raw, clean):
    assert normalize(raw) == clean


def test_mojibake_leaves_correct_text_alone():
    assert fix_mojibake("İşçi ve işveren ÇĞÖŞÜ") == "İşçi ve işveren ÇĞÖŞÜ"


def test_heading_path_and_boundaries():
    blocks = [
        Heading(1, "Bölüm 4 Ücret"),
        Heading(2, "Madde 12"),
        Paragraph("12.1 Ücret her ayın son iş günü ödenir.", page=14),
        Heading(2, "Madde 13"),
        Paragraph("Fazla mesai yüzde elli zamlı ödenir.", page=15),
        Heading(1, "Bölüm 5 İzin"),
        Paragraph("Yıllık izin on dört gündür.", page=16),
    ]
    chunks = chunk(blocks)
    assert [c.heading_path for c in chunks] == [
        ("Bölüm 4 Ücret", "Madde 12"), ("Bölüm 4 Ücret", "Madde 13"), ("Bölüm 5 İzin",)]
    assert (chunks[0].page_from, chunks[0].page_to) == (14, 14)
    assert embedding_input(chunks[0]).startswith("Bölüm 4 Ücret > Madde 12\n")


def test_long_section_splits_with_overlap_under_limit():
    sentence = "Çalışan, işyerinde uyulması gereken kurallara ve talimatlara eksiksiz uyar. "
    blocks = [Heading(1, "Uzun Bölüm")] + [Paragraph(sentence * 12, page=p) for p in range(1, 8)]
    chunks = chunk(blocks)
    assert len(chunks) > 2
    assert all(estimate_tokens(c.content) <= MAX_TOKENS + 120 for c in chunks)   # örtüşme payı
    assert chunks[1].content[:40] in chunks[0].content                          # örtüşme var
    assert all(c.heading_path == ("Uzun Bölüm",) for c in chunks)


def test_table_is_its_own_chunk_and_large_table_repeats_header():
    small = Table((("Kalem", "Tutar"), ("Kira", "10.000"), ("Aidat", "500")), page=3)
    big = Table((("No", "Açıklama"),) + tuple((str(i), "uzun açıklama metni " * 6) for i in range(200)), page=4)
    chunks = chunk([Heading(1, "Ekler"), Paragraph("Giriş metni."), small, Paragraph("Sonuç."), big])
    tables = [c for c in chunks if c.content.startswith("| ")]
    assert tables[0].content == "| Kalem | Tutar |\n| Kira | 10.000 |\n| Aidat | 500 |"
    assert len(tables) > 2 and all(t.content.startswith("| No | Açıklama |") for t in tables[1:])
    assert all(estimate_tokens(t.content) <= MAX_TOKENS for t in tables)


def test_empty_blocks_produce_no_chunks():
    assert chunk([Heading(1, "Boş"), Paragraph("   \n  "), Table(((" ", ""),))]) == []
