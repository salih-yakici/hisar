"""Araç argümanı örüntüleri (ADR-047): içerir / eşit / düzenli ifade; felaket geri izleme kalıbı reddedilir."""
import pytest

from hisar_core import patterns
from hisar_core.errors import AppError


@pytest.mark.parametrize(("pattern", "value", "ok"), [
    ("SCRUM", "project = scrum ORDER BY created", True),
    ("İzin", "yıllık izin", True),
    ("=SCRUM", "SCRUM", True),
    ("=SCRUM", "SCRUM-1", False),
    ("re:project\\s*=\\s*SCRUM", "project=SCRUM", True),
    ("re:^SCRUM-\\d+$", "SCRUM-12", True),
    ("=3", 3, True),
    ("gun", {"gun": 3}, True),
])
def test_matches(pattern, value, ok):
    assert patterns.matches(pattern, value) is ok


@pytest.mark.parametrize("bad", ["", "re:(a+)+$", "re:(x*)*", "re:([a-z]+){2,}", "re:[unclosed", "x" * 201])
def test_check_rejects(bad):
    with pytest.raises(AppError):
        patterns.check(bad)


def test_tool_matches_mcp_builtin_and_delegate():
    assert patterns.tool_matches("searchJiraIssuesUsingJql", "mcp:Atlassian Cloud/searchJiraIssuesUsingJql")
    assert patterns.tool_matches("Atlassian Cloud/searchJiraIssuesUsingJql",
                                 "mcp:Atlassian Cloud/searchJiraIssuesUsingJql")
    assert not patterns.tool_matches("createJiraIssue", "mcp:Atlassian Cloud/searchJiraIssuesUsingJql")
    assert patterns.tool_matches("kod_calistir", "kod_calistir")
    assert patterns.tool_matches("asistana_sor", "asistan:politika")
    assert patterns.tool_matches("politika", "asistan:politika")


def test_args_match_requires_every_field():
    assert patterns.args_match({"jql": "SCRUM"}, {"jql": "project = SCRUM", "limit": 5})
    assert not patterns.args_match({"jql": "SCRUM", "limit": "=10"}, {"jql": "project = SCRUM", "limit": 5})
    assert not patterns.args_match({"x": "a"}, {})
    assert patterns.args_match(None, {"anything": 1})
