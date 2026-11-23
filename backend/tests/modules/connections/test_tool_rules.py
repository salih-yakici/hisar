"""Araç kuralları (ADR-049): koşullar, ilk eşleşen, allow istisnası, kapsam, doğrulama."""
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.connections.contract import Condition, ToolRule, condition_holds, evaluate
from modules.connections.domain.tool_rules import clean_rule, schema_warnings

ARGS = {"projectKey": "SCRUM", "gun": 3, "fields": {"project": {"key": "scrum"}, "labels": ["a"]}, "note": ""}


@pytest.mark.parametrize(("field", "op", "value", "ok"), [
    ("projectKey", "eq", "scrum", True),
    ("projectKey", "neq", "OPS", True),
    ("fields.project.key", "eq", "SCRUM", True),
    ("projectKey", "contains", "cru", True),
    ("projectKey", "starts_with", "SC", True),
    ("projectKey", "in", ["OPS", "SCRUM"], True),
    ("projectKey", "not_in", ["OPS"], True),
    ("gun", "lte", "5", True),
    ("gun", "gte", "5", False),
    ("gun", "lte", "2,5", False),
    ("yok", "missing", None, True),
    ("not", "missing", None, True),
    ("projectKey", "exists", None, True),
    ("yok", "eq", "x", False),
    ("yok", "neq", "x", True),
    ("projectKey", "matches", "^SC.+M$", True),
    ("fields.labels.0", "eq", "A", True),
])
def test_conditions(field, op, value, ok):
    assert condition_holds(Condition(field, op, value), ARGS) is ok


def _rule(name, effect, conds=(), tool="createJiraIssue", pos=0, **kw):
    return ToolRule(None, name, "jira", tool, tuple(conds), effect, position=pos, **kw)


def test_first_match_allow_exception_and_scope():
    rules = [_rule("istisna", "allow", [Condition("projectKey", "eq", "SCRUM")], pos=0),
             _rule("hepsi engelli", "deny", pos=1)]
    assert evaluate(rules, "jira", "createJiraIssue", {"projectKey": "SCRUM"}, "a", "portal", write=True).effect == "allow"
    v = evaluate(rules, "jira", "createJiraIssue", {"projectKey": "OPS"}, "a", "portal", write=True)
    assert v.effect == "deny" and v.rule.name == "hepsi engelli"
    scoped = [_rule("yalnızca api", "deny", channels=("api",)), _rule("yalnızca b", "deny", assistants=("b",))]
    assert evaluate(scoped, "jira", "createJiraIssue", {}, "a", "portal", write=True).effect is None
    assert evaluate(scoped, "jira", "createJiraIssue", {}, "a", "api", write=True).effect == "deny"
    assert evaluate(scoped, "jira", "createJiraIssue", {}, "b", "portal", write=True).effect == "deny"
    assert evaluate([_rule("kapalı", "deny", enabled=False)], "jira", "createJiraIssue", {}, "a", "portal",
                    write=True).effect is None
    assert evaluate([_rule("başka", "deny")], "jira", "getJiraIssue", {}, "a", "portal", write=False).effect is None


def test_approve_skipped_for_read_tools_and_wildcard():
    rules = [_rule("onay", "approve", tool="*"), _rule("okuma engeli", "deny", tool="*", pos=1)]
    assert evaluate(rules, "jira", "searchJiraIssuesUsingJql", {}, "a", "portal", write=False).effect == "deny"
    assert evaluate(rules, "jira", "createJiraIssue", {}, "a", "portal", write=True).effect == "approve"


def test_clean_rule_validation():
    writes, known = frozenset({"createJiraIssue"}), frozenset({"createJiraIssue", "getJiraIssue"})
    ok = clean_rule(_rule("  Gün  sınırı ", "deny", [Condition(" gun ", "lte", "5")]), writes, known)
    assert ok.name == "Gün sınırı" and ok.conditions[0].field == "gun"
    for bad in (_rule("", "deny"), _rule("x", "kaldır"), _rule("x", "deny", tool="yokArac"),
                _rule("x", "approve", tool="getJiraIssue"),
                _rule("x", "deny", [Condition("gun", "lte", "beş")]),
                _rule("x", "deny", [Condition("", "eq", "a")]),
                _rule("x", "deny", [Condition("a", "matches", "(a+)+")]),
                _rule("x", "deny", [Condition("a", "eq", "1")] * 11),
                _rule("x", "deny", channels=("sms",))):
        with pytest.raises(AppError):
            clean_rule(bad, writes, known)
    listed = clean_rule(_rule("l", "deny", [Condition("p", "in", "SCRUM, OPS")]), writes, known)
    assert listed.conditions[0].value == ["SCRUM", "OPS"]


def test_schema_warnings():
    schema = {"type": "object", "properties": {"fields": {"type": "object", "properties": {"project": {}}}}}
    rule = _rule("r", "deny", [Condition("fields.project", "exists"), Condition("fields.yok", "exists")])
    assert schema_warnings(rule, schema) == ("“fields.yok” aracın girdi şemasında yok",)


def test_auto_only_in_task_channel_after_narrowing_rules():
    """ADR-049 eki: `auto` onayı kaldıran tek sonuç — yalnızca görev kanalında ve yazma aracında; `deny` / `approve`
    sıradan bağımsız önce gelir."""
    auto = _rule("SCRUM kendisi", "auto", [Condition("projectKey", "eq", "SCRUM")], pos=0, channels=("task",))
    deny = _rule("OPS yasak", "deny", [Condition("projectKey", "eq", "OPS")], pos=1)
    approve = _rule("çok gün", "approve", [Condition("gun", "gte", "5")], pos=2)
    rules = [auto, deny, approve]
    assert evaluate(rules, "jira", "createJiraIssue", ARGS, "a", "task", write=True).effect == "auto"
    assert evaluate(rules, "jira", "createJiraIssue", {**ARGS, "projectKey": "OPS"}, "a", "task", write=True).effect \
        == "deny"
    assert evaluate(rules, "jira", "createJiraIssue", {**ARGS, "gun": 9}, "a", "task", write=True).effect == "approve"
    assert evaluate(rules, "jira", "createJiraIssue", ARGS, "a", "portal", write=True).effect is None   # başka kanal
    assert evaluate(rules, "jira", "createJiraIssue", ARGS, "a", "task", write=False).effect is None    # okuma aracı
    assert evaluate(rules, "jira", "createJiraIssue", {**ARGS, "projectKey": "X"}, "a", "task", write=True).effect is None


def test_clean_auto_rule_single_write_tool_task_channel():
    write = frozenset({"createJiraIssue"})
    cleaned = clean_rule(_rule("kendisi", "auto"), write, None)
    assert cleaned.channels == ("task",)                                     # kanal görevle sınırlanır
    for bad in (_rule("hepsi", "auto", tool="*"), _rule("okuma", "auto", tool="getIssue"),
                _rule("portal", "auto", channels=("portal",))):
        with pytest.raises(AppError) as exc:
            clean_rule(bad, write, None)
        assert exc.value.code == "tool_rule_invalid"


def test_second_effect_by_channel_and_narrowing():
    """KK-B: `second` portal ve görevde ikinci onay; önizleme / değerlendirmede `approve` (kuru), API ve gömmede
    `deny` (ikinci kişiye sorulamayan kanalda işlem yapılmaz); okuma aracında atlanır, `auto`'nun önüne geçer."""
    second = _rule("Acil iş dört göz", "second", [Condition("priority", "eq", "Highest")], pos=1)
    auto = _rule("SCRUM kendisi", "auto", pos=0, channels=("task",))
    rules = [auto, second]
    urgent = {**ARGS, "priority": "Highest"}
    expected = {"portal": "second", "task": "second", "preview": "approve", "eval": "approve", "api": "deny",
                "embed": "deny"}
    for channel, effect in expected.items():
        assert evaluate(rules, "jira", "createJiraIssue", urgent, "a", channel, write=True).effect == effect, channel
    assert evaluate(rules, "jira", "createJiraIssue", urgent, "a", "portal", write=False).effect is None    # okuma
    assert evaluate(rules, "jira", "createJiraIssue", ARGS, "a", "task", write=True).effect == "auto"


def test_clean_second_rule_write_tool_and_approvers():
    write = frozenset({"createJiraIssue"})
    approver = "5F0C2B9E-0A6B-4F7E-9C3D-1E2F3A4B5C6D"
    cleaned = clean_rule(replace(_rule("dört göz", "second"), approvers=(approver, approver.lower())), write, None)
    assert cleaned.approvers == (approver.lower(),)                           # tekil, küçük harf
    assert clean_rule(replace(_rule("onay", "approve"), approvers=(approver,)), write, None).approvers == ()
    for bad in (_rule("okuma", "second", tool="getIssue"), replace(_rule("bozuk", "second"), approvers=("ayse",))):
        with pytest.raises(AppError) as exc:
            clean_rule(bad, write, None)
        assert exc.value.code == "tool_rule_invalid"
