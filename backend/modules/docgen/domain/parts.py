"""Yerleşimlerin ve ızgara bloklarının ortak parça denetimi: maddeler, sütun, KPI, tablo, blok içeriği. Sınırlar
parçanın slayttaki geometrisinden gelir (kısıt değil; slayt sayısı tavanı kısıttan, `check_deck`)."""
from __future__ import annotations

from modules.docgen.contract import (
    Block,
    BulletsBlock,
    ChartBlock,
    Column,
    DeckError,
    Kpi,
    KpiBlock,
    QuoteBlock,
    Table,
    TableBlock,
    TextBlock,
)
from modules.docgen.domain.chart import check_chart
from modules.docgen.domain.text import check_cell, check_count, check_optional, check_text

TITLE_MAX = 120
SUBTITLE_MAX = 200
BULLET_MAX = 200
BULLETS_MAX = 8
TEXT_MAX = 600
STATEMENT_MAX = 160
KPI_VALUE_MAX = 24
KPI_LABEL_MAX = 60
TABLE_COLUMNS_MAX = 8
TABLE_ROWS_MAX = 12
CELL_MAX = 80


def check_bullets(path: str, items: tuple[str, ...], most: int = BULLETS_MAX) -> None:
    check_count(path, len(items), 1, most, "madde")
    for i, item in enumerate(items):
        check_text(f"{path}[{i}]", item, BULLET_MAX)


def check_column(path: str, column: Column, *, heading_required: bool = False) -> None:
    if heading_required and column.heading is None:
        raise DeckError(f"{path}.heading", "Bu yerleşimde sütun başlığı zorunlu.")
    check_optional(f"{path}.heading", column.heading, TITLE_MAX)
    check_bullets(f"{path}.bullets", column.bullets)


def check_kpi(path: str, kpi: Kpi) -> None:
    check_text(f"{path}.value", kpi.value, KPI_VALUE_MAX)
    check_text(f"{path}.label", kpi.label, KPI_LABEL_MAX)
    check_optional(f"{path}.note", kpi.note, KPI_LABEL_MAX)


def check_table(path: str, table: Table) -> None:
    """Hücreler formül başlangıcıyla başlayamaz (security koşul 1: kopyalanan tablo hesap tablosuna gider)."""
    check_count(f"{path}.header", len(table.header), 1, TABLE_COLUMNS_MAX, "sütun")
    for i, cell in enumerate(table.header):
        check_cell(f"{path}.header[{i}]", cell, CELL_MAX)
    check_count(f"{path}.rows", len(table.rows), 1, TABLE_ROWS_MAX, "satır")
    for r, row in enumerate(table.rows):
        if len(row) != len(table.header):
            raise DeckError(f"{path}.rows[{r}]", f"Satır başlık kadar hücre almalı ({len(table.header)} sütun, "
                                                 f"{len(row)} hücre).")
        for c, cell in enumerate(row):
            check_cell(f"{path}.rows[{r}][{c}]", cell, CELL_MAX)


def check_block_content(path: str, block: Block) -> None:
    """Izgara bloğunun içeriği (yerleşim `check_blocks`'ta)."""
    match block:
        case TextBlock():
            check_text(f"{path}.text", block.text, TEXT_MAX)
        case BulletsBlock():
            check_optional(f"{path}.heading", block.heading, TITLE_MAX)
            check_bullets(f"{path}.bullets", block.bullets)
        case ChartBlock():
            check_chart(f"{path}.chart", block.chart)
        case TableBlock():
            check_table(f"{path}.table", block.table)
        case KpiBlock():
            check_kpi(f"{path}.kpi", block.kpi)
        case QuoteBlock():
            check_text(f"{path}.text", block.text, STATEMENT_MAX)
            check_optional(f"{path}.source", block.source, KPI_LABEL_MAX)
