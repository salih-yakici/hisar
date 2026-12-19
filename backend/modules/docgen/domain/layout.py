"""Şablonun çizim düzeni (SM): envanter kuralının (`inventory.resolve_roles`) sonucu + slayt boyutu, rol başına yer
tutucu kutuları ve tema yazı tipi / renk adları. `presentation_templates.inventory` jsonb'sinin biçimi budur (sürüm
1); metin içeriği ve görsel baytı yoktur (security koşul 8).

Çizim (python-pptx) ve HTML önizleme aynı düzeni kullanır: kutular buradan ve ızgaradan (`grid.block_boxes`) gelir.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from hisar_core.json_values import as_object
from modules.docgen.contract import Layout
from modules.docgen.domain.catalog import ROLES, SPARE_ROLES, TemplateRole
from modules.docgen.domain.grid import Box

LAYOUT_VERSION = 1
CATALOG_LAYOUTS = tuple(layout for layout in Layout if layout != Layout.GRID)     # çekirdek 12 yerleşim (K3)


@dataclass(frozen=True, kw_only=True)
class RoleBoxes:
    """Rol yerleşiminin yer tutucu kutuları: başlık ve ikinci metin kutusu (kapakta alt başlık, bölümde gövde,
    başlık + gövdede içerik). Konumu çözülemeyen yer tutucu None."""
    title: Box | None = None
    text: Box | None = None


@dataclass(frozen=True, kw_only=True)
class TemplateLayout:
    slide: Box                                    # x = y = 0; cx, cy slayt boyutu (EMU)
    roles: Mapping[TemplateRole, int]             # rol → `slide_layouts` sırası
    body: Box                                     # ızgaranın gövde kutusu
    boxes: Mapping[TemplateRole, RoleBoxes]
    major_font: str = ""                          # tema başlık yazı tipi adı (ölçü yazı tipi seçimi)
    minor_font: str = ""                          # tema gövde yazı tipi adı
    colors: Mapping[str, str] = MappingProxyType({})    # tema vurgu renkleri: accent1..6 → RRGGBB (önizleme)


def _box_json(box: Box | None) -> dict[str, int] | None:
    return None if box is None else {"x": box.x, "y": box.y, "cx": box.cx, "cy": box.cy}


def _box(raw: object) -> Box | None:
    if raw is None:
        return None
    data = as_object(raw)
    values = [data.get(k) for k in ("x", "y", "cx", "cy")]
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in values):
        raise ValueError("kutu biçimi")
    x, y, cx, cy = (int(str(v)) for v in values)
    return Box(x, y, cx, cy)


def layout_to_json(layout: TemplateLayout) -> dict[str, object]:
    return {
        "version": LAYOUT_VERSION,
        "slide": {"cx": layout.slide.cx, "cy": layout.slide.cy},
        "roles": {role.value: index for role, index in layout.roles.items()},
        "body": _box_json(layout.body),
        "boxes": {role.value: {"title": _box_json(b.title), "text": _box_json(b.text)}
                  for role, b in layout.boxes.items()},
        "fonts": {"major": layout.major_font, "minor": layout.minor_font},
        "colors": dict(layout.colors),
    }


def layout_from_json(raw: Mapping[str, object]) -> TemplateLayout:
    """Saklanan envanterden düzen; biçim bozuksa `ValueError`."""
    if raw.get("version") != LAYOUT_VERSION:
        raise ValueError("envanter sürümü")
    slide = as_object(raw.get("slide"))
    body = _box(raw.get("body"))
    if body is None:
        raise ValueError("gövde kutusu")
    roles = {TemplateRole(k): int(str(v)) for k, v in as_object(raw.get("roles")).items()}
    boxes = {TemplateRole(k): RoleBoxes(title=_box(as_object(v).get("title")), text=_box(as_object(v).get("text")))
             for k, v in as_object(raw.get("boxes")).items()}
    fonts = as_object(raw.get("fonts"))
    colors = {str(k): str(v) for k, v in as_object(raw.get("colors")).items()}
    return TemplateLayout(slide=Box(0, 0, int(str(slide.get("cx"))), int(str(slide.get("cy")))),
                          roles=MappingProxyType(roles), body=body, boxes=MappingProxyType(boxes),
                          major_font=str(fonts.get("major") or ""), minor_font=str(fonts.get("minor") or ""),
                          colors=MappingProxyType(colors))


def missing_layouts(raw: Mapping[str, object]) -> tuple[Layout, ...]:
    """Saklanan envanterin karşılamadığı çekirdek yerleşimler, katalog sırasıyla: rolü envanterde yok ya da başlıksız
    hâlinin boş rolü yok (6e; vurgu). Alt başlıksız kapak gibi yalnız başlık rolüne düşen hâl ayrıca sayılmaz.
    Envanter kuralı eksik rolü yüklemede reddettiği için doğrulanmış şablonda boştur; yönetim ekranının "Yerleşimler"
    özeti buradan (ham envanter dışarı verilmez)."""
    roles = as_object(raw.get("roles"))
    return tuple(layout for layout in CATALOG_LAYOUTS if ROLES[layout].value not in roles
                 or (SPARE_ROLES.get(layout) == TemplateRole.BLANK and TemplateRole.BLANK.value not in roles))
