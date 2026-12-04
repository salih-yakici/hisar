"""BGD adım 3: asistan tanımında özetten sonra aynen kalan kısım (`context_keep_pct`, özet eşiğinin yüzdesi). Boş →
kurumun `context_summary_keep_pct` ayarı (K2: asistanın değeri varsa onun yerine geçer); aralık kurum ayarınınkiyle
aynı (`BOUNDS`). Boş değer sözlüğe yazılmaz: kayıtlı sürümlerin parmak izi değişmez (`retrieval_mode` deseni)."""
import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import CONTEXT_KEEP_PCT_RANGE, Definition, fingerprint
from modules.studio.domain.template_export import export_template
from modules.studio.domain.template_rules import parse_template
from tests.modules.studio.test_retrieval_mode import CATALOG, COLLECTION, STORED, STORED_FINGERPRINT

LOW, HIGH = BOUNDS[Limit.CONTEXT_SUMMARY_KEEP_PCT]
RAW = {"slug": "belge-kalan", "name": "Belge", "description": "Açıklama", "model": "strong",
       "tools": ["search_documents"], "system_prompt": "Talimat"}


def _defn(pct: object) -> Definition:
    return Definition("strong", "Talimat", ("search_documents",), context_keep_pct=pct)  # type: ignore[arg-type]


def test_range_is_the_tenant_setting_range():
    assert CONTEXT_KEEP_PCT_RANGE == (LOW, HIGH) == (10, 60)


@pytest.mark.parametrize("pct", [LOW, 40, HIGH])
def test_value_in_range_is_kept_and_round_trips(pct):
    d = _defn(pct).validated(6)
    assert d.context_keep_pct == pct and d.to_dict()["context_keep_pct"] == pct
    assert Definition.from_dict(d.to_dict()) == d


@pytest.mark.parametrize("pct", [LOW - 1, HIGH + 1, 0, -5, True, 40.0, "40"])
def test_value_outside_range_or_not_whole_is_rejected(pct):
    with pytest.raises(AppError) as e:
        _defn(pct).validated(6)
    assert (e.value.code, e.value.status) == ("validation_error", 422)
    assert e.value.details == [{"field": "context_keep_pct", "issue": f"range:{LOW}-{HIGH}"}]


def test_empty_is_not_written_and_stored_fingerprint_is_unchanged():
    d = Definition.from_dict(STORED)
    assert d.context_keep_pct is None and "context_keep_pct" not in d.to_dict()
    assert d.to_dict() == STORED and fingerprint(d, [COLLECTION]) == STORED_FINGERPRINT
    assert _defn(None).validated(6).context_keep_pct is None
    assert fingerprint(Definition.from_dict({**STORED, "context_keep_pct": 30}), [COLLECTION]) != STORED_FINGERPRINT


@pytest.mark.parametrize("value", ["40%", 40.5, True, None, [40]])
def test_broken_stored_value_reads_as_tenant_setting(value):
    assert Definition.from_dict({**STORED, "context_keep_pct": value}).context_keep_pct is None


def test_template_export_carries_the_value_and_omits_empty():
    args = dict(catalog_skills=frozenset(load_skills(CATALOG / "skills")), cards=(), collections=0, groups=0,
                max_tools=6)
    assert export_template("belge", "Belge", "Açıklama", _defn(25), **args).document["context_keep_pct"] == 25
    assert "context_keep_pct" not in export_template("belge", "Belge", "Açıklama", _defn(None), **args).document


def test_parse_template_reads_the_field():
    assert parse_template({**RAW, "context_keep_pct": 30}, max_tools=6,
                          known_skills=set()).definition.context_keep_pct == 30
    assert parse_template(RAW, max_tools=6, known_skills=set()).definition.context_keep_pct is None


@pytest.mark.parametrize("value", [LOW - 1, HIGH + 1, "40%", "40", 40.0, True, None, [40]])
def test_parse_template_rejects_out_of_range_or_not_whole(value):
    """Şablonda yanlış yazılmış değer yükleme hatasıdır; saklı veride bozuk değer kurum ayarına döner (yukarıda)."""
    with pytest.raises(AppError) as e:
        parse_template({**RAW, "context_keep_pct": value}, max_tools=6, known_skills=set())
    assert (e.value.code, e.value.status) == ("template_invalid", 422)
