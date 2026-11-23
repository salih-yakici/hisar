"""TXT, Markdown, HTML — standart kütüphaneyle (ADR-017)."""
from __future__ import annotations

import re
from html.parser import HTMLParser

from modules.knowledge.domain.documents.blocks import Block, Heading, Paragraph, ParsedDocument, ParseError, Table
from modules.knowledge.domain.documents.parsers.structure import TITLE_MAX_CHARS, Line, structure


def decode(data: bytes) -> str:
    """UTF-8 (BOM'lu da), olmazsa Türkçe Windows kod sayfası (eski dokümanlar)."""
    for codec in ("utf-8-sig", "cp1254"):
        try:
            return data.decode(codec)
        except UnicodeDecodeError:
            continue
    raise ParseError("parse_failed", "kodlama çözülemedi")


def _paragraphs(text: str) -> list[Block]:
    """Düz metin: boş satır paragraf sınırı; madde/bölüm/kenar başlığı kuralları PDF ile ortak (structure)."""
    lines: list[Line] = []
    after_blank = True
    for raw in text.split("\n"):
        if not raw.strip():
            after_blank = True
            continue
        lines.append(Line(raw.strip(), starts_paragraph=after_blank, short=len(raw.strip()) <= TITLE_MAX_CHARS))
        after_blank = False
    return structure(lines)


def parse_text(data: bytes) -> ParsedDocument:
    return ParsedDocument(_paragraphs(decode(data)))


_MD_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_MD_TABLE_SEP = re.compile(r"^\|?\s*:?-{3,}")


def parse_markdown(data: bytes) -> ParsedDocument:
    blocks: list[Block] = []
    para: list[str] = []
    table: list[tuple[str, ...]] = []

    def flush() -> None:
        nonlocal para, table
        if para:
            blocks.append(Paragraph("\n".join(para)))
            para = []
        if table:
            blocks.append(Table(tuple(table)))
            table = []

    for line in decode(data).split("\n"):
        stripped = line.strip()
        if m := _MD_HEADING.match(stripped):
            flush()
            blocks.append(Heading(len(m.group(1)), m.group(2)))
        elif stripped.startswith("|"):
            if para:
                blocks.append(Paragraph("\n".join(para)))
                para = []
            if not _MD_TABLE_SEP.match(stripped):
                table.append(tuple(c.strip() for c in stripped.strip("|").split("|")))
        elif not stripped:
            flush()
        else:
            if table:
                flush()
            para.append(stripped)
    flush()
    return ParsedDocument(blocks)


class _HTML(HTMLParser):
    _BLOCK = {"p", "div", "li", "section", "article", "br", "blockquote", "pre", "dd", "dt"}
    _SKIP = {"script", "style", "noscript", "template", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self._buf: list[str] = []
        self._heading: int | None = None
        self._skip = 0
        self._table: list[tuple[str, ...]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def _flush(self) -> None:
        text = " ".join("".join(self._buf).split())
        self._buf = []
        if text:
            self.blocks.append(Heading(self._heading, text) if self._heading else Paragraph(text))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self._skip += 1
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush()
            self._heading = int(tag[1])
        elif tag == "table":
            self._flush()
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
        elif tag in self._BLOCK and self._table is None:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush()
            self._heading = None
        elif tag in {"td", "th"} and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            if any(self._row):
                self._table.append(tuple(self._row))
            self._row = None
        elif tag == "table" and self._table is not None:
            if self._table:
                self.blocks.append(Table(tuple(self._table)))
            self._table = None
        elif tag in self._BLOCK and self._table is None:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._cell is not None:
            self._cell.append(data)
        elif self._table is None:
            self._buf.append(data)

    def close(self) -> None:
        """Kalan tamponu da blok yapar (belge sonu)."""
        super().close()
        self._flush()


def parse_html(data: bytes) -> ParsedDocument:
    parser = _HTML()
    parser.feed(decode(data))
    parser.close()
    return ParsedDocument(parser.blocks)
