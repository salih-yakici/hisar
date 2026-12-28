"""KGD (ADR-044, ADR-049): kaydedilmemiş ayarla deneme. Asistana özel araç kuralı denenen asistanın adıyla uygulanır;
portalda hiçbir yoldan (kök, alt görev, plan adımı, alt asistan, tarayıcı, bellek) yazma önerilmez, değerlendirmede
hepsi kayıtlı asistan gibi kuru kalır."""
import uuid
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.connections.contract import ToolRule
from modules.harness.domain.assistant import GENERAL_ASSISTANT
from modules.harness.domain.run_context import RunContext
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.long_memory import note_key, user_namespace
from modules.harness.services.toolbox import McpBinding
from modules.harness.services.write_gate import WriteGate
from modules.studio.contract import DRAFT_SLUG, Definition, Delegate, PlanMode
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_browser_tools import FORM, WEB_DEF, Mcp
from tests.modules.harness.test_browser_tools import runner as browser_runner
from tests.modules.harness.test_long_memory import MANAGER, _store
from tests.modules.harness.test_mcp_write import API, ARGS, PORTAL, SAVER, WRITE_DEF, Client, Dir, Pending
from tests.modules.harness.test_plan import PLAN_CALL, done, plan, step
from tests.modules.harness.test_subtask import skill

NAME = "jira-asistani"                                # denenen kayıtlı asistan
READ, CREATE = "jira__searchJiraIssuesUsingJql", "jira__createJiraIssue"
EVAL = {"hisar_channel": "eval"}
READ_CALL, WRITE_CALL = tool_call(READ, {"jql": "x"}, cid="oku"), tool_call(CREATE, ARGS, cid="yaz")
SUB_DEF = replace(WRITE_DEF, subtasks=True, skills=("kayit",))
PLAN_DEF = replace(WRITE_DEF, plan_mode=PlanMode.WHEN_NEEDED, skills=("kayit",))
TOP_DEF = Definition("medium", "Üst.", (), 0.1, delegates=(Delegate("alt", "kayıt"),))
SUB_CALL = tool_call("sub_task", {"skill": "kayit", "task": "Yap"}, cid="s")
ASK_CALL = tool_call("ask_assistant", {"assistant": "alt", "question": "Yap"}, cid="a")

# Aracın çağrıldığı yer: denenen tanım ve modelin betiği (`call` araç çağrısı)
PATHS = {
    "kok": (WRITE_DEF, lambda call: (call, answer("Tamam."))),
    "alt_gorev": (SUB_DEF, lambda call: (SUB_CALL, call, done(), answer("Tamam."))),
    "plan_adimi": (PLAN_DEF, lambda call: (PLAN_CALL, plan(step("Yap", skill="kayit")), call, done(), answer("Tamam."))),
    "alt_asistan": (TOP_DEF, lambda call: (ASK_CALL, call, answer("Bitti."), answer("Tamam."))),
}
BELOW = [k for k in PATHS if k != "kok"]


def deny(tool, *assistants):
    return ToolRule(uuid.uuid4(), "Yasak", "jira", tool, (), "deny", assistants=assistants)


class Run:
    """Tek koşu: `draft` ise tanım form taslağı olarak, değilse kayıtlı asistan olarak."""

    def __init__(self, definition, *messages, rules=(), pending=None, client=None):
        self.model, self.client, self.pending = ScriptedModel(*messages), client or Client(), pending or Pending()
        self.definition, directory = definition, Dir()
        directory.tool_rules = list(rules)
        self.agent = AgentRunner(
            self.model, Limits(mcp_action_ttl_s=900, delegates_per_assistant=3), Search(), Library(), ConcurrencyGate(),
            Store(StoredAssistant(NAME, "Jira", definition, ()), StoredAssistant("alt", "Alt", WRITE_DEF, ())),
            {"kayit": skill(scope=("connections", "connections_write"))}, directory, self.client,
            pending=self.pending, checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)

    async def __call__(self, *, draft=True, name=NAME, caller=PORTAL, **meta):
        if draft:
            meta["draft"] = {"definition": self.definition.to_dict(), "collection_ids": []}
            if name is not None:
                meta["draft"]["assistant"] = name
        self.out = await self.agent.handle(caller, {
            "model": f"assistant:{DRAFT_SLUG if draft else NAME}", "metadata": meta,
            "messages": [{"role": "user", "content": "Yap"}]}, run_id=uuid.uuid4())
        return self

    @property
    def card(self):
        return self.out.body["metadata"].get("pending_action")

    def offered(self):
        return {t["function"]["name"] for _, body in self.model.calls for t in body.get("tools") or []}

    def steps(self):
        def flat(steps):
            for s in steps:
                yield s
                yield from flat(s.get("steps") or [])
        return list(flat(self.out.body["metadata"]["steps"]))


# --- asistana özel kural ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("draft", [True, False], ids=["taslak", "kayitli"])
@pytest.mark.parametrize("path", ["kok", "alt_gorev", "plan_adimi"])
async def test_rule_of_the_tried_assistant_stops_the_read(path, draft):
    definition, script = PATHS[path]
    run = await Run(definition, *script(READ_CALL), rules=[deny("searchJiraIssuesUsingJql", NAME)])(draft=draft)
    assert run.client.calls == [] and "policy_denied" in {s.get("error") for s in run.steps()}


@pytest.mark.parametrize("name", ["baska-asistan", None], ids=["baska_ad", "adsiz"])
async def test_rule_of_another_assistant_does_not_apply(name):
    run = await Run(WRITE_DEF, READ_CALL, answer("Tamam."), rules=[deny("searchJiraIssuesUsingJql", NAME)])(name=name)
    assert len(run.client.calls) == 1
    run = await Run(WRITE_DEF, READ_CALL, answer("Tamam."), rules=[deny("searchJiraIssuesUsingJql")])(name=name)
    assert run.client.calls == []                                 # bütün asistanlara yazılan kural her denemede


async def test_delegate_of_a_draft_follows_its_own_rule_not_the_roots():
    script = PATHS["alt_asistan"][1](READ_CALL)
    run = await Run(TOP_DEF, *script, rules=[deny("searchJiraIssuesUsingJql", NAME)])()
    assert len(run.client.calls) == 1                             # kökün kuralı alt asistana uygulanmaz
    run = await Run(TOP_DEF, *script, rules=[deny("searchJiraIssuesUsingJql", "alt")])()
    assert run.client.calls == [] and "policy_denied" in {s.get("error") for s in run.steps()}


async def test_eval_applies_the_rule_to_the_form_and_the_saved_assistant_alike():
    seen = []
    for draft in (True, False):
        run = await Run(WRITE_DEF, WRITE_CALL, answer("Tamam."), rules=[deny("createJiraIssue", NAME)])(draft=draft, **EVAL)
        assert run.client.calls == []
        seen.append([(s["tool"], s["ok"], s.get("error"), s.get("dry_run")) for s in run.steps()])
    assert seen[0] == seen[1] and seen[0][0][2] == "policy_denied"


@pytest.mark.parametrize("bad", [None, "", 5, ["a"], "Büyük Ad", "ab", "../x", "jira-asistani\n", DRAFT_SLUG])
async def test_broken_name_is_refused(bad):
    run = Run(WRITE_DEF, READ_CALL, answer("Tamam."))
    with pytest.raises(AppError) as error:
        await run.agent.handle(PORTAL, {"model": f"assistant:{DRAFT_SLUG}", "metadata": {"draft": {
            "definition": WRITE_DEF.to_dict(), "collection_ids": [], "assistant": bad}},
            "messages": [{"role": "user", "content": "Yap"}]})
    assert (error.value.code, error.value.status) == ("validation_error", 422) and run.client.calls == []


async def test_name_is_ignored_outside_a_draft_and_draft_stays_closed_to_api_keys():
    rules = [deny("searchJiraIssuesUsingJql", "baska-asistan")]
    run = Run(WRITE_DEF, READ_CALL, answer("Tamam."), rules=rules)
    await run.agent.handle(PORTAL, {"model": f"assistant:{NAME}", "metadata": {"draft": {"assistant": "baska-asistan"}},
                                    "messages": [{"role": "user", "content": "Yap"}]})
    assert len(run.client.calls) == 1                             # kayıtlı asistan kendi adıyla
    with pytest.raises(AppError) as error:
        await Run(WRITE_DEF, READ_CALL)(caller=API)
    assert error.value.status == 404


# --- taslakta yazma -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", [NAME, None], ids=["adli", "adsiz"])
@pytest.mark.parametrize("path", PATHS)
async def test_draft_offers_no_write_on_any_path_in_portal(path, name):
    definition, script = PATHS[path]
    run = await Run(definition, *script(WRITE_CALL))(name=name)
    assert CREATE not in run.offered() and READ in run.offered()
    assert run.pending.proposed == 0 and run.card is None and run.client.calls == []


@pytest.mark.parametrize("path", PATHS)
async def test_saved_assistant_still_proposes_on_every_path(path):
    definition, script = PATHS[path]
    run = await Run(definition, *script(WRITE_CALL))(draft=False)
    assert run.pending.proposed == 1 and run.card["tool"] == "createJiraIssue" and run.client.calls == []


@pytest.mark.parametrize("path", PATHS)
async def test_eval_keeps_the_write_dry_on_every_path_like_the_saved_assistant(path):
    definition, script = PATHS[path]
    seen = []
    for draft in (True, False):
        run = await Run(definition, *script(WRITE_CALL))(draft=draft, **EVAL)
        assert CREATE in run.offered() and run.pending.proposed == 0 and run.client.calls == []
        seen.append([(s["tool"], s["ok"], s.get("dry_run")) for s in run.steps()])
    assert seen[0] == seen[1] and any(dry for *_, dry in seen[0])


async def test_draft_subtask_gets_no_writing_browser_tool():
    definition = replace(WEB_DEF, subtasks=True, skills=("form",))
    model = ScriptedModel(tool_call("sub_task", {"skill": "form", "task": "Doldur"}),
                          tool_call("browser_fill_form", FORM), done(), answer("Tamam."))
    sandbox, mcp, pending = FakeSandboxes(), Mcp(), Pending()
    agent = browser_runner(model, sandbox, mcp, definition=definition, pending=pending)
    form = skill("form", ("browser", "browser_write"))
    agent._resolver._skills = {"form": form}
    out = await agent.handle(PORTAL, {
        "model": f"assistant:{DRAFT_SLUG}", "messages": [{"role": "user", "content": "Doldur"}],
        "metadata": {"draft": {"definition": definition.to_dict(), "collection_ids": []}}})
    names = {t["function"]["name"] for t in model.calls[1][1]["tools"]}
    assert "browser_navigate" in names and "browser_fill_form" not in names
    assert pending.proposed == 0 and mcp.calls == [] and "pending_action" not in out.body["metadata"]


@pytest.mark.parametrize("definition", [WRITE_DEF, SUB_DEF, PLAN_DEF, TOP_DEF, replace(WRITE_DEF, user_memory=True)],
                         ids=["kok", "alt_gorev", "plan", "alt_asistan", "bellek"])
async def test_draft_run_refuses_a_decision_on_an_older_card(definition):
    """Güncellemeden önce açılmış kart: motora onay verilse de dış çağrı yok."""
    pending = Pending()
    card = await pending.propose(PORTAL.tenant_id, PORTAL.user, DRAFT_SLUG, "jira", "createJiraIssue", ARGS, 900,
                                 thread_id="eski", tool_call_id="s/yaz")
    run = Run(definition, WRITE_CALL, answer("Tamam."), pending=pending)
    with pytest.raises(AppError) as error:
        await run(hisar_action={"id": str(card.id), "decision": "approve"})
    assert error.value.code == "mcp_action_not_found" and run.client.calls == [] and run.model.calls == []


# --- bellek kartları ----------------------------------------------------------------------------------------------
def memory_run(store, pending, *messages):
    async def stores(tenant, index=None):
        return store
    model = ScriptedModel(*messages)
    return model, AgentRunner(model, Limits(mcp_action_ttl_s=900, memory_retention_days=0), Search(), Library(),
                              ConcurrencyGate(), Store(), {}, Dir(), Client(), pending=pending,
                              checkpoints=checkpoints_of(SAVER), stores=stores, model_context=lambda role: 16384)


def memory_ask(definition):
    return {"model": f"assistant:{DRAFT_SLUG}", "messages": [{"role": "user", "content": "Not al"}],
            "metadata": {"draft": {"definition": definition.to_dict(), "collection_ids": []}}}


async def test_draft_opens_no_assistant_memory_card():
    store, pending = _store(), Pending()
    model, agent = memory_run(store, pending, tool_call("propose_memory", {"note": "VPN"}), answer("Tamam."))
    out = await agent.handle(MANAGER, memory_ask(Definition("medium", "x", (), assistant_memory=True)))
    assert "propose_memory" not in {t["function"]["name"] for t in model.calls[0][1].get("tools") or []}
    assert pending.proposed == 0 and "pending_action" not in out.body["metadata"]


async def test_draft_note_after_untrusted_content_is_neither_asked_nor_written():
    definition = Definition("medium", "x", (), mcp=("jira",), user_memory=True)
    ns = user_namespace(PORTAL.tenant_id, PORTAL.user, DRAFT_SLUG)
    store, pending = _store(), Pending()
    note = tool_call("remember_user", {"note": "Rapor kısa"}, cid="n")
    model, agent = memory_run(store, pending, READ_CALL, note, answer("Tamam."))
    out = await agent.handle(PORTAL, memory_ask(definition))
    assert pending.proposed == 0 and "pending_action" not in out.body["metadata"]
    assert await store.aget(ns, note_key(ns, "Rapor kısa")) is None
    assert "YAPILMADI" in [m["content"] for m in model.calls[2][1]["messages"] if m["role"] == "tool"][-1]
    # Güvenilmeyen içerik yokken kişinin kendi notu bugünkü gibi yazılır
    _, agent = memory_run(store, pending, note, answer("Tamam."))
    await agent.handle(PORTAL, memory_ask(definition))
    assert await store.aget(ns, note_key(ns, "Rapor kısa")) is not None and pending.proposed == 0


async def test_draft_still_asks_the_plan_first():
    definition = replace(PLAN_DEF, plan_mode=PlanMode.ALWAYS, plan_approval=True)
    run = await Run(definition, plan(step("Oku"), step("Özetle")))()
    assert run.card is not None and run.card["tool"] == "write_todos"


async def test_edited_arguments_are_checked_with_the_same_rule_name():
    """Düzenlenen onayın kural denetimi (`WriteGate`) çağrı öncesiyle aynı adı kullanır: taslakta denenen, alt asistanda
    kendi adı."""
    ctx = replace(RunContext(PORTAL), draft=True, draft_assistant=NAME)
    binding = McpBinding("hx_jira", "Jira", "createJiraIssue", "", {}, "jira", write=True)

    class Rules:
        def __init__(self, slug):
            self.assistant = replace(GENERAL_ASSISTANT, slug=slug)

        async def rules(self, ctx):
            return [deny("createJiraIssue", NAME)]

        async def add_step(self, step):
            pass

    async def blocked(slug):
        return await WriteGate(Rules(slug), None, None)._denied(binding, ARGS, ctx) is not None
    assert await blocked(DRAFT_SLUG) and not await blocked("alt")
