"""Araç → bekleme ifadesi türü (göç 0096)."""
import pytest

from modules.harness.domain.wait import wait_kind


@pytest.mark.parametrize("tool,kind", [
    ("search_documents", "documents"), ("get_document", "documents"), ("mcp:jira:search_issues", "system"),
    ("calculate", "calculation"), ("run_code", "code"), ("list_files", "code"), ("browser_navigate", "web"),
    ("ask_assistant", "delegate"), ("assistant:ik", "delegate"), ("sub_task:rapor", "delegate"),
    ("remember_user", "memory"), ("search_tools", "general"), ("skill:ozet", "general"), ("write_todos", "general"),
    ("current_time", None),
])
def test_wait_kind(tool, kind):
    assert wait_kind(tool) == kind
