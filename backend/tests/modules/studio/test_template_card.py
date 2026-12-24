"""SGT adım 1: şablon kart alanları — `listed` (vitrin düzeni, varsayılan true), `how_it_works` ve `data_note`.
Biçim dışı değer `template_invalid` verir (sessiz varsayılan, kırpma ya da bool zorlaması yok); kart alanları tanıma
ve talimata girmez."""
import pytest

from hisar_core.errors import AppError
from modules.studio.contract import HowItWorksStep
from modules.studio.domain.template_rules import (
    DATA_NOTE_MAX,
    HOW_IT_WORKS_MAX,
    STEP_NOTE_MAX,
    STEP_TEXT_MAX,
    parse_template,
)

RAW = {"slug": "kart-sablon", "name": "Kart", "description": "Kart alanları", "model": "strong", "tools": [],
       "system_prompt": "Kısa cevap ver."}


def _parse(**card):
    return parse_template({**RAW, **card}, max_tools=6, known_skills=set())


def _invalid(**card) -> AppError:
    with pytest.raises(AppError) as exc:
        _parse(**card)
    assert (exc.value.code, exc.value.status) == ("template_invalid", 422)
    return exc.value


def test_defaults_listed_and_empty_card():
    t = _parse()
    assert (t.listed, t.how_it_works, t.data_note) == (True, (), "")


def test_card_fields_parse_and_stay_out_of_definition():
    t = _parse(listed=False, data_note="  Yedekleri ekte ver.  ",
               how_it_works=[{"text": "Bülteni okur"}, {"text": "Rapor", "note": "İstenirse", "optional": True}])
    assert t.listed is False and t.data_note == "Yedekleri ekte ver."
    assert t.how_it_works == (HowItWorksStep("Bülteni okur"), HowItWorksStep("Rapor", "İstenirse", True))
    assert t.definition == _parse().definition
    assert not {"listed", "how_it_works", "data_note"} & set(t.definition.to_dict())


@pytest.mark.parametrize("value", ["false", "no", 0, 1, None, []])
def test_listed_must_be_real_bool(value):
    assert "listed" in _invalid(listed=value).message


@pytest.mark.parametrize("rows", [
    "Bülteni okur",                                                   # liste değil
    None,
    [{"text": "a"}] * (HOW_IT_WORKS_MAX + 1),                         # satır sınırı
    [{"text": "x" * (STEP_TEXT_MAX + 1)}],                            # metin kırpılmaz, reddedilir
    [{"text": "a", "note": "x" * (STEP_NOTE_MAX + 1)}],
    [{"text": "   "}],                                                # boş metin
    [{"note": "metinsiz"}],
    [{"text": 5}],
    [{"text": "a", "note": 5}],
    [{"text": "a", "optional": "yes"}],                               # bool(...) zorlaması yok
    [{"text": "a", "optional": 1}],
    [{"text": "a", "required": True}],                                # bilinmeyen anahtar
    ["düz metin"],
])
def test_how_it_works_format_and_limits(rows):
    assert "how_it_works" in _invalid(how_it_works=rows).message


def test_how_it_works_limits_are_inclusive():
    rows = [{"text": "x" * STEP_TEXT_MAX, "note": "y" * STEP_NOTE_MAX, "optional": False}] * HOW_IT_WORKS_MAX
    assert len(_parse(how_it_works=rows).how_it_works) == HOW_IT_WORKS_MAX
    assert len(_parse(data_note="z" * DATA_NOTE_MAX).data_note) == DATA_NOTE_MAX


@pytest.mark.parametrize("value", ["z" * (DATA_NOTE_MAX + 1), 5, ["a"], None])
def test_data_note_format_and_limit(value):
    assert "data_note" in _invalid(data_note=value).message
