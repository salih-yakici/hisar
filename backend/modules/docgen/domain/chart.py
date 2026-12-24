"""`ChartSpec` sürüm 1 denetimi (sınır, sayı ve formül enjeksiyonu; security koşul 1). Yapı (tür, alan tipi) taşıma
katmanında sözleşme tiplerinden doğrulanır; burada tipli değerin anlamı denetlenir. Sohbet bloğu (`hisar-chart`) aynı
tavanları uygular (ortak örnek kümesi)."""
from __future__ import annotations

import math

from modules.docgen.contract import (
    CHART_CATEGORIES_MAX,
    CHART_POINTS_MAX,
    CHART_SCHEMA_VERSION,
    CHART_SERIES_MAX,
    CHART_TEXT_MAX,
    CHART_TITLE_MAX,
    PIE_TYPES,
    CategoryChart,
    ChartSpec,
    DeckError,
    ScatterChart,
    Series,
)
from modules.docgen.domain.text import check_chart_cell, check_count, check_optional_chart_cell


def check_number(path: str, value: object) -> None:
    """Yalnızca sonlu sayı: metin, mantıksal değer, NaN ve sonsuz reddedilir (taşıma katı kipte olsa da)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise DeckError(path, "Değer sayı olmalı (metin ya da mantıksal değer değil).")
    if not math.isfinite(value):
        raise DeckError(path, "Değer sonlu bir sayı olmalı (NaN ya da sonsuz değil).")


def check_chart(path: str, chart: ChartSpec) -> None:
    if chart.schema_version != CHART_SCHEMA_VERSION:
        raise DeckError(f"{path}.schema_version", f"Grafik şema sürümü {CHART_SCHEMA_VERSION} olmalı.")
    check_optional_chart_cell(f"{path}.title", chart.title, CHART_TITLE_MAX)
    check_optional_chart_cell(f"{path}.unit", chart.unit, CHART_TEXT_MAX)
    if isinstance(chart, ScatterChart):
        _check_scatter(path, chart)
    else:
        _check_categories(path, chart)


def _check_categories(path: str, chart: CategoryChart) -> None:
    check_count(f"{path}.categories", len(chart.categories), 1, CHART_CATEGORIES_MAX, "kategori")
    for i, name in enumerate(chart.categories):
        check_chart_cell(f"{path}.categories[{i}]", name, CHART_TEXT_MAX)
    if len(set(chart.categories)) != len(chart.categories):
        raise DeckError(f"{path}.categories", "Kategori adları birbirinden farklı olmalı.")
    most = 1 if chart.type in PIE_TYPES else CHART_SERIES_MAX
    check_count(f"{path}.series", len(chart.series), 1, most, "seri")
    for i, series in enumerate(chart.series):
        _check_series(f"{path}.series[{i}]", series, len(chart.categories))


def _check_series(path: str, series: Series, categories: int) -> None:
    check_chart_cell(f"{path}.name", series.name, CHART_TEXT_MAX)
    if len(series.values) != categories:
        raise DeckError(f"{path}.values", f"Her kategori için bir değer olmalı ({categories} kategori, "
                                          f"{len(series.values)} değer).")
    for i, value in enumerate(series.values):
        check_number(f"{path}.values[{i}]", value)


def _check_scatter(path: str, chart: ScatterChart) -> None:
    check_count(f"{path}.series", len(chart.series), 1, CHART_SERIES_MAX, "seri")
    for i, series in enumerate(chart.series):
        check_chart_cell(f"{path}.series[{i}].name", series.name, CHART_TEXT_MAX)
        check_count(f"{path}.series[{i}].points", len(series.points), 1, CHART_POINTS_MAX, "nokta")
        for j, point in enumerate(series.points):
            check_number(f"{path}.series[{i}].points[{j}].x", point.x)
            check_number(f"{path}.series[{i}].points[{j}].y", point.y)
