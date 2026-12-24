"""Grafik veri biçimi `ChartSpec` sürüm 1 (SM, ADR-108 madde 3): sohbetteki `hisar-chart` bloğu (Recharts) ile sunum
grafiğinin (PowerPoint'in yerel grafiği, `XL_CHART_TYPE`) ortak biçimi. Yalnızca iki tarafın da çizebildiği türler.

Yalnızca stdlib tipleri (sözleşme kuralı, SM teslim notu 3). Yapı doğrulaması ve JSON şeması izin verilen katmanda bu
tiplerden kurulur (`pydantic.TypeAdapter`, JSON yolunda `strict=True`: metin sayıya çevrilmez); aralık, sınır ve
formül enjeksiyonu denetimi `modules.docgen.domain`'de. Tavanlar bu dosyada tek yerde: sohbet şeması (zod) da aynı
değerleri kullanır (ortak örnek kümesi testi).

İki veri biçimi: kategorili türler (`CategoryChart`: kategori ekseni + seri başına bir değer dizisi) ve dağılım
(`ScatterChart`: seri başına sayısal x / y noktaları; PowerPoint `XyChartData`).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

CHART_SCHEMA_VERSION = 1

CHART_CATEGORIES_MAX = 24        # kategori ekseni başına (sohbette de okunur kalan sayı)
CHART_SERIES_MAX = 6             # seri başına renk ayrımı (tema renkleri altı vurgu rengi)
CHART_POINTS_MAX = 200           # dağılım serisi başına nokta
CHART_TEXT_MAX = 80              # kategori, seri adı ve birim metni
CHART_TITLE_MAX = 120


class ChartType(StrEnum):
    """Tür adları İngilizce (göç 0108 kuralı); karşılıkları Recharts ve `XL_CHART_TYPE`'ta."""
    COLUMN = "column"
    BAR = "bar"
    STACKED_COLUMN = "stacked_column"
    LINE = "line"
    AREA = "area"
    PIE = "pie"
    DOUGHNUT = "doughnut"
    SCATTER = "scatter"


CategoryType = Literal[ChartType.COLUMN, ChartType.BAR, ChartType.STACKED_COLUMN, ChartType.LINE, ChartType.AREA,
                       ChartType.PIE, ChartType.DOUGHNUT]          # kategorili türler (dağılım hariç)
PIE_TYPES = frozenset({ChartType.PIE, ChartType.DOUGHNUT})          # tek seri


class NumberFormat(StrEnum):
    """Sayı biçimi değer kümesi (serbest metin değil, security koşul 1). Sunumda Excel biçim koduna, sohbette
    `Intl.NumberFormat` seçeneğine eşlenir; eşleme her tarafta sabit tablodur."""
    NUMBER = "number"              # binlik ayırıcılı, kesir olduğu gibi
    INTEGER = "integer"            # binlik ayırıcılı, kesirsiz
    DECIMAL = "decimal"            # iki kesir basamağı
    PERCENT = "percent"            # değer oran (0,25 → %25)
    CURRENCY_TRY = "currency_try"  # Türk lirası


@dataclass(frozen=True, kw_only=True)
class Series:
    """Kategorili grafikte bir seri: `values` kategori sırasıyla, kategori sayısı kadar, yalnızca sonlu sayı."""
    name: str
    values: tuple[float, ...]


@dataclass(frozen=True, kw_only=True)
class CategoryChart:
    """Sütun, çubuk, yığılmış sütun, çizgi, alan, pasta, halka. Pasta ve halka tek seri alır."""
    schema_version: Literal[1]
    type: CategoryType
    title: str | None = None
    categories: tuple[str, ...]
    series: tuple[Series, ...]
    unit: str | None = None
    number_format: NumberFormat = NumberFormat.NUMBER


@dataclass(frozen=True, kw_only=True)
class XYPoint:
    x: float
    y: float


@dataclass(frozen=True, kw_only=True)
class ScatterSeries:
    """Dağılım serisi: sayısal x / y noktaları (kategori ekseni yok)."""
    name: str
    points: tuple[XYPoint, ...]


@dataclass(frozen=True, kw_only=True)
class ScatterChart:
    """Dağılım grafiği; `number_format` iki eksene de uygulanır."""
    schema_version: Literal[1]
    type: Literal[ChartType.SCATTER]
    title: str | None = None
    series: tuple[ScatterSeries, ...]
    unit: str | None = None
    number_format: NumberFormat = NumberFormat.NUMBER


ChartSpec = CategoryChart | ScatterChart
