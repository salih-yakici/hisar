"""Sunum yapısı `Deck` sürüm 1 (SM, ADR-108 madde 2): model yapıyı verir, motor çizer. Slayt ya çekirdek yerleşim
kataloğundan bir yerleşim + değişkenleri (`layout` + `vars`), ya da 12 sütunlu serbest ızgara (`layout: grid` +
`blocks`). Konuşmacı notu isteğe bağlı.

Yalnızca stdlib tipleri (sözleşme kuralı, SM teslim notu 3): yapı doğrulaması ve modele verilen JSON şeması izin
verilen katmanda bu tiplerden kurulur (`pydantic.TypeAdapter(Deck)`, JSON yolunda `strict=True`); sayı, uzunluk,
ızgara ve formül enjeksiyonu denetimi `modules.docgen.domain.check_deck`'te. Geçersiz yapı HTTP kodu değil, modele
Türkçe araç hatasıdır (`DeckError`: yol + neden).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal
from uuid import UUID

from modules.docgen.contract.chart import ChartSpec

DECK_SCHEMA_VERSION = 1
DEFAULT_TEMPLATE = "default"         # kurumun varsayılan şablonu; yoksa Hisar şablonu (kabul 1)


class Layout(StrEnum):
    """Çekirdek 12 yerleşim (K3) ve serbest ızgara. Katalog genişletmesi yalnızca katalog verisi ve testi."""
    COVER = "cover"                      # kapak
    SECTION = "section"                  # bölüm
    TITLE_BULLETS = "title_bullets"      # başlık + maddeler
    TWO_COLUMN = "two_column"            # iki sütun
    COMPARISON = "comparison"            # karşılaştırma (iki başlıklı sütun)
    CHART = "chart"                      # tam grafik
    CHART_TEXT = "chart_text"            # grafik + yorum
    KPIS = "kpis"                        # KPI kartları (2–4)
    TABLE = "table"                      # tablo
    TIMELINE = "timeline"                # zaman çizelgesi
    HIGHLIGHT = "highlight"              # öne çıkan sayı / alıntı
    CLOSING = "closing"                  # kapanış
    GRID = "grid"                        # 12 sütunlu serbest ızgara


class BlockKind(StrEnum):
    TEXT = "text"
    BULLETS = "bullets"
    CHART = "chart"
    TABLE = "table"
    KPI = "kpi"
    QUOTE = "quote"


class DeckError(Exception):
    """Geçersiz sunum yapısı: modele Türkçe araç hatası olarak döner, koşu sürer (plan adım 10). `path` JSON yoludur
    (`slides[2].vars.chart.categories[0]`); metin içeriği iletiye konmaz."""

    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"{path}: {reason}" if path else reason)
        self.path = path
        self.reason = reason


# --- Ortak parçalar -----------------------------------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class Column:
    """Sütun: isteğe bağlı başlık + maddeler (karşılaştırmada başlık zorunlu)."""
    heading: str | None = None
    bullets: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class Kpi:
    """KPI kartı: `value` gösterildiği gibi metin ("%12", "4,2 mn TL"), `label` ne olduğu."""
    value: str
    label: str
    note: str | None = None


@dataclass(frozen=True, kw_only=True)
class Table:
    """Tablo: başlık satırı + satırlar; her satır başlık kadar hücre."""
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True, kw_only=True)
class TimelineStep:
    label: str                           # ör. "2025 Ç1"
    text: str


# --- Katalog yerleşimlerinin değişkenleri -------------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class CoverVars:
    title: str
    subtitle: str | None = None


@dataclass(frozen=True, kw_only=True)
class SectionVars:
    title: str
    subtitle: str | None = None


@dataclass(frozen=True, kw_only=True)
class TitleBulletsVars:
    title: str
    bullets: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class TwoColumnVars:
    title: str
    left: Column
    right: Column


@dataclass(frozen=True, kw_only=True)
class ComparisonVars:
    title: str
    left: Column
    right: Column


@dataclass(frozen=True, kw_only=True)
class ChartVars:
    title: str
    chart: ChartSpec


@dataclass(frozen=True, kw_only=True)
class ChartTextVars:
    title: str
    chart: ChartSpec
    bullets: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class KpisVars:
    title: str
    kpis: tuple[Kpi, ...]


@dataclass(frozen=True, kw_only=True)
class TableVars:
    title: str
    table: Table


@dataclass(frozen=True, kw_only=True)
class TimelineVars:
    title: str
    steps: tuple[TimelineStep, ...]


@dataclass(frozen=True, kw_only=True)
class HighlightVars:
    """Öne çıkan sayı ya da alıntı: `statement` büyük yazılır; `source` alıntının sahibi ya da sayının kaynağı."""
    title: str | None = None
    statement: str
    text: str | None = None
    source: str | None = None


@dataclass(frozen=True, kw_only=True)
class ClosingVars:
    title: str
    text: str | None = None


# --- Slaytlar (`layout` ayırıcı) ----------------------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class CoverSlide:
    layout: Literal[Layout.COVER]
    vars: CoverVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class SectionSlide:
    layout: Literal[Layout.SECTION]
    vars: SectionVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class TitleBulletsSlide:
    layout: Literal[Layout.TITLE_BULLETS]
    vars: TitleBulletsVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class TwoColumnSlide:
    layout: Literal[Layout.TWO_COLUMN]
    vars: TwoColumnVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class ComparisonSlide:
    layout: Literal[Layout.COMPARISON]
    vars: ComparisonVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class ChartSlide:
    layout: Literal[Layout.CHART]
    vars: ChartVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class ChartTextSlide:
    layout: Literal[Layout.CHART_TEXT]
    vars: ChartTextVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class KpisSlide:
    layout: Literal[Layout.KPIS]
    vars: KpisVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class TableSlide:
    layout: Literal[Layout.TABLE]
    vars: TableVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class TimelineSlide:
    layout: Literal[Layout.TIMELINE]
    vars: TimelineVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class HighlightSlide:
    layout: Literal[Layout.HIGHLIGHT]
    vars: HighlightVars
    notes: str | None = None


@dataclass(frozen=True, kw_only=True)
class ClosingSlide:
    layout: Literal[Layout.CLOSING]
    vars: ClosingVars
    notes: str | None = None


# --- Serbest ızgara -----------------------------------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class TextBlock:
    """Izgara bloğu: `col` başlangıç sütunu (1–12), `span` genişlik (sütun), `row` satır (1'den)."""
    kind: Literal[BlockKind.TEXT]
    col: int
    span: int
    row: int
    text: str


@dataclass(frozen=True, kw_only=True)
class BulletsBlock:
    kind: Literal[BlockKind.BULLETS]
    col: int
    span: int
    row: int
    heading: str | None = None
    bullets: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class ChartBlock:
    kind: Literal[BlockKind.CHART]
    col: int
    span: int
    row: int
    chart: ChartSpec


@dataclass(frozen=True, kw_only=True)
class TableBlock:
    kind: Literal[BlockKind.TABLE]
    col: int
    span: int
    row: int
    table: Table


@dataclass(frozen=True, kw_only=True)
class KpiBlock:
    kind: Literal[BlockKind.KPI]
    col: int
    span: int
    row: int
    kpi: Kpi


@dataclass(frozen=True, kw_only=True)
class QuoteBlock:
    kind: Literal[BlockKind.QUOTE]
    col: int
    span: int
    row: int
    text: str
    source: str | None = None


Block = TextBlock | BulletsBlock | ChartBlock | TableBlock | KpiBlock | QuoteBlock


@dataclass(frozen=True, kw_only=True)
class GridSlide:
    """Serbest ızgara: başlık şablonun başlık yer tutucusuna, bloklar gövde kutusundaki 12 sütunlu ızgaraya."""
    layout: Literal[Layout.GRID]
    title: str | None = None
    blocks: tuple[Block, ...]
    notes: str | None = None


Slide = (CoverSlide | SectionSlide | TitleBulletsSlide | TwoColumnSlide | ComparisonSlide | ChartSlide | ChartTextSlide
         | KpisSlide | TableSlide | TimelineSlide | HighlightSlide | ClosingSlide | GridSlide)


@dataclass(frozen=True, kw_only=True)
class Deck:
    """Sunum: `template` kurumun varsayılanı (`"default"`) ya da kurum şablonunun kimliği; başka değer yok."""
    schema_version: Literal[1]
    title: str
    template: UUID | Literal["default"] = DEFAULT_TEMPLATE
    slides: tuple[Slide, ...]
