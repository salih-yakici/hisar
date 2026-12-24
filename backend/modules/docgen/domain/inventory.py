"""Şablon envanteri kuralı (SM): kurum şablonunun yerleşimlerinden katalog rollerini çıkarır. Envanteri adaptör
(docgen-service, python-pptx `slide_layouts` / `placeholders`) yer tutucu türleri ve kutularıyla kurar; görsel baytı
ve metin içeriği okunmaz (security koşul 8). Rol yer tutucu türlerinden çıkarılır (Office varsayılan temasıyla aynı):

- kapak: ortalı başlık + alt başlık;
- bölüm: başlık + tek metin gövdesi (içerik yer tutucusu yok);
- başlık + gövde: başlık + tek içerik yer tutucusu (ızgaranın gövde kutusu bu yer tutucudan);
- yalnız başlık: başlık, gövde / içerik / alt başlık yok;
- boş: başlık ve gövde yok (tarih, alt bilgi, slayt numarası sayılmaz).

Her rol için ilk uyan yerleşim seçilir. Beş rolün hepsi zorunludur (boş yerleşim dahil: başlıksız vurgu ve ızgara
ona çizilir, `catalog.SPARE_ROLES`); biri yoksa şablon Türkçe nedenle reddedilir (Hisar şablonunun karşılığı
kullanılmaz).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from modules.docgen.domain.catalog import TemplateRole
from modules.docgen.domain.grid import Box


class PlaceholderKind(StrEnum):
    """Yer tutucu türü (adaptör `PP_PLACEHOLDER`'ı buna eşler; tanımadığı tür `other`)."""
    TITLE = "title"
    CENTER_TITLE = "center_title"
    SUBTITLE = "subtitle"
    BODY = "body"
    OBJECT = "object"
    CHART = "chart"
    TABLE = "table"
    PICTURE = "picture"
    DATE = "date"
    FOOTER = "footer"
    SLIDE_NUMBER = "slide_number"
    OTHER = "other"


DECORATION = frozenset({PlaceholderKind.DATE, PlaceholderKind.FOOTER, PlaceholderKind.SLIDE_NUMBER})
CONTENT = frozenset({PlaceholderKind.OBJECT, PlaceholderKind.CHART, PlaceholderKind.TABLE, PlaceholderKind.PICTURE})
TITLES = frozenset({PlaceholderKind.TITLE, PlaceholderKind.CENTER_TITLE})
REQUIRED_ROLES = frozenset(TemplateRole)      # her rol zorunlu: boş alanlı slaytın sade rolü de (`SPARE_ROLES`)
ROLE_NAMES: Mapping[TemplateRole, str] = MappingProxyType({
    TemplateRole.COVER: "kapak (ortalı başlık + alt başlık)",
    TemplateRole.SECTION: "bölüm başlığı (başlık + metin)",
    TemplateRole.TITLE_BODY: "başlık ve içerik",
    TemplateRole.TITLE_ONLY: "yalnızca başlık",
    TemplateRole.BLANK: "boş",
})


@dataclass(frozen=True, kw_only=True)
class PlaceholderInfo:
    kind: PlaceholderKind
    box: Box | None                  # yerleşimde konum yoksa (asıl slayttan miras) None


@dataclass(frozen=True, kw_only=True)
class LayoutInfo:
    index: int                       # şablondaki sırası (`slide_layouts[index]`)
    placeholders: tuple[PlaceholderInfo, ...]


@dataclass(frozen=True, kw_only=True)
class TemplateRoles:
    """Rol → yerleşim sırası ve ızgaranın gövde kutusu (başlık + gövde yerleşiminin içerik yer tutucusu)."""
    layouts: Mapping[TemplateRole, int]
    body: Box


class TemplateInventoryError(Exception):
    """Şablon katalog rollerini karşılamıyor; `missing` Türkçe rol adları (şablon yükleme reddi,
    `presentation_template_invalid`)."""

    def __init__(self, missing: Sequence[str]) -> None:
        super().__init__("Şablonda şu yerleşimler yok: " + ", ".join(missing)
                         + ". Şablona bu yerleşimleri ekleyip yeniden yükleyin.")
        self.missing = tuple(missing)


def role_of(layout: LayoutInfo) -> TemplateRole | None:
    kinds = [p.kind for p in layout.placeholders if p.kind not in DECORATION]
    titles = sum(k in TITLES for k in kinds)
    bodies = kinds.count(PlaceholderKind.BODY)
    contents = sum(k in CONTENT for k in kinds)
    subtitles = kinds.count(PlaceholderKind.SUBTITLE)
    if titles == 0:
        return TemplateRole.BLANK if not kinds else None
    if titles > 1 or PlaceholderKind.OTHER in kinds:
        return None
    if subtitles == 1 and bodies == contents == 0:
        return TemplateRole.COVER if PlaceholderKind.CENTER_TITLE in kinds else None
    if subtitles:
        return None
    if bodies == 1 and contents == 0:
        return TemplateRole.SECTION
    if contents == 1 and bodies == 0 and PlaceholderKind.OBJECT in kinds:
        return TemplateRole.TITLE_BODY
    if bodies == contents == 0:
        return TemplateRole.TITLE_ONLY
    return None


def _content_box(layout: LayoutInfo) -> Box | None:
    return next((p.box for p in layout.placeholders if p.kind == PlaceholderKind.OBJECT), None)


def resolve_roles(layouts: Sequence[LayoutInfo]) -> TemplateRoles:
    """Katalog rolleri; eksik rol ya da konumsuz / boyutsuz içerik kutusu `TemplateInventoryError`."""
    found: dict[TemplateRole, LayoutInfo] = {}
    for layout in layouts:
        role = role_of(layout)
        if role is not None and role not in found:
            found[role] = layout
    missing = [ROLE_NAMES[r] for r in TemplateRole if r in REQUIRED_ROLES and r not in found]
    body = _content_box(found[TemplateRole.TITLE_BODY]) if TemplateRole.TITLE_BODY in found else None
    if body is not None and (body.cx <= 0 or body.cy <= 0):
        body = None
    if body is None and TemplateRole.TITLE_BODY in found:
        missing.append(ROLE_NAMES[TemplateRole.TITLE_BODY] + " (içerik kutusunun konumu ve boyutu)")
    if missing or body is None:
        raise TemplateInventoryError(missing)
    return TemplateRoles(layouts=MappingProxyType({r: found[r].index for r in found if r in REQUIRED_ROLES}),
                         body=body)
