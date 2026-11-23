"""Ayrıştırıcı kayıt defteri (ADR-017, ANAYASA §5 Strategy, §8): tür → ayrıştırıcı. Yeni tür = yeni kayıt. Dış
kütüphane çağıranlar (`office`, `pdf`) bu pakette; saf düz metin ayrıştırıcısı domain'de."""
from __future__ import annotations

from collections.abc import Callable

from modules.knowledge.adapters.parsers import office, pdf
from modules.knowledge.domain.documents.blocks import ParsedDocument
from modules.knowledge.domain.documents.parsers import text
from modules.knowledge.domain.documents.types import DocType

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
