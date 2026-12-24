"""Yerel PowerPoint grafiği (SM, ADR-108 madde 3): `ChartSpec` → `add_chart` + `CategoryChartData` / `XyChartData`.
Veri gömülü `.xlsx`'e yazılır (python-pptx → XlsxWriter); kategori ve seri adları domain'de formül başlangıcına karşı
denetlenmiştir (security koşul 1), sayı biçimi değer kümesinden sabit Excel koduna eşlenir (serbest metin yok).

python-pptx'in grafik nesneleri tip bilgisi taşımıyor (`add_chart` grafik çerçevesi döner, açıklaması `Chart` der):
kullanılan yüzey aşağıdaki protokollerle tiplenir.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Protocol, cast

from pptx.chart.data import CategoryChartData, ChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.slide import Slide
from pptx.text.text import TextFrame
from pptx.util import Emu

from modules.docgen.contract import ChartBlock, ChartType, NumberFormat, ScatterChart
from modules.docgen.domain.grid import Box

CHART_TYPES: Mapping[ChartType, XL_CHART_TYPE] = MappingProxyType({
    ChartType.COLUMN: XL_CHART_TYPE.COLUMN_CLUSTERED, ChartType.BAR: XL_CHART_TYPE.BAR_CLUSTERED,
    ChartType.STACKED_COLUMN: XL_CHART_TYPE.COLUMN_STACKED, ChartType.LINE: XL_CHART_TYPE.LINE_MARKERS,
    ChartType.AREA: XL_CHART_TYPE.AREA, ChartType.PIE: XL_CHART_TYPE.PIE, ChartType.DOUGHNUT: XL_CHART_TYPE.DOUGHNUT,
    ChartType.SCATTER: XL_CHART_TYPE.XY_SCATTER,
})
NUMBER_FORMATS: Mapping[NumberFormat, str] = MappingProxyType({
    NumberFormat.NUMBER: "General", NumberFormat.INTEGER: "#,##0", NumberFormat.DECIMAL: "#,##0.00",
    NumberFormat.PERCENT: "0%", NumberFormat.CURRENCY_TRY: '#,##0.00 "₺"',
})
PIE_CHARTS = frozenset({ChartType.PIE, ChartType.DOUGHNUT})


class _Titled(Protocol):
    @property
    def text_frame(self) -> TextFrame: ...


class _Legend(Protocol):
    position: XL_LEGEND_POSITION
    include_in_layout: bool


class _NumberFormatted(Protocol):
    number_format: str
    number_format_is_linked: bool


class _Plot(Protocol):
    has_data_labels: bool

    @property
    def data_labels(self) -> _NumberFormatted: ...


class _Axis(Protocol):
    has_title: bool

    @property
    def tick_labels(self) -> _NumberFormatted: ...
    @property
    def axis_title(self) -> _Titled: ...


class _Chart(Protocol):
    has_title: bool
    has_legend: bool

    @property
    def chart_title(self) -> _Titled: ...
    @property
    def legend(self) -> _Legend: ...
    @property
    def plots(self) -> Sequence[_Plot]: ...
    @property
    def value_axis(self) -> _Axis: ...


class _ChartFrame(Protocol):
    @property
    def chart(self) -> _Chart: ...


class _XySeries(Protocol):
    def add_data_point(self, x: float, y: float) -> object: ...


class _XyData(Protocol):
    def add_series(self, name: str) -> _XySeries: ...


class _CategoryData(Protocol):
    categories: Sequence[str]

    def add_series(self, name: str, values: Sequence[float]) -> object: ...


def _data(block: ChartBlock, code: str) -> ChartData:
    spec = block.chart
    if isinstance(spec, ScatterChart):
        xy = XyChartData(number_format=code)
        typed = cast(_XyData, xy)
        for series in spec.series:
            points = typed.add_series(series.name)
            for p in series.points:
                points.add_data_point(p.x, p.y)
        return cast(ChartData, xy)
    categories = CategoryChartData(number_format=code)
    typed_categories = cast(_CategoryData, categories)
    typed_categories.categories = list(spec.categories)
    for series in spec.series:
        typed_categories.add_series(series.name, list(series.values))
    return cast(ChartData, categories)


def add_chart(slide: Slide, block: ChartBlock, box: Box) -> None:
    spec = block.chart
    code = NUMBER_FORMATS[spec.number_format]
    frame = cast(_ChartFrame, slide.shapes.add_chart(CHART_TYPES[spec.type], Emu(box.x), Emu(box.y), Emu(box.cx),
                                                     Emu(box.cy), _data(block, code)))
    chart = frame.chart
    chart.has_title = spec.title is not None
    if spec.title is not None:
        chart.chart_title.text_frame.text = spec.title
    pie = spec.type in PIE_CHARTS
    chart.has_legend = pie or len(spec.series) > 1
    if chart.has_legend:
        chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
    if pie:
        plot = chart.plots[0]
        plot.has_data_labels = True
        plot.data_labels.number_format, plot.data_labels.number_format_is_linked = code, False
        return
    axis = chart.value_axis
    axis.tick_labels.number_format, axis.tick_labels.number_format_is_linked = code, False
    if spec.unit:
        axis.has_title = True
        axis.axis_title.text_frame.text = spec.unit
