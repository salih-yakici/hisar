"""DOCX, XLSX, PPTX (ADR-017): python-docx, openpyxl, python-pptx."""
from __future__ import annotations

import io
import re
import zipfile

from modules.knowledge.domain.documents.blocks import Block, Heading, Paragraph, ParsedDocument, ParseError, Table

_HEADING_STYLE = re.compile(r"^(Heading|Başlık|Baslik)\s*(\d)$", re.IGNORECASE)
MAX_SHEET_ROWS = 20_000      # tek sayfada sınırsız satır parça sınırını boşa harcamasın


def _open_error(exc: Exception) -> ParseError:
    # Parolalı OOXML zip değil, OLE kapsayıcısıdır: zipfile "File is not a zip file" der
    return ParseError("parse_failed", type(exc).__name__)


def _check_encrypted(data: bytes) -> None:
    if data.startswith(b"\xd0\xcf\x11\xe0"):            # OLE: parolalı Office belgesi
        raise ParseError("encrypted_document")
    if not zipfile.is_zipfile(io.BytesIO(data)):
        raise ParseError("parse_failed", "zip değil")


def parse_docx(data: bytes) -> ParsedDocument:
    from docx import Document
    from docx.table import Table as DocxTable
    from docx.text.paragraph import Paragraph as DocxParagraph

    _check_encrypted(data)
    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:          # kütüphane çeşitli tür fırlatır; özgün hata nedeni olarak bağlı
        raise _open_error(exc) from exc
    blocks: list[Block] = []
    for element in doc.element.body.iterchildren():         # paragraf ve tablo SIRASIYLA
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = DocxParagraph(element, doc)
            text = p.text.strip()
            if not text:
                continue
            style = (p.style.name or "") if p.style is not None else ""
            if style.lower() == "title":
                blocks.append(Heading(1, text))
            elif m := _HEADING_STYLE.match(style):
                blocks.append(Heading(int(m.group(2)), text))
            else:
                blocks.append(Paragraph(text))
        elif tag == "tbl":
            t = DocxTable(element, doc)
            rows = tuple(tuple(cell.text.strip() for cell in row.cells) for row in t.rows)
            if rows:
                blocks.append(Table(rows))
    return ParsedDocument(blocks)


def parse_xlsx(data: bytes) -> ParsedDocument:
    from openpyxl import load_workbook

    _check_encrypted(data)
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise _open_error(exc) from exc
    blocks: list[Block] = []
    try:
        for index, sheet in enumerate(wb.worksheets, start=1):
            rows = []
            for row in sheet.iter_rows(values_only=True):
                cells = tuple("" if v is None else str(v).strip() for v in row)
                if any(cells):
                    rows.append(cells)
                if len(rows) >= MAX_SHEET_ROWS:
                    break
            if rows:
                blocks.append(Heading(1, sheet.title, page=index))
                blocks.append(Table(tuple(rows), page=index))
    finally:
        wb.close()
    return ParsedDocument(blocks, page_count=len(wb.worksheets))


def parse_pptx(data: bytes) -> ParsedDocument:
    from pptx import Presentation
    from pptx.shapes.autoshape import Shape
    from pptx.shapes.graphfrm import GraphicFrame

    _check_encrypted(data)
    try:
        prs = Presentation(io.BytesIO(data))
    except Exception as exc:
        raise _open_error(exc) from exc
    blocks: list[Block] = []
    for number, slide in enumerate(prs.slides, start=1):
        title_shape = slide.shapes.title
        title = title_shape.text_frame.text.strip() if title_shape is not None and title_shape.has_text_frame else ""
        blocks.append(Heading(1, title or f"Slayt {number}", page=number))
        title_id = title_shape.shape_id if title_shape is not None else None
        for shape in slide.shapes:
            if shape.shape_id == title_id:      # python-pptx her erişimde yeni vekil nesne döner: `is` tutmaz
                continue
            if isinstance(shape, Shape) and shape.has_text_frame:
                text = "\n".join(p.text for p in shape.text_frame.paragraphs if p.text.strip())
                if text:
                    blocks.append(Paragraph(text, page=number))
            if isinstance(shape, GraphicFrame) and shape.has_table:
                rows = tuple(tuple(c.text.strip() for c in r.cells) for r in shape.table.rows)
                blocks.append(Table(rows, page=number))
    return ParsedDocument(blocks, page_count=len(prs.slides))
