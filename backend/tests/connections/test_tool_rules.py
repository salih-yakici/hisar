"""Araç kuralları (ADR-049): koşullar, ilk eşleşen, allow istisnası, kapsam, doğrulama."""
import pytest

from hisar_core.errors import AppError
from modules.connections.contract import Condition, ToolRule, condition_holds, evaluate
from modules.connections.domain.tool_rules import clean_rule, schema_warnings

ARGS = {"projectKey": "SCRUM", "gun": 3, "fields": {"project": {"key": "scrum"}, "labels": ["a"]}, "not": ""}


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
    assert evaluate(rules, "jira", "createJiraIssue", {"projectKey": "SCRUM"}, "a", "portal", True).effect == "allow"
    v = evaluate(rules, "jira", "createJiraIssue", {"projectKey": "OPS"}, "a", "portal", True)
    assert v.effect == "deny" and v.rule.name == "hepsi engelli"
    scoped = [_rule("yalnızca api", "deny", channels=("api",)), _rule("yalnızca b", "deny", assistants=("b",))]
    assert evaluate(scoped, "jira", "createJiraIssue", {}, "a", "portal", True).effect is None
    assert evaluate(scoped, "jira", "createJiraIssue", {}, "a", "api", True).effect == "deny"
    assert evaluate(scoped, "jira", "createJiraIssue", {}, "b", "portal", True).effect == "deny"
    assert evaluate([_rule("kapalı", "deny", enabled=False)], "jira", "createJiraIssue", {}, "a", "portal",
                    True).effect is None
    assert evaluate([_rule("başka", "deny")], "jira", "getJiraIssue", {}, "a", "portal", False).effect is None


def test_approve_skipped_for_read_tools_and_wildcard():
    rules = [_rule("onay", "approve", tool="*"), _rule("okuma engeli", "deny", tool="*", pos=1)]
    assert evaluate(rules, "jira", "searchJiraIssuesUsingJql", {}, "a", "portal", False).effect == "deny"
    assert evaluate(rules, "jira", "createJiraIssue", {}, "a", "portal", True).effect == "approve"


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
