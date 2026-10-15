"""Sohbet eki metni (ADR-038): başlık / paragraf / tablo düz metne; sınırda paragraf sınırından kırpma."""
from modules.conversations.domain.attachment import clip
from modules.knowledge.domain.documents.blocks import Heading, Paragraph, ParsedDocument, Table
from modules.knowledge.domain.documents.plain_text import to_text


def test_blocks_to_text_and_clip():
    doc = ParsedDocument([Heading(1, "İzin"), Paragraph("Yıllık izin 14 gündür."),
                          Table((("Kıdem", "Gün"), ("1-5", "14")))])
    text = to_text(doc)
    assert text == "# İzin\n\nYıllık izin 14 gündür.\n\n| Kıdem | Gün |\n| 1-5 | 14 |"
    assert clip(text, 1000) == (text, False)
    assert clip(text, 30) == ("# İzin\n\nYıllık izin 14 gündür.", True)
    assert clip("a" * 50 + "\n\n" + "b" * 10, 55) == ("a" * 50, True)          # paragraf sınırında
