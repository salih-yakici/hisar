"""Yapı farkında parçalama (docs/06 › Parçalama).

- Başlık sınırında böl; bölüm uzunsa paragraf sınırında alt-böl
- Hedef 400–800 token, 80–120 token örtüşme (yalnızca aynı bölüm içinde)
- Her parçaya heading_path; tablo bölünmez, sığmazsa satır gruplarına (başlık satırı yinelenir)
- Uzun paragraf cümle sınırında (Türkçe kısaltma/sıra sayısı farkında, `sentences`); tek cümle bile sığmazsa
  sırasıyla ";" / ":" / "," sınırında, en son kelime sınırında bölünür (kelime ortasından asla)
Token sayısı tahmin (ADR-017 md. 5): Türkçe için ≈ 3,5 karakter/token.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from modules.knowledge.domain.documents.blocks import Block, Heading, Paragraph, Table
from modules.knowledge.domain.normalize import join_lines, normalize
from modules.knowledge.domain.sentences import split_sentences

CHUNK_CHARS_PER_TOKEN = 3.5
MAX_TOKENS = 800                 # parça üst sınırı; ölçüm deneyi `chunk(..., max_tokens=)` ile değiştirir
OVERLAP_SHARE, OVERLAP_MIN_TOKENS = 8, 40     # örtüşme üst sınırın 1/8'i, en az 40 (800 → 100)


def overlap_tokens(max_tokens: int) -> int:
    return max(OVERLAP_MIN_TOKENS, max_tokens // OVERLAP_SHARE)


_CLAUSE_BREAKS = (re.compile(r"(?<=;)\s+"), re.compile(r"(?<=:)\s+"), re.compile(r"(?<=,)\s+"))


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / CHUNK_CHARS_PER_TOKEN))


@dataclass(frozen=True)
class Chunk:
    content: str
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None


def render_table(rows: tuple[tuple[str, ...], ...]) -> str:
    return "\n".join("| " + " | ".join(cell.replace("\n", " ").strip() for cell in row) + " |" for row in rows)


def _table_pieces(table: Table, max_tokens: int) -> list[str]:
    rows = tuple(r for r in table.rows if any(c.strip() for c in r))
    if not rows:
        return []
    whole = render_table(rows)
    if estimate_tokens(whole) <= max_tokens:
        return [whole]
    header, body = rows[0], rows[1:]
    pieces: list[str] = []
    group: list[tuple[str, ...]] = []
    for row in body:
        candidate = render_table((header, *group, row))
        if group and estimate_tokens(candidate) > max_tokens:
            pieces.append(render_table((header, *group)))
            group = []
        group.append(row)
    if group:
        pieces.append(render_table((header, *group)))
    return pieces


def _split_long(text: str, max_tokens: int) -> list[str]:
    """Tek paragraf MAX'ı aşarsa cümle sınırında böl; tek cümle bile aşarsa yan cümle sınırında."""
    if estimate_tokens(text) <= max_tokens:
        return [text]
    return _pack(split_sentences(text), 0, max_tokens)


def _pack(pieces: list[str], level: int, max_tokens: int) -> list[str]:
    """Parçaları MAX'a kadar birleştirir; tek başına sığmayanı bir alt sınır türüyle böler."""
    parts: list[str] = []
    current = ""
    for piece in pieces:
        if estimate_tokens(piece) > max_tokens:
            if current:
                parts.append(current)
                current = ""
            parts.extend(_split_piece(piece, level, max_tokens))
            continue
        if current and estimate_tokens(current + " " + piece) > max_tokens:
            parts.append(current)
            current = piece
        else:
            current = f"{current} {piece}".strip()
    if current:
        parts.append(current)
    return parts


def _split_piece(piece: str, level: int, max_tokens: int) -> list[str]:
    if level < len(_CLAUSE_BREAKS):
        sub = _CLAUSE_BREAKS[level].split(piece)
        if len(sub) > 1:
            return _pack(sub, level + 1, max_tokens)
        return _split_piece(piece, level + 1, max_tokens)
    limit = int(max_tokens * CHUNK_CHARS_PER_TOKEN)        # son çare: kelime sınırında sert bölme
    parts: list[str] = []
    current = ""
    for word in piece.split(" "):
        if current and len(current) + 1 + len(word) > limit:
            parts.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    return parts + ([current] if current else [])


def _tail(text: str, overlap: int) -> str:
    """Örtüşme: önceki parçanın son `overlap` (~100) token'ı, cümle başından (cümle yoksa son kelimeler)."""
    limit = int(overlap * CHUNK_CHARS_PER_TOKEN)
    if len(text) <= limit:
        return text
    tail: list[str] = []
    for sentence in reversed(split_sentences(text.split("\n\n")[-1])):
        if tail and len(" ".join([sentence, *tail])) > limit:
            break
        tail.insert(0, sentence)
    joined = " ".join(tail)
    if len(joined) <= limit:
        return joined
    words = joined[-limit:].split(" ", 1)
    return words[1] if len(words) > 1 else words[0]


class _Section:
    def __init__(self, path: tuple[str, ...]) -> None:
        self.path = path
        self.items: list[tuple[str, int | None, int | None, bool]] = []     # (metin, sayfa, son sayfa, tablo mu)


def chunk(blocks: list[Block], max_tokens: int = MAX_TOKENS) -> list[Chunk]:  # noqa: C901 izin (ADR-094): tek geçişli tarayıcı
    """`max_tokens`: parça üst sınırı; yalnızca ölçüm deneyi değiştirir (evals/search/run_long.py --max-token)."""
    overlap = overlap_tokens(max_tokens)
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
            for piece in _split_long(text, max_tokens) if text else []:
                current.items.append((piece, block.page, block.page_to or block.page, False))
        else:
            for piece in _table_pieces(block, max_tokens):
                current.items.append((normalize(piece), block.page, block.page, True))
    if current.items:
        sections.append(current)

    chunks: list[Chunk] = []
    for section in sections:
        buffer: list[str] = []
        pages: list[int] = []
        for text, page, page_to, is_table in section.items:
            joined = "\n\n".join(buffer)
            if buffer and (is_table or estimate_tokens(joined + "\n\n" + text) > max_tokens):
                _emit(chunks, section, buffer, pages)
                carry = [] if is_table or _is_table_text(buffer[-1]) else [_tail(joined, overlap)]
                buffer, pages = carry, ([pages[-1]] if carry and pages else [])
            buffer.append(text)
            if page is not None:
                pages.extend([page, page_to or page])
            if is_table:                      # tablo kendi parçası: arkasından yeni parça başlar
                _emit(chunks, section, buffer, pages)
                buffer, pages = [], []
        _emit(chunks, section, buffer, pages)
    return chunks


def _emit(chunks: list[Chunk], section: _Section, buffer: list[str], pages: list[int]) -> None:
    """Biriken metni parçaya çevirir. Değerler parametreyle gelir: döngü değişkenini yakalayan iç fonksiyon
    çağrı yeri kayınca sessizce son turun değerini görürdü (ruff B023)."""
    if buffer:
        chunks.append(Chunk("\n\n".join(buffer), section.path, min(pages) if pages else None,
                            max(pages) if pages else None))


def _is_table_text(text: str) -> bool:
    return text.startswith("| ")


def embedding_input(c: Chunk) -> str:
    """Gömme girdisi: başlık bağlamı + içerik (docs/06 › Gömme)."""
    return (" > ".join(c.heading_path) + "\n" if c.heading_path else "") + c.content
