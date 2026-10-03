"""Yapı farkında parçalama (docs/06 › Parçalama).

- Başlık sınırında böl; bölüm uzunsa paragraf sınırında alt-böl
- Hedef 400–800 token, 80–120 token örtüşme (yalnızca aynı bölüm içinde)
- Her parçaya heading_path; tablo bölünmez, sığmazsa satır gruplarına (başlık satırı yinelenir)
Token sayısı tahmin (ADR-017 md. 5): Türkçe için ≈ 3,5 karakter/token.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ingest_worker.domain.blocks import Block, Heading, Paragraph, Table
from ingest_worker.domain.normalize import join_lines, normalize

CHARS_PER_TOKEN = 3.5
MIN_TOKENS, MAX_TOKENS, OVERLAP_TOKENS = 400, 800, 100
_SENTENCE_END = re.compile(r"(?<=[.!?…:;])\s+")


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / CHARS_PER_TOKEN))


@dataclass(frozen=True)
class Chunk:
    content: str
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None


def render_table(rows: tuple[tuple[str, ...], ...]) -> str:
    return "\n".join("| " + " | ".join(cell.replace("\n", " ").strip() for cell in row) + " |" for row in rows)


def _table_pieces(table: Table) -> list[str]:
    rows = tuple(r for r in table.rows if any(c.strip() for c in r))
    if not rows:
        return []
    whole = render_table(rows)
    if estimate_tokens(whole) <= MAX_TOKENS:
        return [whole]
    header, body = rows[0], rows[1:]
    pieces, group = [], []
    for row in body:
        candidate = render_table((header, *group, row))
        if group and estimate_tokens(candidate) > MAX_TOKENS:
            pieces.append(render_table((header, *group)))
            group = []
        group.append(row)
    if group:
        pieces.append(render_table((header, *group)))
    return pieces


def _split_long(text: str) -> list[str]:
    """Tek paragraf MAX'ı aşarsa cümle sınırında böl (yoksa sert sınır)."""
    if estimate_tokens(text) <= MAX_TOKENS:
        return [text]
    parts, current = [], ""
    for sentence in _SENTENCE_END.split(text):
        if current and estimate_tokens(current + " " + sentence) > MAX_TOKENS:
            parts.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        parts.append(current)
    limit = int(MAX_TOKENS * CHARS_PER_TOKEN)
    return [p[i:i + limit] for p in parts for i in range(0, len(p), limit)]


def _tail(text: str) -> str:
    """Örtüşme: önceki parçanın son ~100 token'ı, cümle başından."""
    limit = int(OVERLAP_TOKENS * CHARS_PER_TOKEN)
    if len(text) <= limit:
        return text
    tail = text[-limit:]
    match = _SENTENCE_END.search(tail)
    return tail[match.end():] if match and match.end() < len(tail) else tail


class _Section:
    def __init__(self, path: tuple[str, ...]) -> None:
        self.path = path
        self.items: list[tuple[str, int | None, bool]] = []     # (metin, sayfa, tablo mu)


def chunk(blocks: list[Block]) -> list[Chunk]:
    sections: list[_Section] = []
    stack: list[tuple[int, str]] = []
    current = _Section(())
    for block in blocks:
        if isinstance(block, Heading):
            title = normalize(join_lines(block.text))
            if not title:
                continue
            if current.items:
                sections.append(current)
            stack = [(lvl, t) for lvl, t in stack if lvl < block.level] + [(block.level, title)]
            current = _Section(tuple(t for _, t in stack))
        elif isinstance(block, Paragraph):
            text = normalize(join_lines(normalize(block.text)))
            for piece in _split_long(text) if text else []:
                current.items.append((piece, block.page, False))
        elif isinstance(block, Table):
            for piece in _table_pieces(block):
                current.items.append((normalize(piece), block.page, True))
    if current.items:
        sections.append(current)

    chunks: list[Chunk] = []
    for section in sections:
        buffer: list[str] = []
        pages: list[int] = []

        def emit() -> None:
            if buffer:
                content = "\n\n".join(buffer)
                chunks.append(Chunk(content, section.path, min(pages) if pages else None,
                                    max(pages) if pages else None))

        for text, page, is_table in section.items:
            joined = "\n\n".join(buffer)
            if buffer and (is_table or estimate_tokens(joined + "\n\n" + text) > MAX_TOKENS):
                emit()
                carry = [] if is_table or _is_table_text(buffer[-1]) else [_tail(joined)]
                buffer, pages = carry, ([pages[-1]] if carry and pages else [])
            buffer.append(text)
            if page is not None:
                pages.append(page)
            if is_table:                      # tablo kendi parçası: arkasından yeni parça başlar
                emit()
                buffer, pages = [], []
        emit()
    return chunks


def _is_table_text(text: str) -> bool:
    return text.startswith("| ")


def embedding_input(c: Chunk) -> str:
    """Gömme girdisi: başlık bağlamı + içerik (docs/06 › Gömme)."""
    return (" > ".join(c.heading_path) + "\n" if c.heading_path else "") + c.content
