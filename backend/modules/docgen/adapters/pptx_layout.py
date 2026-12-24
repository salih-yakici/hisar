"""Şablonun çizim düzeni (envanter) python-pptx'in açık API'siyle (SM): `slide_layouts` / `placeholders` yer tutucu
türleri ve etkin kutuları (yerleşimde konum yoksa asıl slayttan miras; python-pptx çözer), slayt boyutu, tema yazı
tipi ve vurgu renk adları. Görsel baytı ve metin içeriği okunmaz (security koşul 8).

İçinde slayt olan paket reddedilir (K2: "yalnızca yerleşimleri olan şablon olarak kaydedin"); katalog rollerinden biri
eksikse Türkçe rol adlarıyla red. Paket izin listesinden (`opc.check_package`) geçmiş olmalı.
"""
from __future__ import annotations

import io
from collections.abc import Iterator
from types import MappingProxyType
from typing import Protocol, cast

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.presentation import Presentation as PptxPresentation
from pptx.slide import SlideLayout

from modules.docgen.domain.catalog import TemplateRole
from modules.docgen.domain.grid import Box
from modules.docgen.domain.inventory import (
    LayoutInfo,
    PlaceholderInfo,
    PlaceholderKind,
    TemplateInventoryError,
    resolve_roles,
)
from modules.docgen.domain.layout import RoleBoxes, TemplateLayout
from modules.docgen.domain.package import Rejection, TemplateRejectedError

_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
KIND_OF = MappingProxyType({
    PP_PLACEHOLDER.TITLE: PlaceholderKind.TITLE, PP_PLACEHOLDER.CENTER_TITLE: PlaceholderKind.CENTER_TITLE,
    PP_PLACEHOLDER.SUBTITLE: PlaceholderKind.SUBTITLE, PP_PLACEHOLDER.BODY: PlaceholderKind.BODY,
    PP_PLACEHOLDER.OBJECT: PlaceholderKind.OBJECT, PP_PLACEHOLDER.CHART: PlaceholderKind.CHART,
    PP_PLACEHOLDER.TABLE: PlaceholderKind.TABLE, PP_PLACEHOLDER.PICTURE: PlaceholderKind.PICTURE,
    PP_PLACEHOLDER.DATE: PlaceholderKind.DATE, PP_PLACEHOLDER.FOOTER: PlaceholderKind.FOOTER,
    PP_PLACEHOLDER.SLIDE_NUMBER: PlaceholderKind.SLIDE_NUMBER,
})
# Rolün ikinci metin kutusu: kapakta alt başlık, bölümde gövde metni, başlık + gövdede içerik
TEXT_KIND = MappingProxyType({TemplateRole.COVER: PlaceholderKind.SUBTITLE, TemplateRole.SECTION: PlaceholderKind.BODY,
                               TemplateRole.TITLE_BODY: PlaceholderKind.OBJECT})
_TITLES = frozenset({PlaceholderKind.TITLE, PlaceholderKind.CENTER_TITLE})
_OPEN_ERRORS = (KeyError, ValueError, TypeError, AttributeError, IndexError, SyntaxError, OSError)


class _SlideSize(Protocol):
    """`Presentation.slide_width` / `slide_height` (python-pptx'te tipsiz özellik; EMU ya da None)."""
    @property
    def slide_width(self) -> int | None: ...
    @property
    def slide_height(self) -> int | None: ...


class _Element(Protocol):
    def find(self, path: str) -> _Element | None: ...
    def get(self, key: str) -> str | None: ...
    def __iter__(self) -> Iterator[_Element]: ...


def open_presentation(data: bytes) -> PptxPresentation:
    """Paketi python-pptx ile açar; açılamayan paket bozuk sayılır (kütüphane iletisi taşınmaz)."""
    try:
        return Presentation(io.BytesIO(data))
    except _OPEN_ERRORS:
        raise TemplateRejectedError(Rejection.CORRUPT) from None


def _box(left: int | None, top: int | None, width: int | None, height: int | None) -> Box | None:
    if left is None or top is None or width is None or height is None:
        return None
    return Box(int(left), int(top), int(width), int(height))


def _placeholders(layout: SlideLayout) -> tuple[PlaceholderInfo, ...]:
    return tuple(PlaceholderInfo(kind=KIND_OF.get(ph.placeholder_format.type, PlaceholderKind.OTHER),
                                 box=_box(ph.left, ph.top, ph.width, ph.height)) for ph in layout.placeholders)


def _role_boxes(info: LayoutInfo, role: TemplateRole) -> RoleBoxes:
    title = next((p.box for p in info.placeholders if p.kind in _TITLES), None)
    second = TEXT_KIND.get(role)
    text = next((p.box for p in info.placeholders if p.kind == second), None) if second else None
    return RoleBoxes(title=title, text=text)


def _theme(prs: PptxPresentation) -> tuple[str, str, dict[str, str]]:
    """Tema başlık / gövde yazı tipi adı ve vurgu renkleri (srgb ya da sistem renginin son değeri)."""
    part = prs.slide_master.part.part_related_by(RT.THEME)
    root = cast(_Element, parse_xml(part.blob))
    elements = root.find(f"{_A}themeElements")
    if elements is None:
        return "", "", {}

    def font(which: str) -> str:
        latin = elements.find(f"{_A}fontScheme/{_A}{which}/{_A}latin")
        return (latin.get("typeface") or "") if latin is not None else ""

    colors: dict[str, str] = {}
    for i in range(1, 7):
        slot = elements.find(f"{_A}clrScheme/{_A}accent{i}")
        value = next(iter(slot), None) if slot is not None else None
        if value is not None and (rgb := value.get("val") or value.get("lastClr")):
            colors[f"accent{i}"] = rgb
    return font("majorFont"), font("minorFont"), colors


def template_layout(data: bytes) -> TemplateLayout:
    """Şablonun düzeni; slaytlı ya da rolü eksik şablon `TemplateRejectedError`."""
    return layout_of(open_presentation(data))


def layout_of(prs: PptxPresentation) -> TemplateLayout:
    """Açılmış (henüz slayt eklenmemiş) şablonun düzeni."""
    try:
        if len(prs.slides) > 0:
            raise TemplateRejectedError(Rejection.HAS_SLIDES)
        infos = [LayoutInfo(index=i, placeholders=_placeholders(layout))
                 for i, layout in enumerate(prs.slide_layouts)]
        try:
            roles = resolve_roles(infos)
        except TemplateInventoryError as e:
            raise TemplateRejectedError(Rejection.MISSING_LAYOUTS, ", ".join(e.missing)) from None
        major, minor, colors = _theme(prs)
        size = cast(_SlideSize, prs)
        width, height = size.slide_width, size.slide_height
    except _OPEN_ERRORS:
        raise TemplateRejectedError(Rejection.CORRUPT) from None
    if not width or not height:
        raise TemplateRejectedError(Rejection.CORRUPT)
    boxes = {role: _role_boxes(infos[index], role) for role, index in roles.layouts.items()}
    return TemplateLayout(slide=Box(0, 0, int(width), int(height)), roles=roles.layouts, body=roles.body,
                          boxes=MappingProxyType(boxes), major_font=major, minor_font=minor,
                          colors=MappingProxyType(colors))
