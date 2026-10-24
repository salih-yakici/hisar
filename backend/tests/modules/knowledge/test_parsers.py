"""ADR-017 ayrıştırıcıları gerçek dosyalarla: başlık hiyerarşisi, tablo, sayfa, hata kodları."""
import io

import pytest

from modules.knowledge.domain.documents.blocks import Heading, Paragraph, ParseError, Table
from modules.knowledge.domain.documents.parsers import parse
from modules.knowledge.domain.documents.types import DocType
from tests.modules.knowledge.pdf_builder import scanned_pdf, text_pdf


def _kinds(doc):
    return [(type(b).__name__, getattr(b, "level", None)) for b in doc.blocks]


def test_pdf_headings_paragraphs_pages():
    data = text_pdf([
        [(20, "BOLUM 4 Ucret"), (11, "Madde 12 Odeme"), (11, "Ucret her ayin son is gunu odenir."),
         (11, "Gec odemede faiz islenir.")],
        [(11, "Madde 13 Fazla mesai"), (11, "Fazla mesai yuzde elli zamli odenir.")],
    ])
    doc = parse(DocType.PDF, data)
    assert doc.page_count == 2
    headings = [(b.level, b.text, b.page) for b in doc.blocks if isinstance(b, Heading)]
    assert headings == [(1, "BOLUM 4 Ucret", 1), (2, "Madde 12 Odeme", 1), (2, "Madde 13 Fazla mesai", 2)]
    paras = [b for b in doc.blocks if isinstance(b, Paragraph)]
    assert paras[0].text == "Ucret her ayin son is gunu odenir.\nGec odemede faiz islenir." and paras[0].page == 1


def test_scanned_pdf_is_explicit_failure():
    with pytest.raises(ParseError) as e:
        parse(DocType.PDF, scanned_pdf())
    assert e.value.code == "scanned_pdf"


def test_corrupt_pdf_is_parse_failed():
    with pytest.raises(ParseError) as e:
        parse(DocType.PDF, b"%PDF-1.7\nbozuk icerik")
    assert e.value.code in ("parse_failed", "empty_document")


def test_docx_styles_order_and_table():
    from docx import Document

    d = Document()
    d.add_heading("İş Sözleşmesi", level=1)
    d.add_heading("Madde 7 – İzin", level=2)
    d.add_paragraph("Çalışan yıllık on dört gün izin kullanır.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text, t.cell(1, 0).text, t.cell(1, 1).text = "Kıdem", "Gün", "1-5 yıl", "14"
    d.add_paragraph("Tablodan sonraki paragraf.")
    buf = io.BytesIO()
    d.save(buf)
    doc = parse(DocType.DOCX, buf.getvalue())
    assert _kinds(doc) == [("Heading", 1), ("Heading", 2), ("Paragraph", None), ("Table", None), ("Paragraph", None)]
    assert doc.blocks[3].rows == (("Kıdem", "Gün"), ("1-5 yıl", "14"))


def test_xlsx_sheet_is_heading_rows_are_table():
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Fiyatlar"
    ws.append(["Ürün", "Fiyat"])
    ws.append(["Çay", 25])
    ws.append([None, None])
    buf = io.BytesIO()
    wb.save(buf)
    doc = parse(DocType.XLSX, buf.getvalue())
    assert doc.blocks[0] == Heading(1, "Fiyatlar", page=1)
    assert doc.blocks[1].rows == (("Ürün", "Fiyat"), ("Çay", "25"))


def test_pptx_slide_title_and_text():
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Yol Haritası"
    slide.placeholders[1].text = "Pilot üç kurum"
    buf = io.BytesIO()
    prs.save(buf)
    doc = parse(DocType.PPTX, buf.getvalue())
    assert doc.blocks[0] == Heading(1, "Yol Haritası", page=1) and doc.page_count == 1
    assert doc.blocks[1].text == "Pilot üç kurum"


def test_encrypted_office_file():
    with pytest.raises(ParseError) as e:
        parse(DocType.DOCX, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100)
    assert e.value.code == "encrypted_document"


def test_markdown_and_html_and_text():
    md = "# Kılavuz\n\nGiriş paragrafı.\n\n## Tablo\n\n| A | B |\n|---|---|\n| 1 | 2 |\n".encode()
    assert _kinds(parse(DocType.MARKDOWN, md)) == [("Heading", 1), ("Paragraph", None), ("Heading", 2), ("Table", None)]
    html = "<html><head><style>x{}</style></head><body><h1>Başlık</h1><p>Metin <b>kalın</b></p>" \
           "<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table><script>alert(1)</script></body></html>"
    doc = parse(DocType.HTML, html.encode())
    assert doc.blocks == [Heading(1, "Başlık"), Paragraph("Metin kalın"), Table((("A", "B"), ("1", "2")))]
    legacy = "MADDE 5 Gizlilik\nTaraflar bilgileri gizli tutar.".encode("cp1254")     # eski Windows kodlaması
    doc = parse(DocType.TEXT, legacy)
    assert doc.blocks == [Heading(2, "MADDE 5 Gizlilik"), Paragraph("Taraflar bilgileri gizli tutar.")]
