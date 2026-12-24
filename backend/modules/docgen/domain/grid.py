"""12 sütunlu ızgara (SM, ADR-108 madde 2): hizalama kuralları ve kutu geometrisi. Saf hesap; çizim ve HTML önizleme
aynı kutuları kullanır (adım 6, geometri eşitliği testi).

Kurallar: `col` 1–12, `span` 1–12, blok sağ kenarı 12. sütunu aşmaz (taşan blok); aynı satırdaki iki blok aynı
sütunu paylaşmaz (çakışan sütun); satırlar 1'den başlar ve boşluksuz ardışıktır, en çok `GRID_ROWS_MAX`; blok türüne
göre en dar genişlik (`MIN_SPAN`). Kutu kenarları sütun sınırlarından türetilir: aynı sütunda başlayan bloklar her
satırda aynı x'te başlar, 12 sütunluk blok gövde kutusunu tam kaplar.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from modules.docgen.contract import Block, BlockKind, DeckError

GRID_COLUMNS = 12
GRID_ROWS_MAX = 4
GRID_BLOCKS_MAX = 8
GRID_GUTTER_EMU = 228_600            # sütun / satır arası boşluk: 0,25 inç (EMU)
MIN_SPAN: Mapping[BlockKind, int] = {
    BlockKind.TEXT: 2, BlockKind.BULLETS: 2, BlockKind.CHART: 4, BlockKind.TABLE: 4, BlockKind.KPI: 2,
    BlockKind.QUOTE: 3,
}


@dataclass(frozen=True)
class Box:
    """EMU cinsinden kutu (python-pptx `Emu` ile aynı birim)."""
    x: int
    y: int
    cx: int
    cy: int


def check_blocks(path: str, blocks: Sequence[Block]) -> None:
    """Izgara bloklarının hizalama kuralları; ihlal `DeckError` (yol: `<path>[i]`)."""
    if not 1 <= len(blocks) <= GRID_BLOCKS_MAX:
        raise DeckError(path, f"Izgarada 1–{GRID_BLOCKS_MAX} blok olmalı ({len(blocks)} verildi).")
    taken: dict[int, list[tuple[int, int, int]]] = {}
    for i, block in enumerate(blocks):
        at = f"{path}[{i}]"
        if not 1 <= block.col <= GRID_COLUMNS:
            raise DeckError(f"{at}.col", f"Sütun 1–{GRID_COLUMNS} arasında olmalı.")
        if not 1 <= block.span <= GRID_COLUMNS:
            raise DeckError(f"{at}.span", f"Genişlik 1–{GRID_COLUMNS} sütun olmalı.")
        if block.col + block.span - 1 > GRID_COLUMNS:
            raise DeckError(at, f"Blok ızgarayı taşıyor: {block.col}. sütundan başlayan {block.span} sütunluk blok "
                                f"{GRID_COLUMNS}. sütunu aşar.")
        if block.span < MIN_SPAN[block.kind]:
            raise DeckError(f"{at}.span", f"Bu blok türü en az {MIN_SPAN[block.kind]} sütun genişliğinde olmalı.")
        if not 1 <= block.row <= GRID_ROWS_MAX:
            raise DeckError(f"{at}.row", f"Satır 1–{GRID_ROWS_MAX} arasında olmalı.")
        for other, start, end in taken.get(block.row, []):
            if block.col <= end and start <= block.col + block.span - 1:
                raise DeckError(at, f"Blok, aynı satırdaki {other + 1}. blokla aynı sütunları kullanıyor.")
        taken.setdefault(block.row, []).append((i, block.col, block.col + block.span - 1))
    rows = sorted(taken)
    if rows != list(range(1, len(rows) + 1)):
        raise DeckError(path, "Satırlar 1'den başlamalı ve aralarında boş satır olmamalı.")


def equal_row(count: int) -> list[tuple[int, int]]:
    """Bir satıra eşit genişlikte `count` blok: (col, span) listesi; kalan sütunlar iki yana eşit bölünür (5 blok →
    2. sütundan başlayan 2'şer sütun)."""
    span = GRID_COLUMNS // count
    first = 1 + (GRID_COLUMNS - span * count) // 2
    return [(first + i * span, span) for i in range(count)]


def column_edges(body: Box, gutter: int = GRID_GUTTER_EMU) -> list[int]:
    """Sütun başlangıçlarının x'i (13 değer; 13. değer gövdenin sağ kenarı + boşluk). Tamsayı yuvarlama tek yerde:
    aynı sütunun x'i her satırda aynıdır."""
    return [body.x + round(c * (body.cx + gutter) / GRID_COLUMNS) for c in range(GRID_COLUMNS + 1)]


def block_boxes(body: Box, blocks: Sequence[Block], gutter: int = GRID_GUTTER_EMU) -> list[Box]:
    """Denetlenmiş blokların kutuları (`check_blocks`'tan sonra); satır yüksekliği kullanılan satır sayısına göre."""
    edges = column_edges(body, gutter)
    rows = max(b.row for b in blocks)
    tops = [body.y + round(r * (body.cy + gutter) / rows) for r in range(rows + 1)]
    return [Box(edges[b.col - 1], tops[b.row - 1], edges[b.col - 1 + b.span] - gutter - edges[b.col - 1],
                tops[b.row] - gutter - tops[b.row - 1]) for b in blocks]
