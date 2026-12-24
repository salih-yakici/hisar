"""Slaytın çizim kutuları (SM): denetlenmiş planın (`SlidePlan`) bloklarını şablon düzeninin gövde kutusundaki 12
sütunlu ızgaraya yerleştirir. python-pptx çizimi ve HTML önizleme yalnızca bu listeyi kullanır; iki çıktının kutu
geometrisi bu yüzden eşittir (adım 6 testi).

KPI kartı ve alıntı iki kutuya bölünür (değer / etiket, söz / kaynak): her kutunun yazı boyutu ayrı sığdırılır.
Başlık + gövde rolünde (yalnızca başlık + maddeler) maddeler şablonun içerik yer tutucusuna yazılır: kutusu gövde
kutusudur (ızgarada 12 sütunluk tek blok aynı kutuyu verir).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from modules.docgen.contract import (
    Block,
    BulletsBlock,
    ChartBlock,
    KpiBlock,
    QuoteBlock,
    TableBlock,
    TextBlock,
)
from modules.docgen.domain.catalog import SlidePlan, TemplateRole
from modules.docgen.domain.grid import Box, block_boxes
from modules.docgen.domain.layout import TemplateLayout

KPI_VALUE_SHARE = 0.6                # kartın üst kısmı değer, kalanı etiket (+ not)
QUOTE_SHARE = 0.75                   # sözün altında kaynak


class Part(StrEnum):
    """Çizilen kutunun türü (yazı boyutu üst sınırı ve önizleme sınıfı buna göre)."""
    TITLE = "title"                  # şablonun başlık yer tutucusu
    SUBTITLE = "subtitle"            # kapak alt başlığı / bölüm ve kapanış metni (ikinci yer tutucu)
    BODY = "body"                    # başlık + gövde rolünün içerik yer tutucusu (maddeler)
    TEXT = "text"
    BULLETS = "bullets"
    CHART = "chart"
    TABLE = "table"
    KPI_VALUE = "kpi_value"
    KPI_LABEL = "kpi_label"
    QUOTE = "quote"
    SOURCE = "source"


PLACEHOLDER_PARTS = frozenset({Part.TITLE, Part.SUBTITLE, Part.BODY})


@dataclass(frozen=True, kw_only=True)
class Drawn:
    """Çizilecek kutu: tür, EMU kutusu, metin satırları (madde / paragraf) ve grafik / tablo bloğu."""
    part: Part
    box: Box
    lines: tuple[str, ...] = ()
    heading: str | None = None
    block: Block | None = None


def _split(box: Box, share: float) -> tuple[Box, Box]:
    top = round(box.cy * share)
    return Box(box.x, box.y, box.cx, top), Box(box.x, box.y + top, box.cx, box.cy - top)


def _block(block: Block, box: Box) -> list[Drawn]:
    match block:
        case TextBlock():
            return [Drawn(part=Part.TEXT, box=box, lines=(block.text,))]
        case BulletsBlock():
            return [Drawn(part=Part.BULLETS, box=box, lines=block.bullets, heading=block.heading)]
        case ChartBlock():
            return [Drawn(part=Part.CHART, box=box, block=block)]
        case TableBlock():
            return [Drawn(part=Part.TABLE, box=box, block=block)]
        case KpiBlock():
            value, label = _split(box, KPI_VALUE_SHARE)
            lines = (block.kpi.label,) if block.kpi.note is None else (block.kpi.label, block.kpi.note)
            return [Drawn(part=Part.KPI_VALUE, box=value, lines=(block.kpi.value,)),
                    Drawn(part=Part.KPI_LABEL, box=label, lines=lines)]
        case QuoteBlock():
            if block.source is None:
                return [Drawn(part=Part.QUOTE, box=box, lines=(block.text,))]
            quote, source = _split(box, QUOTE_SHARE)
            return [Drawn(part=Part.QUOTE, box=quote, lines=(block.text,)),
                    Drawn(part=Part.SOURCE, box=source, lines=(block.source,))]


def _placeholders(plan: SlidePlan, layout: TemplateLayout) -> list[Drawn]:
    boxes = layout.boxes.get(plan.role)
    found: list[Drawn] = []
    if boxes is None:
        return found
    if plan.title is not None and boxes.title is not None:
        found.append(Drawn(part=Part.TITLE, box=boxes.title, lines=(plan.title,)))
    if plan.subtitle is not None and boxes.text is not None:
        found.append(Drawn(part=Part.SUBTITLE, box=boxes.text, lines=(plan.subtitle,)))
    return found


def slide_parts(plan: SlidePlan, layout: TemplateLayout) -> tuple[Drawn, ...]:
    """Slaytın yer tutucu metinleri ve blok kutuları (çizim sırasıyla)."""
    drawn = _placeholders(plan, layout)
    if plan.role == TemplateRole.TITLE_BODY and len(plan.blocks) == 1 and isinstance(plan.blocks[0], BulletsBlock):
        return (*drawn, Drawn(part=Part.BODY, box=layout.body, lines=plan.blocks[0].bullets))
    if plan.blocks:
        for block, box in zip(plan.blocks, block_boxes(layout.body, plan.blocks), strict=True):
            drawn.extend(_block(block, box))
    return tuple(drawn)
