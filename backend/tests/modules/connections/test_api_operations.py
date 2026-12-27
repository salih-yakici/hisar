"""ARC: uç düzenlemenin saf kuralları — anlam, ad üretimi, kural taşıma, araç dönüşümü."""
from __future__ import annotations

import uuid

import pytest

from modules.connections.contract import Condition, OperationKind, ToolRule
from modules.connections.domain.api_operations import (
    as_tools,
    distinct_names,
    edited,
    rule_changes,
    same_meaning,
    same_request,
    unique_name,
    visible_name,
)
from modules.connections.domain.api_tools import Operation, Param, manual_operation

DESC = "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası."
READ = {"method": "get", "path": "/izin", "name": "izin", "description": DESC,
        "params": [{"name": "yil", "in": "query", "type": "integer"}, {"name": "ay", "in": "query"}]}
WRITE = {"method": "post", "path": "/talep", "name": "talep", "description": DESC, "params": READ["params"],
         "body": {"type": "object", "properties": {"gun": {"type": "integer"}}}}


@pytest.mark.parametrize(("base", "change", "kept"), [
    (READ, {"description": DESC + " Yeni."}, True),
    (READ, {"params": []}, True),                                       # okumada parametre anlam değil
    (READ, {"params": list(reversed(READ["params"]))}, True),
    (READ, {"path": "/baska"}, False),
    (READ, {"method": "head"}, False),
    (READ, {"kind": "write"}, False),
    (WRITE, {"description": DESC + " Yeni."}, True),
    (WRITE, {"params": [{**p, "example": 5 if p["name"] == "yil" else "x", "description": "d"}
                        for p in reversed(READ["params"])]}, True),
    (WRITE, {"params": [{**READ["params"][0], "required": True}, READ["params"][1]]}, False),
    (WRITE, {"params": [{**READ["params"][0], "type": "string"}, READ["params"][1]]}, False),
    (WRITE, {"body": {"type": "object", "properties": {"gun": {"type": "integer", "enum": [1]}}}}, False),
    (WRITE, {"body_required": True}, False),
    (WRITE, {"body": None}, False),
    (WRITE, {"method": "put"}, False),
])
def test_meaning(base, change, kept):
    old = manual_operation(base)
    assert same_meaning(old, edited(old, {**base, **change})) is kept


def test_reads_with_new_inputs_need_a_new_check():
    old = manual_operation(READ)
    assert same_request(old, edited(old, {**READ, "description": DESC + " Yeni."}))
    assert not same_request(old, edited(old, {**READ, "params": []}))


def test_kind_never_widens_silently():
    narrowed = manual_operation({**READ, "kind": "write"})
    assert edited(narrowed, READ).kind == "write"                                  # sınıf gelmedi: korunur
    assert edited(narrowed, {**READ, "method": "delete"}).kind == "destructive"


def test_openapi_schema_survives_the_form():
    complex_schema = {"type": "string", "enum": ["a", "b"], "maxLength": 5}
    body = {"type": "object", "default": {"x": 1}, "properties": {"x": {"type": "integer", "default": 2}}}
    old = Operation("op", "post", "/x", DESC, (Param("$filtre[ad]", "query", False, complex_schema),), body,
                    kind=OperationKind.WRITE)
    raw = {"method": "post", "path": "/x", "description": DESC + " Yeni.", "body": body,
           "params": [{"name": "$filtre[ad]", "in": "query", "type": None}]}
    new = edited(old, raw)
    assert (new.params[0].schema, new.body) == (complex_schema, body) and same_meaning(old, new)
    assert old.params[0].form_type() == (None, None)


def test_names_are_never_reissued_and_stay_distinct_for_the_model():
    assert unique_name("talep_ac", "ik", ["izin"]) == "talep_ac"
    assert unique_name("talep_ac", "ik", ["talep_ac"]) == "talep_ac_2"
    assert unique_name("talep_ac_2", "ik", ["izin"], ["talep_ac", "talep_ac_2"]) == "talep_ac_3"
    assert unique_name("rapor_2024", "ik", [], ["rapor_2024"]) == "rapor_2024_2"          # yıl, bizim ekimiz değil
    slug, name = "s" * 32, "n" * 64                                                        # D-E4, A-Y1
    used = [name]
    for _ in range(12):
        used.append(unique_name(used[-1], slug, [used[-1]], used[:-1]))
    assert all(len(n) <= 64 for n in used) and len({visible_name(slug, n) for n in used}) == len(used)
    twins = [Operation("a" * 40 + tail, "get", "/x", DESC) for tail in ("_bir", "_iki")]
    named = distinct_names(twins, slug)
    assert named[0].name == twins[0].name and len({visible_name(slug, o.name) for o in named}) == 2


def rule(effect, tool="talep", connection="ik", enabled=True):
    return ToolRule(uuid.uuid4(), f"{effect} kuralı", connection, tool, (Condition("gun", "gt", "3"),), effect, "Mesaj",
                    ("dokuman",), ("portal",), enabled, 4, ("x",))


def test_rules_follow_the_operation():
    rules = [rule("deny", enabled=False), rule("approve"), rule("second"), rule("auto"), rule("allow"),
             rule("deny", tool="*"), rule("deny", connection="baska"), rule("deny", tool="izin"),
             rule("auto", enabled=False)]
    moved = rule_changes(rules, "ik", "talep", "talep_2")
    assert [(c.result.effect, c.result.outcome) for c in moved] == [
        ("deny", "moved"), ("approve", "moved"), ("second", "moved"), ("auto", "disabled"), ("allow", "unmatched"),
        ("auto", "unmatched")]
    for before, c in zip(rules[:3], moved[:3], strict=True):                    # yalnızca araç adı değişir
        assert c.rule.tool == "talep_2" and {**vars(c.rule), "tool": "talep"} == vars(before)
    assert (moved[3].rule.tool, moved[3].rule.enabled) == ("talep", False)
    assert {(c.result.effect, c.result.outcome) for c in rule_changes(rules, "ik", "talep", None)} == {
        ("deny", "unmatched"), ("approve", "unmatched"), ("second", "unmatched"), ("auto", "disabled"),
        ("allow", "unmatched"), ("auto", "unmatched")}


def test_tools_match_the_bridge_listing():
    tool, = as_tools([manual_operation(WRITE)])
    assert (tool.name, tool.title, tool.read_only, tool.destructive) == ("talep", "POST /talep", False, False)
    assert tool.input_schema["properties"]["body"]["properties"] == {"gun": {"type": "integer"}}
    assert tool.schema_tokens > 20
