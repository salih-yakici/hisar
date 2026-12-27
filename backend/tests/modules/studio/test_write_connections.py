"""Sistem başına yazma izni (ARC adım 5, ADR-040 eki): etkin küme, kaydetme isteğinin birleştirilmesi, eski tanımın
sözlüğü ve parmak izi, dört göz (genişleme ve özet), bağımlılık uyarıları, şablon güncellemesi ve dışa aktarma."""
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import Definition, fingerprint, write_connections
from modules.studio.domain.dependencies import Connection, TenantState, definition_issues
from modules.studio.domain.four_eyes import definition_changes, widens_write
from modules.studio.domain.template_export import export_template
from modules.studio.domain.template_rules import parse_template
from modules.studio.domain.template_update import apply_template
from modules.studio.domain.write_request import requested_write
from tests.modules.studio.test_retrieval_mode import CATALOG, COLLECTION

# ARC öncesi kaydedilmiş, yazması açık tanım ve ARC öncesi kodun (68fa3a6b) verdiği parmak izi
STORED = {"model": "strong", "system_prompt": "Adım adım çalış.", "tools": ["search_documents"], "temperature": 0.2,
          "output_format": "markdown", "max_tool_calls": 8, "skills": [], "mcp": ["ik-sistemi", "jira"], "stream": True,
          "mcp_write": True, "code_exec": False, "api_write": "auto", "api_auto_tools": ["izin_talebi"], "delegates": []}
STORED_FINGERPRINT = "53977ef57a859ad1133cd38579e734da70516ae27ffbf1241d96699bed317c80"


def _d(mcp=("a", "b"), write=True, chosen: tuple[str, ...] | None = None, **kw) -> Definition:
    return Definition("strong", "x", (), mcp=mcp, mcp_write=write, mcp_write_connections=chosen, **kw)


@pytest.mark.parametrize(("write", "chosen", "expected"), [
    (True, None, ("a", "b")), (True, (), ()), (True, ("b",), ("b",)), (True, ("b", "a"), ("a", "b")),
    (True, ("b", "silinen"), ("b",)), (True, ("silinen",), ()),
    (False, None, ()), (False, (), ()), (False, ("a", "b"), ()), (False, ("silinen",), ()),
])
def test_effective_set_truth_table(write, chosen, expected):
    assert write_connections(_d(write=write, chosen=chosen)) == expected


def test_old_definition_keeps_dict_and_fingerprint_and_empty_list_is_not_none():
    old = Definition.from_dict(STORED)
    assert old.mcp_write_connections is None and write_connections(old) == ("ik-sistemi", "jira")
    assert old.to_dict() == STORED and fingerprint(old, [COLLECTION]) == STORED_FINGERPRINT
    assert old.validated(6).to_dict() == STORED
    none, empty = _d(write=False), _d(write=False, chosen=())
    assert "mcp_write_connections" not in none.to_dict() and empty.to_dict()["mcp_write_connections"] == []
    for d in (none, empty, _d(chosen=("b",))):
        assert Definition.from_dict(d.to_dict()) == d
    assert fingerprint(none, []) != fingerprint(empty, [])


@pytest.mark.parametrize("broken", ["ik", 3, True, {"ik": True}])
def test_broken_stored_list_does_not_widen(broken):
    assert write_connections(Definition.from_dict({**STORED, "mcp_write_connections": broken})) == ()


def test_validation_narrows_list_to_selected_systems():
    systems = ("ik-sistemi", "crm")
    d = _d(systems, chosen=("crm", "silinen", "crm")).validated(6)
    assert (d.mcp_write, d.mcp_write_connections) == (True, ("crm",))
    closed = _d(systems, chosen=("silinen",), api_write="approve").validated(6)
    assert (closed.mcp_write, closed.mcp_write_connections, closed.api_write) == (False, (), "off")
    # Doğrulama listeyi kapalı `mcp_write`'a karşı geçerli saymaz (alt görev daraltması)
    assert write_connections(_d(systems, write=False, chosen=("crm",)).validated(6)) == ()


@pytest.mark.parametrize(("request_", "previous", "write", "chosen"), [
    # istekte liste var: `mcp_write` ondan türetilir
    (_d(write=False, chosen=("a",)), None, True, ("a",)),
    (_d(write=True, chosen=()), _d(), False, ()),
    (_d(chosen=("a", "silinen")), _d(chosen=("b",)), True, ("a",)),
    # liste yok, kayıtta açık liste: korunur; `mcp_write: false` boşaltır; kendiliğinden büyümez
    (_d(), _d(chosen=("a",)), True, ("a",)),
    (_d(mcp=("a", "b", "c")), _d(chosen=("a",)), True, ("a",)),
    (_d(mcp=("b",)), _d(chosen=("a",)), False, ()),
    (_d(write=False), _d(chosen=("a",)), False, ()),
    (_d(), _d(write=False, chosen=()), False, ()),
    # liste yok, kayıt eski: aynı seçimde alan boş kalır, seçim değişince açık listeye geçer (yeni sistem kapalı)
    (_d(), _d(), True, None),
    (_d(mcp=("b", "a")), _d(), True, None),
    (_d(mcp=("a", "b", "c")), _d(), True, ("a", "b")),
    (_d(mcp=("b",)), _d(), True, ("b",)),
    (_d(mcp=("c",)), _d(), False, ()),
    (_d(write=False), _d(), False, None),
    (_d(), _d(write=False), True, None),
    (_d(), None, True, None),
])
def test_request_is_merged_with_stored_draft(request_, previous, write, chosen):
    merged = requested_write(request_, previous)
    assert (merged.mcp_write, merged.mcp_write_connections) == (write, chosen)
    assert replace(merged, mcp_write=request_.mcp_write, mcp_write_connections=request_.mcp_write_connections) == request_


def test_four_eyes_sees_new_writable_system():
    assert widens_write(_d(chosen=("a",)), _d(chosen=("a", "b")))
    assert widens_write(_d(chosen=("a",)), _d())                             # liste → alan yok (sürüm geri alma)
    assert widens_write(_d(mcp=("a",)), _d())                                # eski kural: sistem eklemek de genişletir
    assert widens_write(None, _d(chosen=("a",)))
    assert not widens_write(_d(mcp=("a", "b")), _d(mcp=("a", "b", "c"), chosen=("a", "b")))    # eklenen kapalı: onay yok
    assert not widens_write(_d(), _d(chosen=("a",))) and not widens_write(_d(chosen=("a", "b")), _d())


def test_change_summary_shows_effective_set():
    def row(before, after):
        return [(c["before"], c["after"]) for c in definition_changes(before, after)
                if c["field"] == "mcp_write_connections"]
    assert row(_d(chosen=("a",)), _d()) == [('["a"]', '["a", "b"]')]         # kalkan alan gizlenmez
    assert row(_d(), _d(chosen=("b",))) == [('["a", "b"]', '["b"]')]
    assert row(_d(), _d(write=False, chosen=())) == [('["a", "b"]', "—")]
    assert row(_d(), _d(chosen=("a", "b"))) == [] and row(None, _d(write=False, chosen=())) == []
    assert row(None, _d(chosen=("a",))) == [("—", '["a"]')]
    dropped = definition_changes(replace(_d(), browser=True), _d())
    assert [(c["field"], c["after"]) for c in dropped] == [("browser", "—")]  # sözlükten kalkan her alan görünür


def test_dependency_warnings_use_effective_set():
    state = TenantState({"a": Connection("approved", ("yaz_a",)), "b": Connection("approved", ())}, frozenset(), {})

    def kinds(d):
        return [(i.kind, i.subject) for i in definition_issues("ana", d, state, "draft")]
    assert kinds(_d()) == [] and kinds(_d(write=False, chosen=("b",))) == []
    assert kinds(_d(chosen=("b",))) == [("write_tools_gone", "b")]
    assert kinds(_d(chosen=("b",), api_write="auto", api_auto_tools=("yaz_a",))) == [
        ("write_tools_gone", "b"), ("auto_tool_stale", "yaz_a")]


def test_template_update_keeps_list_and_templates_do_not_carry_it():
    raw = {"slug": "belge-ayar", "name": "Belge", "description": "Açıklama", "model": "strong", "tools": [],
           "system_prompt": "Talimat"}
    template = parse_template(raw, max_tools=6, known_skills=set()).definition
    for chosen in (None, (), ("b",)):
        assert apply_template(_d(chosen=chosen), template, frozenset()).mcp_write_connections == chosen
    with pytest.raises(AppError) as e:
        parse_template({**raw, "mcp_write_connections": ["a"]}, max_tools=6, known_skills=set())
    assert (e.value.code, e.value.status) == ("template_invalid", 422) and "mcp_write_connections" in e.value.message
    out = export_template("belge", "Belge", "Açıklama", _d(chosen=("b",)), cards=(), collections=0, groups=0, max_tools=6,
                          catalog_skills=frozenset(load_skills(CATALOG / "skills")))
    assert "mcp_write_connections" not in str(out.document) and out.dropped["yazma ayarı"] == 1
