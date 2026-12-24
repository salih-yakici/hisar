"""Sunum çizimi python-pptx ile (SM, ADR-108 madde 2): denetlenmiş planlar şablonun rol yerleşimlerine eklenir, kutular
`domain.drawing.slide_parts`'tan (HTML önizlemeyle aynı). Grafikler PowerPoint'in yerel grafiği (`add_chart`;
düzenlenebilir, veri gömülü `.xlsx`'te); grafik metinleri domain'de formül başlangıcına karşı denetlenmiştir
(security koşul 1).

Yazı boyutu: `TextFrame.fit_text` her çağrıda modüldeki ölçü dosyasıyla (`font_file=`, security koşul 8); sonra
yazı tipi adı, kalınlık ve eğiklik şablona bırakılır (yalnızca boyut yazılır). `fit_text` metni tek paragraf gibi
ölçer: paragraf sayısı tavanı (her paragraf en az bir satır, satır aralığı `LINE_SPACING`) üst sınırı daraltır; bir
sözcüğün kutuya sığmadığı boyutta `fit_text` hata verir, o zaman üst sınır düşürülür (en az `MIN_PT`).
"""
from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from types import MappingProxyType

from pptx.enum.text import PP_ALIGN
from pptx.presentation import Presentation as PptxPresentation
from pptx.shapes.placeholder import SlidePlaceholder
from pptx.slide import Slide
from pptx.text.text import TextFrame
from pptx.util import Emu, Pt

from hisar_core.images import open_image
from modules.docgen.adapters.measure_fonts import MeasureFonts
from modules.docgen.adapters.pillow_logo import clean_logo
from modules.docgen.adapters.pptx_chart import add_chart
from modules.docgen.adapters.pptx_layout import KIND_OF, TEXT_KIND, layout_of, open_presentation, template_layout
from modules.docgen.contract import ChartBlock, TableBlock
from modules.docgen.domain.catalog import SlidePlan
from modules.docgen.domain.drawing import Drawn, Part, slide_parts
from modules.docgen.domain.grid import Box
from modules.docgen.domain.inventory import PlaceholderKind
from modules.docgen.domain.layout import TemplateLayout
from modules.docgen.domain.preview import preview_html

EMU_PER_PT = 12_700
MIN_PT = 8
LINE_SPACING = 1.2
MAX_PT: Mapping[Part, int] = MappingProxyType({
    Part.TITLE: 36, Part.SUBTITLE: 24, Part.BODY: 24, Part.TEXT: 20, Part.BULLETS: 20, Part.KPI_VALUE: 40,
    Part.KPI_LABEL: 16, Part.QUOTE: 32, Part.SOURCE: 14,
})
BULLET = "• "
LOGO_SHARE, LOGO_MAX_WIDTH_SHARE, LOGO_MARGIN = 0.07, 0.2, 228_600
TABLE_MIN_PT, TABLE_MAX_PT = 9, 18
_FIT_ERRORS = (TypeError, ValueError)


def _emu(box: Box) -> tuple[Emu, Emu, Emu, Emu]:
    return Emu(box.x), Emu(box.y), Emu(box.cx), Emu(box.cy)


def _fill(frame: TextFrame, lines: Sequence[str], heading: str | None = None, bullet: str = "") -> None:
    texts = ([heading] if heading else []) + [bullet + line for line in lines]
    frame.text = texts[0] if texts else ""
    for text in texts[1:]:
        frame.add_paragraph().text = text


def _fit(frame: TextFrame, box: Box, max_pt: int, font_file: str) -> None:
    """`fit_text` (modüldeki ölçü dosyasıyla); paragraf tavanı ve sığmayan sözcükte azalan üst sınır."""
    paragraphs = max(1, len(frame.paragraphs))
    size = max(MIN_PT, min(max_pt, int(box.cy / EMU_PER_PT / (paragraphs * LINE_SPACING))))
    while True:
        try:
            frame.fit_text(font_family="+mn-lt", max_size=size, font_file=font_file)
            break
        except _FIT_ERRORS:                 # bu boyutta bir sözcük kutuya sığmıyor (python-pptx `fit_text`)
            if size <= MIN_PT:
                _set_size(frame, MIN_PT)
                break
            size = max(MIN_PT, size * 3 // 4)
    for paragraph in frame.paragraphs:
        for run in paragraph.runs:
            run.font.name, run.font.bold, run.font.italic = None, None, None    # şablonun yazı tipi kalır


def _set_size(frame: TextFrame, size: int) -> None:
    frame.word_wrap = True
    for paragraph in frame.paragraphs:
        for run in paragraph.runs:
            run.font.size = Pt(size)


def _placeholder(slide: Slide, kind: PlaceholderKind | None) -> SlidePlaceholder | None:
    for ph in slide.placeholders:
        found = KIND_OF.get(ph.placeholder_format.type)
        if found == kind or (kind == PlaceholderKind.TITLE and found == PlaceholderKind.CENTER_TITLE):
            return ph if isinstance(ph, SlidePlaceholder) else None
    return None


class PptxDeckDrawer:
    def __init__(self, fonts: MeasureFonts) -> None:
        self._fonts = fonts

    def draw(self, template: bytes, plans: Sequence[SlidePlan], title: str, logo: bytes | None) -> bytes:
        prs = open_presentation(template)
        layout = layout_of(prs)
        picture = clean_logo(logo) if logo is not None else None
        for plan in plans:
            self._slide(prs, layout, plan, picture)
        prs.core_properties.title = title
        out = io.BytesIO()
        prs.save(out)
        return out.getvalue()

    def preview(self, template: bytes, plans: Sequence[SlidePlan], title: str) -> str:
        return preview_html(title, template_layout(template), plans)

    def _slide(self, prs: PptxPresentation, layout: TemplateLayout, plan: SlidePlan, logo: bytes | None) -> None:
        slide = prs.slides.add_slide(prs.slide_layouts[layout.roles[plan.role]])
        for drawn in slide_parts(plan, layout):
            self._part(slide, plan, drawn, layout)
        notes = slide.notes_slide.notes_text_frame if plan.notes else None
        if notes is not None and plan.notes:
            notes.text = plan.notes
        if logo is not None:
            _logo(slide, logo, layout.slide)

    def _font(self, layout: TemplateLayout, part: Part) -> str:
        return self._fonts.for_family(layout.major_font if part == Part.TITLE else layout.minor_font)

    def _part(self, slide: Slide, plan: SlidePlan, drawn: Drawn, layout: TemplateLayout) -> None:
        if isinstance(drawn.block, ChartBlock):
            add_chart(slide, drawn.block, drawn.box)
            return
        if isinstance(drawn.block, TableBlock):
            _table(slide, drawn.block, drawn.box)
            return
        if drawn.part in (Part.TITLE, Part.SUBTITLE, Part.BODY):
            kind = PlaceholderKind.TITLE if drawn.part == Part.TITLE else TEXT_KIND.get(plan.role)
            ph = _placeholder(slide, kind)
            if ph is None:
                return
            frame = ph.text_frame
            _fill(frame, drawn.lines)
        else:
            frame = slide.shapes.add_textbox(*_emu(drawn.box)).text_frame
            frame.word_wrap = True
            _fill(frame, drawn.lines, drawn.heading, BULLET if drawn.part == Part.BULLETS else "")
        _fit(frame, drawn.box, MAX_PT[drawn.part], self._font(layout, drawn.part))
        if drawn.part == Part.BULLETS and drawn.heading:
            for run in frame.paragraphs[0].runs:
                run.font.bold = True
        if drawn.part in (Part.KPI_VALUE, Part.KPI_LABEL):
            for paragraph in frame.paragraphs:
                paragraph.alignment = PP_ALIGN.CENTER
                for run in paragraph.runs:
                    run.font.bold = drawn.part == Part.KPI_VALUE or None


def _table(slide: Slide, block: TableBlock, box: Box) -> None:
    rows = [block.table.header, *block.table.rows]
    shape = slide.shapes.add_table(len(rows), len(block.table.header), *_emu(box))
    row_pt = box.cy / EMU_PER_PT / len(rows)
    size = Pt(max(TABLE_MIN_PT, min(TABLE_MAX_PT, int(row_pt / 2))))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            frame = shape.table.cell(r, c).text_frame
            frame.text = value
            for paragraph in frame.paragraphs:
                for run in paragraph.runs:
                    run.font.size = size


def _logo(slide: Slide, png: bytes, page: Box) -> None:
    with open_image(png) as img:                      # temizlenmiş PNG, yine güvenli açıcıdan
        width, height = img.size
    cy = round(page.cy * LOGO_SHARE)
    cx = round(cy * width / height)
    if cx > page.cx * LOGO_MAX_WIDTH_SHARE:
        cx = round(page.cx * LOGO_MAX_WIDTH_SHARE)
        cy = round(cx * height / width)
    slide.shapes.add_picture(io.BytesIO(png), Emu(page.cx - cx - LOGO_MARGIN), Emu(LOGO_MARGIN), Emu(cx), Emu(cy))
