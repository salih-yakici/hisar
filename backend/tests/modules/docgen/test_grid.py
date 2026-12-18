"""12 sütunlu ızgara (SM adım 4): hizalama kuralları (taşan blok, çakışan sütun, satır sırası, en dar genişlik) ve
kutu geometrisi."""
import pytest

from modules.docgen.contract import BlockKind, ChartBlock, DeckError, Kpi, KpiBlock, TextBlock
from modules.docgen.domain.grid import (
    GRID_BLOCKS_MAX,
    GRID_COLUMNS,
    GRID_GUTTER_EMU,
    Box,
    block_boxes,
    check_blocks,
    equal_row,
)
from tests.modules.docgen.support import COLUMN, chart

BODY = Box(457_200, 1_600_200, 8_229_600, 4_525_963)
CHART = chart(COLUMN)


def text(col: int, span: int, row: int = 1) -> TextBlock:
    return TextBlock(kind=BlockKind.TEXT, col=col, span=span, row=row, text="Metin")


def error(blocks) -> DeckError:
    with pytest.raises(DeckError) as caught:
        check_blocks("slides[0].blocks", blocks)
    return caught.value


def test_overflowing_block_rejected():
    assert error([text(10, 4)]).path == "slides[0].blocks[0]"
    assert "taşıyor" in error([text(1, 6), text(7, 7)]).reason


@pytest.mark.parametrize(("col", "span", "field"), [(0, 2, "col"), (13, 1, "col"), (1, 0, "span"), (1, 13, "span")])
def test_column_and_span_ranges(col, span, field):
    assert error([text(col, span)]).path == f"slides[0].blocks[0].{field}"


def test_overlapping_columns_in_a_row_rejected():
    found = error([text(1, 6), text(6, 4)])
    assert found.path == "slides[0].blocks[1]"
    assert "1. blokla" in found.reason


def test_same_columns_in_different_rows_and_touching_blocks_pass():
    check_blocks("b", [text(1, 6), text(7, 6), text(1, 6, row=2), text(7, 6, row=2)])


def test_rows_start_at_one_without_gaps():
    assert "boş satır" in error([text(1, 6), text(1, 6, row=3)]).reason
    assert "boş satır" in error([text(1, 6, row=2)]).reason
    assert error([text(1, 6, row=5)]).path == "slides[0].blocks[0].row"


def test_minimum_span_per_kind():
    found = error([ChartBlock(kind=BlockKind.CHART, col=1, span=3, row=1, chart=CHART)])
    assert found.path == "slides[0].blocks[0].span"
    check_blocks("b", [ChartBlock(kind=BlockKind.CHART, col=1, span=4, row=1, chart=CHART)])


def test_block_count_bounds():
    assert error([]).path == "slides[0].blocks"
    assert error([text(1, 2, row=r) for r in (1, 2, 3, 4)] + [text(3, 2, row=r) for r in (1, 2, 3, 4)]
                 + [text(5, 2)]).reason.startswith(f"Izgarada 1–{GRID_BLOCKS_MAX}")


def test_full_span_fills_body_and_columns_align_across_rows():
    blocks = [text(1, GRID_COLUMNS), text(1, 4, row=2), text(5, 8, row=2), text(5, 3, row=3), text(1, 4, row=3)]
    check_blocks("b", blocks)
    full, left, right, mid, left3 = block_boxes(BODY, blocks)
    assert (full.x, full.cx) == (BODY.x, BODY.cx)
    assert full.y == BODY.y
    assert left.x == left3.x == BODY.x
    assert right.x == mid.x                           # 5. sütun her satırda aynı x
    assert right.x - (left.x + left.cx) == GRID_GUTTER_EMU
    assert right.x + right.cx == BODY.x + BODY.cx     # 12. sütunun sağ kenarı gövdenin sağ kenarı
    assert left3.y + left3.cy == BODY.y + BODY.cy     # son satır gövdenin altına kadar
    assert left.y - (full.y + full.cy) == GRID_GUTTER_EMU


@pytest.mark.parametrize(("count", "expected"), [
    (2, [(1, 6), (7, 6)]), (3, [(1, 4), (5, 4), (9, 4)]), (4, [(1, 3), (4, 3), (7, 3), (10, 3)]),
    (5, [(2, 2), (4, 2), (6, 2), (8, 2), (10, 2)]), (6, [(1, 2), (3, 2), (5, 2), (7, 2), (9, 2), (11, 2)]),
])
def test_equal_row_is_centred_on_the_grid(count, expected):
    assert equal_row(count) == expected
    check_blocks("b", [KpiBlock(kind=BlockKind.KPI, col=c, span=s, row=1, kpi=Kpi(value="1", label="a"))
                       for c, s in expected])
