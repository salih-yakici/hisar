"""PDF: pdfplumber — metin + tablo (ADR-017). Taranmış PDF açık hata (md. 4)."""
from __future__ import annotations

import io
import statistics

from ingest_worker.domain.blocks import Block, Heading, Paragraph, ParsedDocument, ParseError, Table
from ingest_worker.parsers.headings import MAX_HEADING_CHARS, heading_level

LARGE_FONT_RATIO = 1.2       # gövde yazısının 1,2 katı ve kısa satır → başlık


def _outside(bbox):
    x0, top, x1, bottom = bbox

    def keep(obj) -> bool:
        cx, cy = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
        return not (x0 <= cx <= x1 and top <= cy <= bottom)
    return keep


def parse(data: bytes) -> ParsedDocument:
    import pdfplumber
    from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except (PDFPasswordIncorrect, PDFEncryptionError):
        raise ParseError("encrypted_document") from None
    except PdfminerException as exc:
        if isinstance(exc.args[0] if exc.args else None, (PDFPasswordIncorrect, PDFEncryptionError)):
            raise ParseError("encrypted_document") from None
        raise ParseError("parse_failed", type(exc).__name__) from None
    except Exception as exc:  # noqa: BLE001
        raise ParseError("parse_failed", type(exc).__name__) from None

    with pdf:
        pages = []
        sizes: list[float] = []
        has_images = False
        for number, page in enumerate(pdf.pages, start=1):
            has_images = has_images or bool(page.images)
            tables = page.find_tables()
            text_page = page
            for t in tables:
                text_page = text_page.filter(_outside(t.bbox))
            lines = text_page.extract_text_lines(return_chars=True)
            for line in lines:
                sizes.extend(ch["size"] for ch in line["chars"] if ch["text"].strip())
            pages.append((number, lines, [(t.bbox[1], t.extract()) for t in tables]))
        page_count = len(pdf.pages)

    if not sizes:
        raise ParseError("scanned_pdf" if has_images else "empty_document")
    body = statistics.median(sizes)
    blocks: list[Block] = []
    for number, lines, tables in pages:
        items: list[tuple[float, Block]] = []
        para: list[str] = []
        para_top = 0.0
        for line in lines:
            text = line["text"].strip()
            if not text:
                continue
            avg = statistics.fmean(ch["size"] for ch in line["chars"] if ch["text"].strip()) if line["chars"] else body
            level = heading_level(text)
            if level is None and avg >= body * LARGE_FONT_RATIO and len(text) <= MAX_HEADING_CHARS:
                level = 1 if avg >= body * 1.6 else 2
            if level is not None:
                if para:
                    items.append((para_top, Paragraph("\n".join(para), page=number)))
                    para = []
                items.append((line["top"], Heading(level, text, page=number)))
            else:
                if not para:
                    para_top = line["top"]
                para.append(text)
        if para:
            items.append((para_top, Paragraph("\n".join(para), page=number)))
        for top, rows in tables:
            cleaned = tuple(tuple((c or "").strip() for c in row) for row in rows if row)
            if cleaned:
                items.append((top, Table(cleaned, page=number)))
        blocks.extend(block for _, block in sorted(items, key=lambda it: it[0]))
    return ParsedDocument(blocks, page_count=page_count)
