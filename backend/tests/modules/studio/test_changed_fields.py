"""Değişen ayarların adı (IAK sürüm 3): saf kural; her tanım alanı kendi adıyla çıkar, iç anahtar ve değer çıkmaz."""
from dataclasses import fields, replace
from uuid import uuid4

import pytest

from apps.shared.api.templates import DefinitionIO
from modules.studio.contract import (
    Definition,
    Delegate,
    OutcomeSchema,
    RetrievalMode,
    VoiceChannel,
    changed_fields,
    fingerprint,
)
from modules.studio.contract.plan_mode import PlanMode, WorkflowStep
from modules.studio.domain.four_eyes import definition_changes

BASE = Definition("strong", "Talimat", ())
CHANGES = {
    "model": "fast", "system_prompt": "Başka", "tools": ("calculator",), "temperature": 0.9, "output_format": "text",
    "max_tool_calls": 3, "skills": ("ozet",), "mcp": ("crm",), "stream": False, "mcp_write": True, "code_exec": True,
    "api_write": "auto", "api_auto_tools": ("yaz",), "delegates": (Delegate("ik", "izin sorusu"),),
    "code_network": True, "task_memory": True, "browser": True, "browser_read_only": True, "subtasks": True,
    "plan_approval": True, "user_memory": True, "assistant_memory": True, "plan_mode": PlanMode.ALWAYS,
    "workflow": (WorkflowStep("Adım metni"),), "voice": VoiceChannel(greeting="Selam"),
    "retrieval_mode": RetrievalMode.AUTO, "outcome": OutcomeSchema(name="Sonuç"), "context_keep_pct": 30,
    "sampling": {"top_p": 0.5}, "guard_profile": str(uuid4()), "semantic_guard": False, "guard_enabled": False,
    "reasoning_effort": "high"}
WRITE = "mcp_write_connections"                                        # etkin küme: yalnızca yazma açıkken fark


def test_every_definition_field_is_covered_and_public():
    names = {f.name for f in fields(Definition)}
    assert CHANGES.keys() | {WRITE} == names == DefinitionIO.model_fields.keys()


@pytest.mark.parametrize("name", CHANGES)
def test_each_field_is_named_alone(name):
    changed = replace(BASE, **{name: CHANGES[name]})
    assert changed_fields(BASE, changed, (), ()) == changed_fields(changed, BASE, (), ()) == [name]


def test_write_connections_compare_the_effective_set():
    before = replace(BASE, mcp=("a", "b"), mcp_write=True)
    assert changed_fields(before, replace(before, mcp_write_connections=("a",)), (), ()) == [WRITE]
    assert changed_fields(before, replace(before, mcp_write_connections=("b", "a")), (), ()) == []
    assert changed_fields(BASE, replace(BASE, mcp_write_connections=()), (), ()) == []


def test_collections_ignore_order_and_every_name_is_kept():
    a, b = uuid4(), uuid4()
    assert fingerprint(BASE, (a, b)) == fingerprint(BASE, (b, a)) and changed_fields(BASE, BASE, (a, b), (b, a)) == []
    assert changed_fields(BASE, BASE, (a,), (a, b)) == ["collections"]
    everything = replace(BASE, **CHANGES)
    assert changed_fields(BASE, everything, (), (a,)) == [*sorted([*CHANGES, WRITE]), "collections"]


def test_list_is_not_cut_like_the_approval_summary(monkeypatch):
    """Onay özeti 40 satırda kesilir; bugünkü alan sayısı oraya varmadığı için sınır burada küçültülür."""
    monkeypatch.setattr("modules.studio.domain.four_eyes.SUMMARY_MAX", 2)
    everything = replace(BASE, **CHANGES)
    assert len(definition_changes(BASE, everything)) == 2
    assert len(changed_fields(BASE, everything, (), ())) == len(CHANGES) + 1
