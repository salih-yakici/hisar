"""Çekirdek 12 yerleşim kataloğu (SM K3) ve serbest ızgara: her yerleşimin değişken denetimi, şablon rolü ve ızgara
üstündeki açılımı (`SlidePlan`).

Her yerleşim serbest ızgaranın bloklarına açılır; çizim ve önizleme yalnızca planı bilir ve açılım da ızgaranın
hizalama kurallarından geçer. Kapak, bölüm ve kapanış gövde bloğu taşımaz (başlık / alt başlık şablonun yer
tutucularına). Yeni yerleşim: `Layout` değeri + `ROLES` girdisi (isteğe bağlı yer tutucu alanı varsa `SPARE_ROLES`
girdisi) + `expand` dalı + test.

Boş isteğe bağlı alan (adım 6e): python-pptx yerleşimin bütün yer tutucularını klonlar ve açık API'si yer tutucu
silmez; doldurulmayan yer tutucu "… eklemek için tıklayın" olarak kalırdı. Alanı boş slayt o yer tutucusu olmayan
sade role çizilir (`SPARE_ROLES`): alt başlıksız kapak, ikinci metinsiz bölüm ve kapanış yalnız başlık; başlıksız vurgu
ve ızgara boş yerleşim. Envanter beş rolün hepsini zorunlu tutar; sade rol her kabul edilmiş şablonda vardır.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from modules.docgen.contract import (
    Block,
    BlockKind,
    BulletsBlock,
    ChartBlock,
    ChartSlide,
    ChartTextSlide,
    ClosingSlide,
    ComparisonSlide,
    CoverSlide,
    DeckError,
    GridSlide,
    HighlightSlide,
    KpiBlock,
    KpisSlide,
    Layout,
    QuoteBlock,
    SectionSlide,
    Slide,
    TableBlock,
    TableSlide,
    TextBlock,
    TimelineSlide,
    TitleBulletsSlide,
    TwoColumnSlide,
)
from modules.docgen.domain.chart import check_chart
from modules.docgen.domain.grid import GRID_COLUMNS, check_blocks, equal_row
from modules.docgen.domain.parts import (
    KPI_LABEL_MAX,
    STATEMENT_MAX,
    SUBTITLE_MAX,
    TEXT_MAX,
    TITLE_MAX,
    check_block_content,
    check_bullets,
    check_column,
    check_kpi,
    check_table,
)
from modules.docgen.domain.text import check_count, check_optional, check_text

SIDE_BULLETS_MAX = 5                 # grafik yanındaki yorum
KPIS_MIN, KPIS_MAX = 2, 4
STEPS_MIN, STEPS_MAX = 3, 6
STEP_LABEL_MAX = 30
CHART_SIDE_SPAN = 8                  # grafik + yorum: 8 sütun grafik, 4 sütun yorum
HIGHLIGHT_COL, HIGHLIGHT_SPAN = 2, 10


class TemplateRole(StrEnum):
    """Şablon yerleşim rolü (envanter kuralı: `modules.docgen.domain.inventory`)."""
    COVER = "cover"                  # ortalı başlık + alt başlık
    SECTION = "section"              # başlık + tek metin gövdesi
    TITLE_BODY = "title_body"        # başlık + içerik yer tutucusu (ızgaranın gövde kutusu buradan)
    TITLE_ONLY = "title_only"        # yalnız başlık; ızgara blokları gövde kutusuna çizilir
    BLANK = "blank"


ROLES: Mapping[Layout, TemplateRole] = MappingProxyType({
    Layout.COVER: TemplateRole.COVER, Layout.SECTION: TemplateRole.SECTION, Layout.CLOSING: TemplateRole.COVER,
    Layout.TITLE_BULLETS: TemplateRole.TITLE_BODY,
    **{layout: TemplateRole.TITLE_ONLY for layout in (
        Layout.TWO_COLUMN, Layout.COMPARISON, Layout.CHART, Layout.CHART_TEXT, Layout.KPIS, Layout.TABLE,
        Layout.TIMELINE, Layout.HIGHLIGHT, Layout.GRID)},
})
# İsteğe bağlı alanı boş slaytın rolü: yalnız başlık rolüne düşen alt başlık / ikinci metin, boş role düşen başlık
SPARE_ROLES: Mapping[Layout, TemplateRole] = MappingProxyType({
    Layout.COVER: TemplateRole.TITLE_ONLY, Layout.SECTION: TemplateRole.TITLE_ONLY,
    Layout.CLOSING: TemplateRole.TITLE_ONLY, Layout.HIGHLIGHT: TemplateRole.BLANK, Layout.GRID: TemplateRole.BLANK,
})


@dataclass(frozen=True, kw_only=True)
class SlidePlan:
    """Denetlenmiş slaytın çizim planı: şablon rolü, yer tutucu metinleri ve ızgara blokları."""
    layout: Layout
    role: TemplateRole
    title: str | None
    subtitle: str | None = None
    blocks: tuple[Block, ...] = ()
    notes: str | None = None


Expansion = tuple[str | None, str | None, tuple[Block, ...]]      # (başlık, alt başlık, bloklar)


def _bullets(col: int, span: int, bullets: tuple[str, ...], heading: str | None = None) -> BulletsBlock:
    return BulletsBlock(kind=BlockKind.BULLETS, col=col, span=span, row=1, heading=heading, bullets=bullets)


def _title_slide(at: str, title: str, subtitle: str | None) -> Expansion:
    check_text(f"{at}.title", title, TITLE_MAX)
    check_optional(f"{at}.subtitle", subtitle, SUBTITLE_MAX)
    return title, subtitle, ()


def _title_bullets(at: str, slide: TitleBulletsSlide) -> Expansion:
    check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
    check_bullets(f"{at}.bullets", slide.vars.bullets)
    return slide.vars.title, None, (_bullets(1, GRID_COLUMNS, slide.vars.bullets),)


def _columns(at: str, slide: TwoColumnSlide | ComparisonSlide) -> Expansion:
    check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
    required = isinstance(slide, ComparisonSlide)
    check_column(f"{at}.left", slide.vars.left, heading_required=required)
    check_column(f"{at}.right", slide.vars.right, heading_required=required)
    half = GRID_COLUMNS // 2
    left, right = slide.vars.left, slide.vars.right
    return slide.vars.title, None, (_bullets(1, half, left.bullets, left.heading),
                                    _bullets(half + 1, half, right.bullets, right.heading))


def _chart(at: str, slide: ChartSlide | ChartTextSlide) -> Expansion:
    check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
    check_chart(f"{at}.chart", slide.vars.chart)
    if isinstance(slide, ChartSlide):
        return slide.vars.title, None, (ChartBlock(kind=BlockKind.CHART, col=1, span=GRID_COLUMNS, row=1,
                                                   chart=slide.vars.chart),)
    check_bullets(f"{at}.bullets", slide.vars.bullets, SIDE_BULLETS_MAX)
    return slide.vars.title, None, (
        ChartBlock(kind=BlockKind.CHART, col=1, span=CHART_SIDE_SPAN, row=1, chart=slide.vars.chart),
        _bullets(CHART_SIDE_SPAN + 1, GRID_COLUMNS - CHART_SIDE_SPAN, slide.vars.bullets))


def _kpis(at: str, slide: KpisSlide) -> Expansion:
    check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
    check_count(f"{at}.kpis", len(slide.vars.kpis), KPIS_MIN, KPIS_MAX, "KPI kartı")
    for i, kpi in enumerate(slide.vars.kpis):
        check_kpi(f"{at}.kpis[{i}]", kpi)
    return slide.vars.title, None, tuple(
        KpiBlock(kind=BlockKind.KPI, col=col, span=span, row=1, kpi=kpi)
        for (col, span), kpi in zip(equal_row(len(slide.vars.kpis)), slide.vars.kpis, strict=True))


def _table(at: str, slide: TableSlide) -> Expansion:
    check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
    check_table(f"{at}.table", slide.vars.table)
    return slide.vars.title, None, (TableBlock(kind=BlockKind.TABLE, col=1, span=GRID_COLUMNS, row=1,
                                               table=slide.vars.table),)


def _timeline(at: str, slide: TimelineSlide) -> Expansion:
    check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
    check_count(f"{at}.steps", len(slide.vars.steps), STEPS_MIN, STEPS_MAX, "adım")
    for i, step in enumerate(slide.vars.steps):
        check_text(f"{at}.steps[{i}].label", step.label, STEP_LABEL_MAX)
        check_text(f"{at}.steps[{i}].text", step.text, STATEMENT_MAX)
    return slide.vars.title, None, tuple(
        _bullets(col, span, (step.text,), step.label)
        for (col, span), step in zip(equal_row(len(slide.vars.steps)), slide.vars.steps, strict=True))


def _highlight(at: str, slide: HighlightSlide) -> Expansion:
    v = slide.vars
    check_optional(f"{at}.title", v.title, TITLE_MAX)
    check_text(f"{at}.statement", v.statement, STATEMENT_MAX)
    check_optional(f"{at}.text", v.text, TEXT_MAX)
    check_optional(f"{at}.source", v.source, KPI_LABEL_MAX)
    quote = QuoteBlock(kind=BlockKind.QUOTE, col=HIGHLIGHT_COL, span=HIGHLIGHT_SPAN, row=1, text=v.statement,
                       source=v.source)
    if v.text is None:
        return v.title, None, (quote,)
    return v.title, None, (quote, TextBlock(kind=BlockKind.TEXT, col=HIGHLIGHT_COL, span=HIGHLIGHT_SPAN, row=2,
                                            text=v.text))


def _grid(path: str, slide: GridSlide) -> Expansion:
    check_optional(f"{path}.title", slide.title, TITLE_MAX)
    for i, block in enumerate(slide.blocks):
        check_block_content(f"{path}.blocks[{i}]", block)
    return slide.title, None, slide.blocks


def _text_layouts(at: str, slide: Slide) -> Expansion | None:
    match slide:
        case CoverSlide() | SectionSlide():
            return _title_slide(at, slide.vars.title, slide.vars.subtitle)
        case ClosingSlide():
            check_text(f"{at}.title", slide.vars.title, TITLE_MAX)
            check_optional(f"{at}.text", slide.vars.text, SUBTITLE_MAX)
            return slide.vars.title, slide.vars.text, ()
        case TitleBulletsSlide():
            return _title_bullets(at, slide)
        case TwoColumnSlide() | ComparisonSlide():
            return _columns(at, slide)
        case HighlightSlide():
            return _highlight(at, slide)
        case _:
            return None


def _data_layouts(path: str, slide: Slide) -> Expansion:
    at = f"{path}.vars"
    match slide:
        case ChartSlide() | ChartTextSlide():
            return _chart(at, slide)
        case KpisSlide():
            return _kpis(at, slide)
        case TableSlide():
            return _table(at, slide)
        case TimelineSlide():
            return _timeline(at, slide)
        case GridSlide():
            return _grid(path, slide)
        case _:
            raise DeckError(f"{path}.layout", "Bilinmeyen yerleşim.")


def _role(layout: Layout, title: str | None, subtitle: str | None) -> TemplateRole:
    spare = SPARE_ROLES.get(layout)
    empty = title is None if spare == TemplateRole.BLANK else subtitle is None
    return spare if spare is not None and empty else ROLES[layout]


def expand(path: str, slide: Slide) -> SlidePlan:
    """Slaytın değişkenlerini ve ızgarasını denetler, çizim planına açar; ihlal `DeckError`."""
    found = _text_layouts(f"{path}.vars", slide)
    title, subtitle, blocks = found if found is not None else _data_layouts(path, slide)
    if blocks:
        check_blocks(f"{path}.blocks" if isinstance(slide, GridSlide) else f"{path}.vars", blocks)
    return SlidePlan(layout=slide.layout, role=_role(slide.layout, title, subtitle), title=title, subtitle=subtitle,
                     blocks=blocks, notes=slide.notes)
