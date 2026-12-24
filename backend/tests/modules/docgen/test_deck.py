"""Deck sürüm 1 (SM adım 4): şema sürümü, geçersiz yapı hata yolu, şablon seçimi, slayt sayısı ve her yerleşimin
değişken denetimi; katalog açılımı ızgara kurallarından geçer."""
import json
from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from modules.docgen.contract import DECK_SCHEMA_VERSION, BlockKind, DeckError, Layout
from modules.docgen.domain.catalog import ROLES, SPARE_ROLES, TemplateRole
from modules.docgen.domain.deck import check_deck
from tests.modules.docgen.support import (
    DECKS,
    LAYOUT_SAMPLES,
    SPARE_FIELDS,
    TABLE,
    UNTITLED_GRID,
    bare,
    deck,
    payload,
    slide,
)

SLIDES_MAX = 40


def plans(*slides, **fields):
    return check_deck(deck(payload(*slides, **fields)), SLIDES_MAX)


def domain_error(*slides, slides_max=SLIDES_MAX, **fields) -> DeckError:
    with pytest.raises(DeckError) as caught:
        check_deck(deck(payload(*slides, **fields)), slides_max)
    return caught.value


def test_catalog_covers_twelve_layouts_and_grid():
    assert set(LAYOUT_SAMPLES) | {Layout.GRID} == set(Layout) == set(ROLES)
    assert len(LAYOUT_SAMPLES) == 12


@pytest.mark.parametrize("layout", sorted(LAYOUT_SAMPLES))
def test_every_layout_expands_to_its_role_on_the_grid(layout):
    (plan,) = plans(slide(layout))
    assert plan.layout == layout
    assert plan.role == ROLES[Layout(layout)]
    if plan.role in (TemplateRole.COVER, TemplateRole.SECTION):
        assert plan.blocks == ()
    else:
        assert plan.blocks                                       # açılım check_blocks'tan geçti


@pytest.mark.parametrize("layout", sorted(SPARE_FIELDS))
def test_empty_optional_placeholder_field_selects_the_plain_role(layout):
    """6e: isteğe bağlı yer tutucu alanı boş slayt o yer tutucusu olmayan role çizilir (boş yer tutucu kalmaz);
    alan doluyken bugünkü rol."""
    field, role = SPARE_FIELDS[layout]
    (plan,) = plans(bare(layout))
    assert plan.role == TemplateRole(role) == SPARE_ROLES[Layout(layout)]
    assert (plan.title if field == "title" else plan.subtitle) is None
    (full,) = plans(slide(layout))
    assert full.role == ROLES[Layout(layout)] != plan.role


def test_untitled_grid_is_drawn_on_the_blank_role():
    (untitled,) = plans(UNTITLED_GRID)
    (titled,) = plans({**UNTITLED_GRID, "title": "Izgara"})
    assert (untitled.role, titled.role) == (TemplateRole.BLANK, TemplateRole.TITLE_ONLY)
    assert set(SPARE_ROLES) == {Layout(layout) for layout in SPARE_FIELDS} | {Layout.GRID}


def test_schema_version_is_checked():
    with pytest.raises(ValidationError):
        deck(payload(slide("cover"), schema_version=2))
    with pytest.raises(ValidationError):
        deck({k: v for k, v in payload(slide("cover")).items() if k != "schema_version"})
    built = replace(deck(payload(slide("cover"))), schema_version=2)
    with pytest.raises(DeckError) as caught:
        check_deck(built, SLIDES_MAX)
    assert caught.value.path == "schema_version"
    assert DECK_SCHEMA_VERSION == 1


@pytest.mark.parametrize("bad", [
    {"layout": "radar", "vars": {"title": "x"}},                              # bilinmeyen yerleşim
    {"layout": "title_bullets", "vars": {"title": "x"}},                      # eksik değişken
    {"layout": "title_bullets", "vars": {"title": "x", "bullets": "tek"}},    # yanlış tip
    {"layout": "kpis", "vars": {"title": "x", "kpis": [{"value": 12, "label": "a"}] * 2}},   # sayı metin değil
    {"layout": "grid", "blocks": [{"kind": "video", "col": 1, "span": 12, "row": 1}]},
])
def test_invalid_structure_rejected_by_contract_types(bad):
    with pytest.raises(ValidationError) as caught:
        deck(payload(bad))
    assert all(e["loc"][:2] == ("slides", 0) for e in caught.value.errors())


@pytest.mark.parametrize("template", ["../x", "", "kurum-sablonu"])
def test_template_is_default_or_uuid(template):
    with pytest.raises(ValidationError):
        deck(payload(slide("cover"), template=template))
    built = replace(deck(payload(slide("cover"))), template=template)
    with pytest.raises(DeckError) as caught:
        check_deck(built, SLIDES_MAX)
    assert caught.value.path == "template"


def test_template_default_and_uuid_accepted():
    ident = uuid4()
    assert deck(payload(slide("cover"))).template == "default"
    assert deck(payload(slide("cover"), template=str(ident))).template == UUID(str(ident))
    plans(slide("cover"), template=str(ident))


def test_slide_count_comes_from_the_limit():
    assert domain_error().path == "slides"
    assert domain_error(slide("cover"), slide("closing"), slides_max=1).path == "slides"
    assert "1 slayt" in domain_error(slide("cover"), slide("closing"), slides_max=1).reason


@pytest.mark.parametrize(("layout", "override", "path"), [
    ("cover", {"title": " "}, "slides[0].vars.title"),
    ("section", {"subtitle": "x" * 201}, "slides[0].vars.subtitle"),
    ("title_bullets", {"bullets": []}, "slides[0].vars.bullets"),
    ("title_bullets", {"bullets": ["m"] * 9}, "slides[0].vars.bullets"),
    ("two_column", {"left": {"bullets": ["x" * 201]}}, "slides[0].vars.left.bullets[0]"),
    ("comparison", {"left": {"bullets": ["a"]}}, "slides[0].vars.left.heading"),
    ("chart", {"chart": {"schema_version": 1, "type": "column", "categories": ["=1+1"],
                         "series": [{"name": "X", "values": [1]}]}}, "slides[0].vars.chart.categories[0]"),
    ("chart_text", {"bullets": ["a"] * 6}, "slides[0].vars.bullets"),
    ("kpis", {"kpis": [{"value": "1", "label": "a"}]}, "slides[0].vars.kpis"),
    ("kpis", {"kpis": [{"value": "1", "label": "a"}] * 5}, "slides[0].vars.kpis"),
    ("kpis", {"kpis": [{"value": "x" * 25, "label": "a"}] * 2}, "slides[0].vars.kpis[0].value"),
    ("table", {"table": {**TABLE, "rows": [["Ege"]]}}, "slides[0].vars.table.rows[0]"),
    ("table", {"table": {**TABLE, "rows": [["Ege", "-5"]]}}, "slides[0].vars.table.rows[0][1]"),
    ("table", {"table": {"header": [f"s{i}" for i in range(9)], "rows": [["a"] * 9]}}, "slides[0].vars.table.header"),
    ("timeline", {"steps": [{"label": "a", "text": "b"}] * 2}, "slides[0].vars.steps"),
    ("timeline", {"steps": [{"label": "a", "text": "b"}] * 7}, "slides[0].vars.steps"),
    ("highlight", {"statement": "x" * 161}, "slides[0].vars.statement"),
    ("closing", {"title": ""}, "slides[0].vars.title"),
])
def test_layout_variables_are_checked(layout, override, path):
    found = domain_error(slide(layout, **override))
    assert found.path == path
    assert found.reason


def test_grid_slide_checks_blocks_and_content():
    good = {"layout": "grid", "title": "Serbest", "blocks": [
        {"kind": "chart", "col": 1, "span": 8, "row": 1, "chart": LAYOUT_SAMPLES["chart"]["chart"]},
        {"kind": "kpi", "col": 9, "span": 4, "row": 1, "kpi": {"value": "%5", "label": "Pay"}},
        {"kind": "table", "col": 1, "span": 12, "row": 2, "table": TABLE}]}
    (plan,) = plans(good)
    assert [b.kind for b in plan.blocks] == [BlockKind.CHART, BlockKind.KPI, BlockKind.TABLE]
    overflow = {**good, "blocks": [{"kind": "text", "col": 9, "span": 6, "row": 1, "text": "x"}]}
    assert domain_error(overflow).path == "slides[0].blocks[0]"
    cell = {**good, "blocks": [{"kind": "table", "col": 1, "span": 12, "row": 1,
                                "table": {**TABLE, "header": ["@x", "y"]}}]}
    assert domain_error(cell).path == "slides[0].blocks[0].table.header[0]"


def test_notes_and_later_slide_paths():
    assert domain_error(slide("cover"), {**slide("section"), "notes": " "}).path == "slides[1].notes"
    assert domain_error(slide("cover"), slide("kpis", kpis=[])).path == "slides[1].vars.kpis"


def test_error_message_carries_path_and_reason_not_content():
    found = domain_error(slide("table", table={**TABLE, "rows": [["Ege", "=GIZLI()"]]}))
    assert "GIZLI" not in str(found)
    assert str(found).startswith("slides[0].vars.table.rows[0][1]: ")


def test_json_schema_from_contract_types_names_every_layout_and_block_kind():
    """Model aracının parametre şeması sözleşme tiplerinden kurulur (adım 10); katalog adları ve değişkenleri içinde."""
    schema = json.dumps(DECKS.json_schema())
    for layout in Layout:
        assert f'"const": "{layout}"' in schema
    for kind in BlockKind:
        assert f'"const": "{kind}"' in schema
    assert '"schema_version"' in schema
