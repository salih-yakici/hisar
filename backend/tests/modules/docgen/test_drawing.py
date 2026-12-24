"""Sunum çizimi ve HTML önizleme (SM adım 6): çizilen dosya python-pptx ile yeniden açılır, grafikler yerel ve gömülü
`.xlsx` taşır, `.xlsx`'te formül yok (security koşul 1), önizleme ile .pptx kutu geometrisi eşit, önizlemede metin
kaçışlı ve dış kaynak yok (koşul 13), `fit_text` her çağrıda modüldeki yazı tipi dosyasıyla (koşul 8)."""
import hashlib
import io
import re
import zipfile
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.text.fonts import FontFiles
from pptx.text.text import TextFrame

from modules.docgen.adapters import measure_fonts as font_files
from modules.docgen.adapters.measure_fonts import FONT_SHA256, MeasureFontError, load_fonts
from modules.docgen.adapters.pptx_chart import add_chart
from modules.docgen.adapters.pptx_draw import PptxDeckDrawer
from modules.docgen.adapters.pptx_inspector import PptxTemplateInspector
from modules.docgen.adapters.pptx_layout import template_layout
from modules.docgen.contract import BlockKind, ChartBlock, DeckError
from modules.docgen.domain.deck import check_deck, deck_filename
from modules.docgen.domain.package import Rejection, TemplateRejectedError
from tests.modules.docgen.packages import PNG_1PX, default_template, potx, without_blank_layout
from tests.modules.docgen.support import COLUMN, LAYOUT_SAMPLES, SPARE_SLIDES, chart, deck, payload, slide

DRAWER = PptxDeckDrawer(load_fonts())
SCATTER = {"schema_version": 1, "type": "scatter", "title": "Dağılım",
           "series": [{"name": "Ölçüm", "points": [{"x": 1, "y": 2.5}, {"x": 3, "y": 4}]}]}
GRID = {"layout": "grid", "title": "Izgara", "blocks": [
    {"kind": "text", "col": 1, "span": 6, "row": 1, "text": "Sürdürülebilirlik " * 12},
    {"kind": "chart", "col": 7, "span": 6, "row": 1, "chart": SCATTER},
    {"kind": "kpi", "col": 1, "span": 2, "row": 2, "kpi": {"value": "Sürdürülebilirlik", "label": "uzun sözcük"}},
    {"kind": "quote", "col": 3, "span": 6, "row": 2, "text": "Az kod, doğru mimari", "source": "Anayasa"},
    {"kind": "table", "col": 9, "span": 4, "row": 2,
     "table": {"header": ["A", "B"], "rows": [["1", "2"], ["3", "4"]]}},
]}
ALL = [slide(layout) for layout in LAYOUT_SAMPLES] + [GRID]


def plans(*slides, **fields):
    return check_deck(deck(payload(*slides, **fields)), 40)


def drawn(*slides, template: bytes | None = None, logo: bytes | None = None, **fields) -> bytes:
    return DRAWER.draw(template or default_template(), plans(*slides, **fields), "Sunum", logo)


def embedded(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        return {n: zf.read(n) for n in zf.namelist() if n.startswith("ppt/embeddings/")}


def sheets(workbook: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(workbook)) as zf:
        return "".join(zf.read(n).decode() for n in zf.namelist() if n.startswith("xl/worksheets/"))


def test_every_layout_draws_and_reopens_with_native_charts():
    data = drawn(*ALL)
    prs = Presentation(io.BytesIO(data))
    assert len(prs.slides) == len(ALL) == 13
    charts = [s for sl in prs.slides for s in sl.shapes if s.has_chart]
    assert len(charts) == 3                                         # grafik, grafik + yorum, ızgaradaki dağılım
    workbooks = embedded(data)
    assert len(workbooks) == 3 and all(n.endswith(".xlsx") for n in workbooks)
    assert [s for sl in prs.slides for s in sl.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE] == []


def test_titles_and_texts_land_in_the_template_placeholders():
    prs = Presentation(io.BytesIO(drawn(slide("cover"), slide("title_bullets"))))
    cover, bullets = prs.slides
    assert cover.shapes.title.text == "2026 Strateji"
    assert any(s.text_frame.text == "Yönetim kurulu" for s in cover.placeholders if s.has_text_frame)
    assert [p.text for p in bullets.placeholders[1].text_frame.paragraphs] == ["Gelir arttı", "Maliyet düştü"]
    assert prs.core_properties.title == "Sunum"


def _workbook_with(categories: list[str]) -> bytes:
    prs = Presentation(io.BytesIO(default_template()))
    bad = chart({**COLUMN, "categories": categories})
    add_chart(prs.slides.add_slide(prs.slide_layouts[5]),
              ChartBlock(kind=BlockKind.CHART, col=1, span=12, row=1, chart=bad), template_layout(default_template()).body)
    out = io.BytesIO()
    prs.save(out)
    return next(iter(embedded(out.getvalue()).values()))


def sheet_rels(workbook: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(workbook)) as zf:
        return "".join(zf.read(n).decode() for n in zf.namelist() if n.startswith("xl/worksheets/_rels/"))


@pytest.mark.parametrize("category", ["=1+1", "{=1+1}"])
def test_chart_workbook_carries_no_formula(category):
    """Red örneği: kategori `=1+1` ya da `{=1+1}` doğrudan grafiğe yazılırsa gömülü `.xlsx`'te formül öğesi (`<f`,
    dizi formülünde `<f t="array"`) oluşur (XlsxWriter); denetimden geçen yol bu metni reddeder, çizilen dosyada formül
    yoktur."""
    assert "<f" in sheets(_workbook_with([category, "Ç2"]))                         # kırmızı örnek
    with pytest.raises(DeckError) as caught:
        plans(slide("chart", chart={**COLUMN, "categories": [category, "Ç2"]}))
    assert caught.value.path == "slides[0].vars.chart.categories[0]"
    data = drawn(*ALL)
    assert all("<f" not in sheets(wb) for wb in embedded(data).values())


@pytest.mark.parametrize("category", ["http://kotu.test/x", "file://kotu.test/pay/a", "external:c:\\x.xlsx",
                                      "mailto:a@kotu.test"])
def test_chart_workbook_carries_no_external_link(category):
    """Red örneği: bağlantı başlangıçlı kategori gömülü `.xlsx`'te dış köprü ilişkisi olur (XlsxWriter
    `strings_to_urls`); denetimden geçen yol reddeder, çizilen dosyanın çalışma kitaplarında dış ilişki yoktur."""
    assert 'TargetMode="External"' in sheet_rels(_workbook_with([category, "Ç2"]))  # kırmızı örnek
    with pytest.raises(DeckError):
        plans(slide("chart", chart={**COLUMN, "categories": [category, "Ç2"]}))
    assert all("External" not in sheet_rels(wb) for wb in embedded(drawn(*ALL)).values())


def _pptx_boxes(data: bytes) -> list[list[tuple[int, int, int, int]]]:
    prs = Presentation(io.BytesIO(data))
    return [sorted((int(s.left), int(s.top), int(s.width), int(s.height)) for s in sl.shapes
                   if not s.is_placeholder or (s.has_text_frame and s.text_frame.text)) for sl in prs.slides]


def _html_boxes(html: str) -> list[list[tuple[int, int, int, int]]]:
    found = []
    for section in re.findall(r'<section class="slide".*?</section>', html, re.S):
        boxes = re.findall(r'data-emu="(\d+),(\d+),(\d+),(\d+)"', section)
        found.append(sorted(tuple(int(v) for v in box) for box in boxes))
    return found


def test_preview_geometry_equals_the_drawn_file():
    """Önizleme ile .pptx aynı kutuları kullanır: her slaytta dolu yer tutucuların ve çizilen şekillerin EMU kutuları
    önizlemenin `data-emu` kutularına eşit."""
    template = default_template()
    ready = plans(*ALL, *SPARE_SLIDES)
    html = DRAWER.preview(template, ready, "Sunum")
    assert _html_boxes(html) == _pptx_boxes(DRAWER.draw(template, ready, "Sunum", None))


def _empty_placeholders(data: bytes) -> list[str]:
    prs = Presentation(io.BytesIO(data))
    return [f"{n}: {p.name}" for n, sl in enumerate(prs.slides, start=1) for p in sl.placeholders
            if not p.has_text_frame or not p.text_frame.text.strip()]


def test_no_placeholder_is_left_empty_with_or_without_optional_fields():
    """6e: dolu örneklerde ve isteğe bağlı alanı boş slaytlarda çizilen dosyada metinsiz yer tutucu yok (PowerPoint'in
    "… eklemek için tıklayın" kutusu); sade rol yerleşimleri şablonda (Hisar şablonu; kurum şablonları
    `test_eval_presentation`)."""
    assert _empty_placeholders(drawn(*ALL, *SPARE_SLIDES)) == []
    prs = Presentation(io.BytesIO(drawn(*SPARE_SLIDES)))
    names = [sl.slide_layout.name for sl in prs.slides]
    assert names == ["Title Only", "Title Only", "Title Only", "Blank", "Blank"]


def test_template_without_blank_layout_is_refused_when_drawing():
    """Security K2: boş yerleşimsiz şablon (yüklemeden önce kaydedilmiş) çizimde `TemplateRejectedError` verir
    (servis `MISMATCH`'e çevirir); `KeyError` ya da başka role düşüş yok."""
    with pytest.raises(TemplateRejectedError) as caught:
        drawn(slide("highlight"), template=without_blank_layout())
    assert caught.value.reason == Rejection.MISSING_LAYOUTS
    with pytest.raises(TemplateRejectedError):
        DRAWER.preview(without_blank_layout(), plans(SPARE_SLIDES[-1]), "Sunum")


def test_preview_escapes_text_and_has_no_external_resources():
    hostile = '<script>alert("x")</script><img src="http://kotu.test/a.png">'
    hostile_grid = {**GRID, "blocks": [{**GRID["blocks"][0], "text": hostile}, *GRID["blocks"][1:]]}
    html = DRAWER.preview(default_template(), plans(slide("title_bullets", title=hostile, bullets=[hostile]),
                                                    slide("two_column", left={"bullets": [hostile]}), hostile_grid),
                          hostile)
    assert "<script" not in html and "<img" not in html
    assert "&lt;script&gt;" in html
    style = re.search(r"<style>(.*?)</style>", html, re.S)
    lowered = ("".join(re.findall(r"<[^>]*>", html)) + (style.group(1) if style else "")).lower()  # işaretleme + CSS
    for token in ("http:", "https:", "src=", "url(", "@import", "<link", "<iframe", "javascript:"):
        assert token not in lowered, token


def test_fit_text_always_uses_the_module_font_file(monkeypatch):
    """`fit_text` her çağrıda modüldeki ölçü dosyasıyla; sistemde yazı tipi aranmaz (Linux'ta OSError)."""
    calls: list[str | None] = []
    original = TextFrame.fit_text

    def recording(self, font_family="Calibri", max_size=18, *, font_file=None):
        calls.append(font_file)
        return original(self, font_family, max_size, font_file=font_file)

    def no_system_lookup(*_args):
        raise OSError("sistem yazı tipi aranmamalı")
    monkeypatch.setattr(TextFrame, "fit_text", recording)
    monkeypatch.setattr(FontFiles, "find", classmethod(no_system_lookup))
    drawn(*ALL)
    assert calls and all(c is not None for c in calls)
    for used in set(calls):
        path = Path(used or "")
        assert path.parent == font_files.FONTS_DIR
        assert hashlib.sha256(path.read_bytes()).hexdigest() == FONT_SHA256[path.name]


def test_long_word_in_a_narrow_box_still_draws():
    """`fit_text` bir sözcüğün kutuya sığmadığı boyutta hata verir: üst sınır düşürülür, en küçük boyutta yazılır."""
    prs = Presentation(io.BytesIO(drawn(GRID)))
    sizes = [r.font.size.pt for s in prs.slides[0].shapes if s.has_text_frame
             for p in s.text_frame.paragraphs for r in p.runs if r.font.size]
    assert sizes and min(sizes) >= 8


def test_font_files_are_verified(tmp_path):
    with pytest.raises(MeasureFontError):
        load_fonts(tmp_path)
    (tmp_path / "DejaVuSans.ttf").write_bytes(b"degismis")
    (tmp_path / "LICENSE_DEJAVU.txt").write_text("lisans", encoding="utf-8")
    with pytest.raises(MeasureFontError):
        load_fonts(tmp_path)
    assert (font_files.FONTS_DIR / "LICENSE_DEJAVU.txt").is_file()


@pytest.mark.parametrize(("family", "file"), [("Calibri", "Carlito-Regular.ttf"), ("calibri ", "Carlito-Regular.ttf"),
                                              ("Arial", "LiberationSans-Regular.ttf"),
                                              ("Helvetica", "LiberationSans-Regular.ttf"),
                                              ("Garamond", "DejaVuSans.ttf"), ("", "DejaVuSans.ttf")])
def test_theme_font_maps_to_a_metric_compatible_file(family, file):
    assert Path(load_fonts().for_family(family)).name == file


def test_every_registered_font_matches_its_digest_and_has_a_license():
    for name, digest in FONT_SHA256.items():
        assert hashlib.sha256((font_files.FONTS_DIR / name).read_bytes()).hexdigest() == digest
        assert (font_files.FONTS_DIR / font_files.LICENSES[name]).is_file()
    assert set(FONT_SHA256) == {"DejaVuSans.ttf", "Carlito-Regular.ttf", "LiberationSans-Regular.ttf"}


def test_logo_and_notes_are_written():
    data = drawn(slide("cover"), {**slide("section"), "notes": "Konuşmacı notu"}, logo=PNG_1PX)
    prs = Presentation(io.BytesIO(data))
    pictures = [s for sl in prs.slides for s in sl.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert len(pictures) == 2
    assert prs.slides[1].notes_slide.notes_text_frame.text == "Konuşmacı notu"


def test_converted_potx_draws():
    converted = PptxTemplateInspector().inspect(potx(), 100 << 20).data
    assert len(Presentation(io.BytesIO(drawn(slide("cover"), template=converted))).slides) == 1


@pytest.mark.parametrize(("title", "name"), [("2026 Strateji / Q1: özet", "2026 Strateji Q1 özet.pptx"),
                                             ("../../etc", "etc.pptx"), ("???", "sunum.pptx")])
def test_file_name_is_safe(title, name):
    assert deck_filename(title) == name
