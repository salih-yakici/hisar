"""Form taslağında yazma (IAK 0b, ADR-044): değerlendirmede yazma aracı kuru verilir ve dışarı çıkmaz; portal "Dene"
sohbetinde ve önizlemede hâlâ verilmez."""
import pytest

from modules.harness.domain.browser import WRITE
from modules.harness.domain.policy import draft_write_allowed
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import DRAFT_SLUG
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_browser_tools import FORM, WEB_DEF, Mcp, tool_names
from tests.modules.harness.test_browser_tools import runner as browser_runner
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, SAVER, WRITE_DEF, Client, Dir, Pending

CREATE = "jira__createJiraIssue"
EVAL, RECORD = {"hisar_channel": "eval"}, {"hisar_channel": "eval", "hisar_record": True}
OTHERS = ["portal", "preview", "api", "embed", "task", "voice"]


def draft_ask(definition, **meta):
    return {"model": f"assistant:{DRAFT_SLUG}", "messages": [{"role": "user", "content": "Kayıt aç"}],
            "metadata": {"draft": {"definition": definition.to_dict(), "collection_ids": []}, **meta}}


async def run_draft(model, meta):
    client, pending = Client(), Pending()
    agent = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(), Store(), {}, Dir(),
                        client, pending=pending, checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    out = await agent.handle(PORTAL, draft_ask(WRITE_DEF, **meta))
    return out, client, pending


@pytest.mark.parametrize("meta", [EVAL, RECORD], ids=["degerlendirme", "kayit"])
async def test_draft_write_is_offered_dry_in_eval_and_never_leaves(meta):
    model = ScriptedModel(tool_call(CREATE, ARGS), answer("Önerildi."))
    out, client, pending = await run_draft(model, meta)
    assert CREATE in tool_names(model)
    (step,) = out.body["metadata"]["steps"]
    assert step["dry_run"] is True and step["arguments"]["summary"] == "Hisar deneme"
    assert client.calls == [] and pending.proposed == 0 and "pending_action" not in out.body["metadata"]


async def test_draft_try_chat_in_portal_still_has_no_write_tool():
    """"Dene": araç verilmez; model uydursa da öneri açılmaz, dışarı çıkılmaz."""
    model = ScriptedModel(tool_call(CREATE, ARGS), answer("Yapamam."))
    out, client, pending = await run_draft(model, {})
    assert CREATE not in tool_names(model) and "jira__searchJiraIssuesUsingJql" in tool_names(model)
    assert client.calls == [] and pending.proposed == 0 and "pending_action" not in out.body["metadata"]


async def test_draft_browser_write_is_dry_in_eval_and_absent_in_try_chat():
    for meta, given in ((EVAL, True), ({}, False)):
        model, sandbox, mcp = ScriptedModel(tool_call("browser_fill_form", FORM), answer("Tamam.")), FakeSandboxes(), Mcp()
        out = await browser_runner(model, sandbox, mcp).handle(PORTAL, draft_ask(WEB_DEF, **meta))
        assert bool(WRITE & set(tool_names(model))) is given and "browser_navigate" in tool_names(model)
        assert bool(out.body["metadata"]["steps"][0].get("dry_run")) is given
        assert sandbox.opened == [] and mcp.calls == []


def test_only_the_eval_channel_lifts_the_draft_exception():
    assert draft_write_allowed("eval", draft=True)
    assert [c for c in OTHERS if draft_write_allowed(c, draft=True)] == []
    assert all(draft_write_allowed(c, draft=False) for c in (*OTHERS, "eval"))       # kayıtlı asistan değişmez
