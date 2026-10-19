"""Araç argümanı örüntüleri (ADR-047): içerir / eşit / düzenli ifade; felaket geri izleme kalıbı reddedilir."""
import pytest

from hisar_core.errors import AppError
from modules.evaluation.contract import args_match, pattern_check, pattern_matches, tool_matches


@pytest.mark.parametrize(("pattern", "value", "ok"), [
    ("SCRUM", "project = scrum ORDER BY created", True),
    ("İzin", "yıllık izin", True),
    ("=SCRUM", "SCRUM", True),
    ("=SCRUM", "SCRUM-1", False),
    ("re:project\\s*=\\s*SCRUM", "project=SCRUM", True),
    ("re:^SCRUM-\\d+$", "SCRUM-12", True),
    ("=3", 3, True),
    # DG: argüman tipi — sprint kimliği "2" (metin) ile 2 (sayı) ayrılır
    ("sayı:=2", 2, True),
    ("sayı:=2", "2", False),
    ("sayı:", 7.5, True),
    ("sayı:", True, False),
    ("metin:", "2", True),
    ("metin:SCRUM", "SCRUM-1", True),
    ("dizi:", [1, 2], True),
    ("nesne:", {"id": 2}, True),
    ("mantıksal:", False, True),
    ("gun", {"gun": 3}, True),
])
def test_matches(pattern, value, ok):
    assert pattern_matches(pattern, value) is ok


@pytest.mark.parametrize("bad", ["", "re:(a+)+$", "re:(x*)*", "re:([a-z]+){2,}", "re:[unclosed", "x" * 201])
def test_check_rejects(bad):
    with pytest.raises(AppError):
        pattern_check(bad)


def test_tool_matches_mcp_builtin_and_delegate():
    assert tool_matches("searchJiraIssuesUsingJql", "mcp:Atlassian Cloud/searchJiraIssuesUsingJql")
    assert tool_matches("Atlassian Cloud/searchJiraIssuesUsingJql",
                                 "mcp:Atlassian Cloud/searchJiraIssuesUsingJql")
    assert not tool_matches("createJiraIssue", "mcp:Atlassian Cloud/searchJiraIssuesUsingJql")
    assert tool_matches("kod_calistir", "kod_calistir")
    assert tool_matches("asistana_sor", "asistan:politika")
    assert tool_matches("politika", "asistan:politika")


def test_args_match_requires_every_field():
    assert args_match({"jql": "SCRUM"}, {"jql": "project = SCRUM", "limit": 5})
    assert not args_match({"jql": "SCRUM", "limit": "=10"}, {"jql": "project = SCRUM", "limit": 5})
    assert not args_match({"x": "a"}, {})
    assert args_match(None, {"anything": 1})


def test_typed_pattern_validates_its_rest():
    assert pattern_check("sayı:") == "sayı:"
    assert pattern_check("sayı:=2") == "sayı:=2"
    with pytest.raises(AppError):
        pattern_check("metin:re:(a+)+")                       # tip önekinden sonrası da güvenlik denetiminden geçer
