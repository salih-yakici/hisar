"""MAY adım 2: asistan tanımında gelişmiş model ayarları (`sampling`, ad → değer). Rolün modelinin şeması verilince
ona göre, verilmeyince yalnızca ad ve geçerli sınıra göre denetlenir; düşen her ad 422 `sampling.<ad>`. Boş değer
sözlüğe yazılmaz (kayıtlı sürümlerin parmak izi değişmez); şablon taşımaz, dışa aktarma yazmaz, şablon güncellemesi
asistanın değerini korur."""
import pytest

from hisar_core.errors import AppError
from modules.inference.contract import SamplingName, SamplingParam
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import Definition, fingerprint
from modules.studio.domain.template_export import export_template
from modules.studio.domain.template_rules import parse_template
from modules.studio.domain.template_update import apply_template
from tests.modules.studio.test_retrieval_mode import CATALOG, COLLECTION, STORED, STORED_FINGERPRINT

SCHEMA = {"strong": (SamplingParam(SamplingName.TOP_P, False, 0.05, 1.0, 0.8, 0.05),
                     SamplingParam(SamplingName.TOP_K, True, 1, 100, 20)),
          "medium": ()}
RAW = {"slug": "belge-ayar", "name": "Belge", "description": "Açıklama", "model": "strong",
       "tools": ["search_documents"], "system_prompt": "Talimat"}


def _defn(sampling: dict[str, object], model: str = "strong") -> Definition:
    return Definition(model, "Talimat", ("search_documents",), sampling=sampling)  # type: ignore[arg-type]


def test_definition_stays_hashable_and_template_update_does_not_share_the_dict():
    d = _defn({"top_k": 20})
    assert hash(d) == hash(_defn({"top_k": 40}))                   # alan hash'e girmez, eşitliğe girer
    assert d != _defn({"top_k": 40})
    template = parse_template(RAW, max_tools=6, known_skills=set()).definition
    assert apply_template(d, template, frozenset()).sampling is not d.sampling


def test_value_in_schema_is_kept_and_round_trips():
    d = _defn({"top_k": 40.0, "top_p": 0.9}).validated(6, sampling_params=SCHEMA)
    assert d.sampling == {"top_k": 40, "top_p": 0.9} and isinstance(d.sampling["top_k"], int)
    assert d.to_dict()["sampling"] == {"top_k": 40, "top_p": 0.9}
    assert Definition.from_dict(d.to_dict()) == d


@pytest.mark.parametrize("sampling,model,bad", [
    ({"min_p": 0.1}, "strong", ["min_p"]),                     # model bu parametreyi açmamış
    ({"top_k": 20}, "medium", ["top_k"]),                      # şemasız model: hiçbir ad geçmez
    ({"top_k": 101, "top_p": 0.9}, "strong", ["top_k"]),       # aralık dışı
    ({"top_k": 20.5}, "strong", ["top_k"]),                    # tamsayı alanda kesir
    ({"model": 1, "top_p": 0.01}, "strong", ["model", "top_p"]),
])
def test_value_outside_model_schema_is_rejected_with_field(sampling, model, bad):
    with pytest.raises(AppError) as e:
        _defn(sampling, model).validated(6, sampling_params=SCHEMA)
    assert (e.value.code, e.value.status) == ("validation_error", 422)
    assert e.value.details == [{"field": f"sampling.{name}", "issue": "invalid"} for name in bad]


def test_without_schema_only_name_and_valid_bounds_are_checked():
    """Taslak ve ölçüm kurulumu (şema verilmez): kapalı ad listesi ve vLLM'in geçerli sınırı."""
    assert _defn({"min_p": 0.3, "top_k": 500}).validated(6).sampling == {"min_p": 0.3, "top_k": 500}
    for bad in ({"temperature": 0.5}, {"top_k": 0}, {"top_p": 1.5}, {"presence_penalty": 3}):
        with pytest.raises(AppError) as e:
            _defn(bad).validated(6)
        assert e.value.details == [{"field": f"sampling.{next(iter(bad))}", "issue": "invalid"}]


def test_empty_is_not_written_and_stored_fingerprint_is_unchanged():
    d = Definition.from_dict(STORED)
    assert d.sampling == {} and "sampling" not in d.to_dict()
    assert d.to_dict() == STORED and fingerprint(d, [COLLECTION]) == STORED_FINGERPRINT
    assert "sampling" not in _defn({}).validated(6, sampling_params=SCHEMA).to_dict()
    assert fingerprint(Definition.from_dict({**STORED, "sampling": {"top_k": 20}}), [COLLECTION]) != STORED_FINGERPRINT


def test_broken_stored_value_skips_non_numbers():
    stored = {**STORED, "sampling": {"top_k": 20, "top_p": "0.8", "min_p": True, "x": None}}
    assert Definition.from_dict(stored).sampling == {"top_k": 20}
    assert Definition.from_dict({**STORED, "sampling": [1]}).sampling == {}


def test_template_does_not_carry_sampling():
    with pytest.raises(AppError) as e:
        parse_template({**RAW, "sampling": {"top_k": 20}}, max_tools=6, known_skills=set())
    assert (e.value.code, e.value.status) == ("template_invalid", 422) and "sampling" in e.value.message


def test_template_export_does_not_write_sampling():
    args = dict(catalog_skills=frozenset(load_skills(CATALOG / "skills")), cards=(), collections=0, groups=0,
                max_tools=6)
    doc = export_template("belge", "Belge", "Açıklama", _defn({"top_k": 20}), **args).document
    assert "sampling" not in doc
    assert parse_template(doc, max_tools=6, known_skills=set()).definition.sampling == {}   # yükleyiciden geçer


def test_template_update_keeps_the_assistant_value():
    template = parse_template(RAW, max_tools=6, known_skills=set()).definition
    assert apply_template(_defn({"top_k": 20}), template, frozenset()).sampling == {"top_k": 20}
