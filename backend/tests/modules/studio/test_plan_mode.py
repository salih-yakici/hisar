"""PY adım 1: asistan tanımında plan modu (`plan_mode`) ve iş akışı (`workflow`). Kapalı mod ve boş iş akışı sözlüğe
yazılmaz; eski `planning: true` anahtarı `when_needed` okunur (K3); plan modu kapalıyken iş akışı ve plan onayı 422."""
from typing import cast

import pytest

from hisar_core.errors import AppError
from modules.studio.contract import WORKFLOW_MAX, Definition, PlanMode, WorkflowStep
from modules.studio.domain.template_export import export_template
from modules.studio.domain.template_rules import parse_template

BASE = Definition("strong", "Adım adım çalış.", ("search_documents",))
RAW = {"slug": "plan-sablon", "name": "Planlı", "description": "Plan yapar", "model": "strong", "tools": [],
       "system_prompt": "Adım adım çalış."}


def _plan(**over) -> Definition:
    return Definition("strong", "Adım adım çalış.", (), **over)


def _error(d: Definition, **kw) -> AppError:
    with pytest.raises(AppError) as e:
        d.validated(6, **kw)
    assert (e.value.code, e.value.status) == ("validation_error", 422)
    return e.value


def test_off_is_default_and_not_written():
    assert BASE.plan_mode is PlanMode.OFF and BASE.workflow == ()
    d = BASE.to_dict()
    assert not {"plan_mode", "workflow", "planning"} & set(d)
    assert {m.value for m in PlanMode} == {"off", "when_needed", "always"}


@pytest.mark.parametrize("mode", [PlanMode.WHEN_NEEDED, PlanMode.ALWAYS])
def test_mode_and_workflow_round_trip(mode):
    d = _plan(plan_mode=mode, workflow=(WorkflowStep("Etkiyi bul", required=True), WorkflowStep("Rapor yaz")),
              plan_approval=True).validated(6)
    stored = d.to_dict()
    assert stored["plan_mode"] == mode.value and "planning" not in stored
    assert stored["workflow"] == [{"text": "Etkiyi bul", "required": True}, {"text": "Rapor yaz", "required": False}]
    assert Definition.from_dict(stored) == d


def test_legacy_planning_reads_as_when_needed():
    """K3: saklı `planning: true` → `when_needed`; yeniden yazılınca `plan_mode` olur (parmak izi: sözleşme testi)."""
    d = Definition.from_dict({**BASE.to_dict(), "planning": True, "plan_approval": True})
    assert d.plan_mode is PlanMode.WHEN_NEEDED and d.plan_approval
    assert d.to_dict()["plan_mode"] == "when_needed" and "planning" not in d.to_dict()
    assert Definition.from_dict({**BASE.to_dict(), "planning": False}).plan_mode is PlanMode.OFF
    with pytest.raises(TypeError):                                      # kurucu girişi kalktı (PY adım 7)
        _plan(planning=True)
    both = Definition.from_dict({**BASE.to_dict(), "planning": True, "plan_mode": "always"})
    assert both.plan_mode is PlanMode.ALWAYS                            # yeni anahtar eskisinden önce


@pytest.mark.parametrize("value", ["gelecek", "", None, 3])
def test_unknown_stored_mode_reads_as_off(value):
    assert Definition.from_dict({**BASE.to_dict(), "plan_mode": value}).plan_mode is PlanMode.OFF


def test_stored_workflow_skips_malformed_rows():
    d = Definition.from_dict({**BASE.to_dict(), "plan_mode": "always",
                              "workflow": [{"text": "Bir", "required": True}, "iki", {"required": True},
                                           {"text": "Üç", "required": "evet"}]})
    assert d.workflow == (WorkflowStep("Bir", True), WorkflowStep("Üç", False))


@pytest.mark.parametrize("over", [{"workflow": (WorkflowStep("Bul"),)}, {"plan_approval": True}])
def test_off_mode_rejects_workflow_and_plan_approval(over):
    field = next(iter(over))
    assert _error(_plan(**over)).details == [{"field": field, "issue": "plan_mode_off"}]


def test_value_outside_the_set_is_rejected():
    assert _error(_plan(plan_mode=cast(PlanMode, "hep"))).details == [{"field": "plan_mode", "issue": "enum"}]


def test_rows_are_cleaned_merged_and_bounded():
    rows = (WorkflowStep("  Etkiyi   bul "), WorkflowStep("Etkiyi bul", required=True), WorkflowStep("Yaz"))
    d = _plan(plan_mode=PlanMode.ALWAYS, workflow=rows).validated(6)
    assert d.workflow == (WorkflowStep("Etkiyi bul", True), WorkflowStep("Yaz", False))
    for bad in (WorkflowStep(" "), WorkflowStep("x" * 201)):
        _error(_plan(plan_mode=PlanMode.ALWAYS, workflow=(bad,)))
    many = tuple(WorkflowStep(f"Adım {i}") for i in range(4))
    assert _error(_plan(plan_mode=PlanMode.ALWAYS, workflow=many), max_workflow=3).details == [
        {"field": "workflow", "issue": "max:3"}]
    over_ceiling = tuple(WorkflowStep(f"Adım {i}") for i in range(WORKFLOW_MAX + 1))
    _error(_plan(plan_mode=PlanMode.ALWAYS, workflow=over_ceiling), max_workflow=1000)     # tavan: BOUNDS üstü


def test_template_reads_legacy_planning_and_rejects_bad_plan_fields():
    """Eski şablon YAML'ı (`planning: true`) `when_needed`; yanlış yazılmış mod ya da satır sessizce düşmez."""
    t = parse_template({**RAW, "planning": True}, max_tools=6, known_skills=set())
    assert t.definition.plan_mode is PlanMode.WHEN_NEEDED
    new = parse_template({**RAW, "plan_mode": "always", "workflow": [{"text": "Bul", "required": True}]},
                         max_tools=6, known_skills=set())
    assert new.definition.workflow == (WorkflowStep("Bul", True),)
    for bad in ({"plan_mode": "hep"}, {"plan_mode": "always", "workflow": ["Bul"]},
                {"plan_mode": "always", "workflow": [{"text": "Bul", "zorunlu": True}]},
                {"plan_approval": True}, {"workflow": [{"text": "Bul"}]}):
        with pytest.raises(AppError) as e:
            parse_template({**RAW, **bad}, max_tools=6, known_skills=set())
        assert (e.value.code, e.value.status) == ("template_invalid", 422)


def test_export_writes_plan_mode_and_workflow_not_planning():
    d = _plan(plan_mode=PlanMode.WHEN_NEEDED, workflow=(WorkflowStep("Bul", required=True),), plan_approval=True)
    doc = export_template("planli", "Planlı", "Plan yapar", d, catalog_skills=frozenset(), cards=(), collections=0,
                          groups=0, max_tools=6).document
    assert doc["plan_mode"] == "when_needed" and doc["workflow"] == [{"text": "Bul", "required": True}]
    assert doc["plan_approval"] and "planning" not in doc
    assert parse_template({**RAW, **{k: v for k, v in doc.items() if k != "slug"}}, max_tools=6,
                          known_skills=set()).definition.workflow == d.workflow
    off = export_template("plansiz", "Plansız", "x", BASE, catalog_skills=frozenset(), cards=(), collections=0,
                          groups=0, max_tools=6).document
    assert not {"plan_mode", "workflow", "planning"} & set(off)


@pytest.mark.parametrize("extra,mode", [({}, PlanMode.OFF), ({"plan_mode": "off"}, PlanMode.OFF),
                                        ({"plan_mode": "always"}, PlanMode.ALWAYS),
                                        ({"planning": True}, PlanMode.WHEN_NEEDED)])
def test_template_keeps_given_plan_mode_and_reads_missing_as_off(extra, mode):
    """PYV (ADR-109 Ek 1): şablonun açık modu (eski `planning` dahil) korunur; modu yazmayan şablon `off` okunur."""
    t = parse_template({**RAW, **extra}, max_tools=6, known_skills=set())
    assert t.definition.plan_mode is mode
