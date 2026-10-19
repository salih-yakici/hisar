"""Onayda düzenle / not düş (OT O4, ADR-076; HITL karar türleri): düzenlenen argümanla araç bir kez çalışır ve kurum
kuralı yeni argümanla yeniden değerlendirilir; not düşülünce araç çalışmaz, not modele araç sonucu olarak döner;
geçersiz karar reddedilir. Biçim bütün kanallarda aynı (`domain/decision.py`)."""
import uuid

import pytest

from hisar_core.errors import AppError
from modules.connections.contract import Condition, ToolRule
from modules.harness.domain.decision import parse
from tests.agent_service.unit.test_agent_runner import ScriptedModel, answer
from tests.agent_service.unit.test_mcp_write import ARGS, PORTAL, Client, Pending, _proposed, ask, runner


async def test_edit_runs_once_with_edited_arguments():
    pending, client = Pending(), Client()
    action_id = await _proposed(pending, client)
    edited = {**ARGS, "summary": "Düzeltilmiş başlık"}
    model = ScriptedModel(answer("Düzeltilmiş hâliyle açıldı."))
    done = await runner(model, client=client, pending=pending).handle(
        PORTAL, ask("Düzenledim", hisar_action={"id": action_id, "decision": "edit", "args": edited}))
    assert client.calls == [("sk-chat", "hx_jira-createJiraIssue", edited)]
    assert pending.edited == [uuid.UUID(action_id)]                         # denetimde işaretli
    assert done.body["metadata"]["steps"][-1]["arguments"]["summary"] == "Düzeltilmiş başlık"


async def test_edit_that_breaks_a_rule_does_not_run():
    from tests.agent_service.unit import test_mcp_write
    pending, client = Pending(), Client()
    action_id = await _proposed(pending, client)
    original = test_mcp_write.Dir.rules

    async def rules(self, tenant_id, slugs):
        return [ToolRule(uuid.uuid4(), "OPS yasak", "jira", "createJiraIssue",
                         (Condition("projectKey", "eq", "OPS"),), "deny")]
    test_mcp_write.Dir.rules = rules
    try:
        model = ScriptedModel(answer("Kural nedeniyle açılmadı."))
        await runner(model, client=client, pending=pending).handle(
            PORTAL, ask("Düzenledim", hisar_action={"id": action_id, "decision": "edit",
                                                     "args": {**ARGS, "projectKey": "OPS"}}))
    finally:
        test_mcp_write.Dir.rules = original
    assert client.calls == []
    assert "kurum kuralına takıldı" in model.calls[0][1]["messages"][-1]["content"]


async def test_respond_does_not_run_and_note_reaches_model():
    pending, client = Pending(), Client()
    action_id = await _proposed(pending, client)
    model = ScriptedModel(answer("Notunu aldım, başlığı değiştirip yeniden öneriyorum."))
    await runner(model, client=client, pending=pending).handle(
        PORTAL, ask("Not", hisar_action={"id": action_id, "decision": "respond", "message": "Başlığa tarih ekle"}))
    assert client.calls == []
    tool_result = model.calls[0][1]["messages"][-1]["content"]
    assert "YAPMADI" in tool_result and "Başlığa tarih ekle" in tool_result


@pytest.mark.parametrize("raw", [{"decision": "sil"}, {"decision": "edit"}, {"decision": "edit", "args": "x"},
                                 {"decision": "respond", "message": "  "}, {"decision": "approve", "id": "x"}])
def test_invalid_decisions_rejected(raw):
    with pytest.raises(AppError) as exc:
        parse({"id": str(uuid.uuid4()), **raw} if "id" not in raw else raw)
    assert exc.value.code == "validation_error"
