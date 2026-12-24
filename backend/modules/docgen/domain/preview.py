"""HTML önizleme (SM, ADR-108 madde 6): çizimle aynı kutulardan (`drawing.slide_parts`) tek dosya HTML + satır içi CSS.
A2'de saklanmaz ve portala çıkmaz (security koşul 13); tüketici A3 öz denetimi.

Güvenlik: her metin `html.escape` ile kaçışlı; dış kaynak yok (bağlantı, `src`, `url(`, `@import`, betik yok); renk
yalnızca şablon envanterinin RRGGBB değeri (biçim denetimli). Kutunun EMU değerleri `data-emu`'da (geometri eşitliği
testi), konumu slayda göre yüzde.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from html import escape

from modules.docgen.contract import ChartBlock, ScatterChart, TableBlock
from modules.docgen.domain.catalog import SlidePlan
from modules.docgen.domain.drawing import Drawn, Part, slide_parts
from modules.docgen.domain.grid import Box
from modules.docgen.domain.layout import TemplateLayout

_HEX = re.compile(r"[0-9A-Fa-f]{6}")
_STYLE = """
body{margin:0;background:#eee;font-family:sans-serif}
.slide{position:relative;width:960px;margin:16px auto;background:#fff;overflow:hidden}
.shape{position:absolute;box-sizing:border-box;overflow:hidden;font-size:14px;line-height:1.2}
.title{font-size:28px}.subtitle{font-size:18px}.kpi_value{font-size:32px;font-weight:bold}
.quote{font-size:24px;font-style:italic}.source{font-size:12px}
.chart,.table{border:1px solid #ccc}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:2px}
ul{margin:0;padding-left:1.2em}
""".strip()


def _pct(value: int, whole: int) -> str:
    return f"{value * 100 / whole:.4f}%"


def _position(box: Box, slide: Box) -> str:
    return (f"left:{_pct(box.x, slide.cx)};top:{_pct(box.y, slide.cy)};"
            f"width:{_pct(box.cx, slide.cx)};height:{_pct(box.cy, slide.cy)}")


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in header)
    body = "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def _chart(block: ChartBlock) -> str:
    chart = block.chart
    caption = f"<div>{escape(chart.title)}</div>" if chart.title else ""
    if isinstance(chart, ScatterChart):
        rows = [[s.name, f"{p.x:g}", f"{p.y:g}"] for s in chart.series for p in s.points]
        return caption + _table(["Seri", "x", "y"], rows)
    rows = [[s.name, *(f"{v:g}" for v in s.values)] for s in chart.series]
    return caption + _table(["", *chart.categories], rows)


def _content(drawn: Drawn) -> str:
    match drawn.block:
        case ChartBlock():
            return _chart(drawn.block)
        case TableBlock():
            return _table(drawn.block.table.header, drawn.block.table.rows)
        case _:
            pass
    heading = f"<strong>{escape(drawn.heading)}</strong>" if drawn.heading else ""
    if drawn.part in (Part.BULLETS, Part.BODY):
        return heading + "<ul>" + "".join(f"<li>{escape(line)}</li>" for line in drawn.lines) + "</ul>"
    return heading + "".join(f"<div>{escape(line)}</div>" for line in drawn.lines)


def _shape(drawn: Drawn, slide: Box) -> str:
    b = drawn.box
    return (f'<div class="shape {drawn.part.value}" data-part="{drawn.part.value}" '
            f'data-emu="{b.x},{b.y},{b.cx},{b.cy}" style="{_position(b, slide)}">{_content(drawn)}</div>')


def preview_html(title: str, layout: TemplateLayout, plans: Sequence[SlidePlan]) -> str:
    """Denetlenmiş planların önizlemesi; slayt oranı şablondan."""
    slide = layout.slide
    accent = layout.colors.get("accent1", "")
    border = f"border-top:4px solid #{accent};" if _HEX.fullmatch(accent) else ""
    sections: list[str] = []
    for i, plan in enumerate(plans):
        shapes = "".join(_shape(d, slide) for d in slide_parts(plan, layout))
        sections.append(f'<section class="slide" data-slide="{i + 1}" data-layout="{plan.layout.value}" '
                        f'style="aspect-ratio:{slide.cx}/{slide.cy};{border}">{shapes}</section>')
    return ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
            f"<title>{escape(title)}</title><style>{_STYLE}</style></head><body>{''.join(sections)}</body></html>")
