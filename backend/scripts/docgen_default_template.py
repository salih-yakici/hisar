"""Hisar varsayılan sunum şablonunu üretir (SM, kabul 1): kurumun şablonu yoksa sunumlar bununla çizilir.

  python -m scripts.docgen_default_template     modules/docgen/assets/hisar-default.pptx'i yeniden yazar

Kaynak python-pptx'in kendi varsayılan şablonu (MIT; Office teması, 11 yerleşim, slaytsız). Yalnızca açık API: slayt
16:9'a genişletilir, asıl slaydın ve yerleşimlerin yer tutucuları yatayda aynı oranda ölçeklenir (önce yerleşimler:
miras aldıkları değer ölçeklenip yazılır, sonra asıl slayt), belge özellikleri yazılır. Çıktı docgen-service'te
kurum şablonlarıyla aynı denetimden geçer (izin listesi ve envanter; `tests/modules/docgen`).
"""
from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, cast

from pptx import Presentation
from pptx.util import Emu

OUTPUT = Path(__file__).resolve().parents[1] / "modules" / "docgen" / "assets" / "hisar-default.pptx"
WIDE = 12_192_000                     # 16:9 (13,333 inç); yükseklik 6 858 000 aynı kalır
FIXED_TIME = datetime(2026, 12, 18, tzinfo=UTC)


class _Width(Protocol):
    @property
    def slide_width(self) -> int: ...


def build() -> bytes:
    prs = Presentation()
    scale = WIDE / cast(_Width, prs).slide_width
    shapes = [shape for layout in prs.slide_layouts for shape in layout.placeholders]
    shapes += list(prs.slide_master.shapes)
    for shape in shapes:
        left, top, width, height = shape.left, shape.top, shape.width, shape.height
        if left is not None and top is not None and width is not None and height is not None:
            # dördü birlikte: mirasçı yer tutucuya yazılan konum öteki alanları sıfırlamasın
            shape.left, shape.top = Emu(round(left * scale)), Emu(top)
            shape.width, shape.height = Emu(round(width * scale)), Emu(height)
    prs.slide_width = Emu(WIDE)
    props = prs.core_properties
    props.title, props.author, props.last_modified_by = "Hisar", "Hisar", "Hisar"
    props.created = props.modified = FIXED_TIME
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


if __name__ == "__main__":
    OUTPUT.write_bytes(build())
