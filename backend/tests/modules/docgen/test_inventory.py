"""Şablon envanteri kuralı (SM adım 4, 6e): yer tutucu türlerinden yerleşim rolleri; beş rol (boş yerleşim dahil)
zorunlu, eksik rol Türkçe nedenle red."""
import pytest

from modules.docgen.adapters.pptx_layout import template_layout
from modules.docgen.contract import Layout
from modules.docgen.domain.catalog import TemplateRole
from modules.docgen.domain.grid import Box
from modules.docgen.domain.inventory import (
    REQUIRED_ROLES,
    LayoutInfo,
    PlaceholderInfo,
    PlaceholderKind,
    TemplateInventoryError,
    resolve_roles,
    role_of,
)
from modules.docgen.domain.layout import CATALOG_LAYOUTS, missing_layouts
from tests.modules.docgen.packages import default_template

K = PlaceholderKind
BODY = Box(457_200, 1_600_200, 8_229_600, 4_525_963)
BOX = Box(0, 0, 100, 100)


def layout(index: int, *kinds: PlaceholderKind, box: Box | None = BOX) -> LayoutInfo:
    return LayoutInfo(index=index, placeholders=tuple(
        PlaceholderInfo(kind=k, box=BODY if k == K.OBJECT else box) for k in kinds))


OFFICE = [                                   # Office varsayılan temasının ilk yerleşimleri
    layout(0, K.CENTER_TITLE, K.SUBTITLE, K.DATE, K.FOOTER, K.SLIDE_NUMBER),
    layout(1, K.TITLE, K.OBJECT, K.DATE, K.FOOTER, K.SLIDE_NUMBER),
    layout(2, K.TITLE, K.BODY, K.DATE, K.FOOTER, K.SLIDE_NUMBER),
    layout(3, K.TITLE, K.OBJECT, K.OBJECT),
    layout(4, K.TITLE, K.BODY, K.OBJECT, K.BODY, K.OBJECT),
    layout(5, K.TITLE, K.DATE),
    layout(6, K.DATE, K.FOOTER),
    layout(7, K.TITLE, K.OBJECT, K.BODY),
    layout(8, K.TITLE, K.PICTURE, K.BODY),
]


def test_office_layouts_resolve_to_roles():
    roles = resolve_roles(OFFICE)
    assert dict(roles.layouts) == {TemplateRole.COVER: 0, TemplateRole.TITLE_BODY: 1, TemplateRole.SECTION: 2,
                                   TemplateRole.TITLE_ONLY: 5, TemplateRole.BLANK: 6}
    assert roles.body == BODY


def test_every_required_role_has_a_layout_in_office_and_hisar_templates():
    """6e: rol kümesi `TemplateRole`'ün kendisi (boş yerleşim dahil); Hisar şablonunda Blank (indeks 6) role eşlenir."""
    assert frozenset(TemplateRole) == REQUIRED_ROLES and TemplateRole.BLANK in REQUIRED_ROLES
    assert set(resolve_roles(OFFICE).layouts) == REQUIRED_ROLES
    hisar = template_layout(default_template())
    assert set(hisar.roles) == set(hisar.boxes) == REQUIRED_ROLES
    assert hisar.roles[TemplateRole.BLANK] == 6
    assert hisar.boxes[TemplateRole.BLANK].title is None and hisar.boxes[TemplateRole.BLANK].text is None


def test_template_without_blank_layout_rejected_with_turkish_name():
    with pytest.raises(TemplateInventoryError) as caught:
        resolve_roles([layout_info for layout_info in OFFICE if layout_info.index != 6])
    assert caught.value.missing == ("boş",)
    assert "Şablonda şu yerleşimler yok: boş." in str(caught.value)


@pytest.mark.parametrize(("kinds", "role"), [
    ((K.CENTER_TITLE, K.SUBTITLE), TemplateRole.COVER),
    ((K.TITLE, K.SUBTITLE), None),                         # ortalı değil
    ((K.TITLE, K.BODY), TemplateRole.SECTION),
    ((K.TITLE, K.OBJECT), TemplateRole.TITLE_BODY),
    ((K.TITLE, K.CHART), None),                            # içerik kutusu değil
    ((K.TITLE,), TemplateRole.TITLE_ONLY),
    ((K.TITLE, K.FOOTER, K.SLIDE_NUMBER), TemplateRole.TITLE_ONLY),
    ((), TemplateRole.BLANK),
    ((K.FOOTER,), TemplateRole.BLANK),
    ((K.TITLE, K.OTHER), None),
    ((K.TITLE, K.TITLE), None),
    ((K.BODY,), None),
])
def test_role_of_reads_placeholder_kinds(kinds, role):
    assert role_of(layout(0, *kinds)) == role


def test_first_matching_layout_wins():
    roles = resolve_roles([*OFFICE, layout(9, K.TITLE)])
    assert roles.layouts[TemplateRole.TITLE_ONLY] == 5


def test_missing_roles_rejected_with_turkish_names():
    with pytest.raises(TemplateInventoryError) as caught:
        resolve_roles([layout(0, K.CENTER_TITLE, K.SUBTITLE), layout(1, K.TITLE, K.OBJECT)])
    assert caught.value.missing == ("bölüm başlığı (başlık + metin)", "yalnızca başlık", "boş")
    assert "Şablonda şu yerleşimler yok" in str(caught.value)


def test_content_box_without_size_rejected():
    flat = [layout(i, *lay_kinds) for i, lay_kinds in enumerate(
        [(K.CENTER_TITLE, K.SUBTITLE), (K.TITLE, K.BODY), (K.TITLE,)])]
    no_box = LayoutInfo(index=3, placeholders=(PlaceholderInfo(kind=K.TITLE, box=BOX),
                                               PlaceholderInfo(kind=K.OBJECT, box=None)))
    with pytest.raises(TemplateInventoryError) as caught:
        resolve_roles([*flat, no_box])
    assert caught.value.missing == ("boş", "başlık ve içerik (içerik kutusunun konumu ve boyutu)")
    zero = LayoutInfo(index=3, placeholders=(PlaceholderInfo(kind=K.TITLE, box=BOX),
                                             PlaceholderInfo(kind=K.OBJECT, box=Box(0, 0, 0, 10))))
    with pytest.raises(TemplateInventoryError):
        resolve_roles([*flat, zero])


def test_missing_layouts_follow_stored_roles():
    """Yönetim ekranının yerleşim özeti: rolü ya da boş alanlı hâlinin sade rolü envanterde olmayan çekirdek
    yerleşimler; ızgara sayılmaz."""
    full = {"roles": {r.value: i for i, r in enumerate(TemplateRole)}}
    assert missing_layouts(full) == () and len(CATALOG_LAYOUTS) == 12 and Layout.GRID not in CATALOG_LAYOUTS
    assert missing_layouts({"roles": {"cover": 0, "section": 1, "title_only": 3}}) == (Layout.TITLE_BULLETS,
                                                                                        Layout.HIGHLIGHT)
    no_blank = {"roles": {r.value: i for i, r in enumerate(TemplateRole) if r != TemplateRole.BLANK}}
    assert missing_layouts(no_blank) == (Layout.HIGHLIGHT,)
    assert missing_layouts({}) == CATALOG_LAYOUTS
