"""Ayrıştırıcı kayıt defteri (ADR-017, ANAYASA §5 Strategy): tür → ayrıştırıcı. Yeni tür = yeni kayıt."""
from __future__ import annotations

from collections.abc import Callable

from hisar_core.documents.blocks import ParsedDocument
from hisar_core.documents.parsers import office, pdf, text
from hisar_core.documents.types import DocType

Parser = Callable[[bytes], ParsedDocument]

REGISTRY: dict[DocType, Parser] = {
    DocType.PDF: pdf.parse,
    DocType.DOCX: office.parse_docx,
    DocType.XLSX: office.parse_xlsx,
    DocType.PPTX: office.parse_pptx,
    DocType.HTML: text.parse_html,
    DocType.MARKDOWN: text.parse_markdown,
    DocType.TEXT: text.parse_text,
}


def parse(doc_type: DocType, data: bytes) -> ParsedDocument:
    return REGISTRY[doc_type](data)
