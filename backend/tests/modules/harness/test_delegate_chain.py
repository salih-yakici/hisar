"""H14 (ADR-054): alt asistanın yazma önerisi üst çalıştırmanın onay kartı olur ve karar zinciri sürer; derinlik 2,
döngü yok; aynı turda birden çok alt asistan (kurumun kapısından yer almaz, ADR-087)."""
import asyncio
import json

from langgraph.checkpoint.memory import InMemorySaver

from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import Definition, Delegate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_eval import VersionedStore, ask
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, answer, tool_call
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, Client, Dir, Pending, tool_names

WRITER = Definition("medium", "Jira yazıcısı.", (), 0.1, mcp=("jira",), mcp_write=True)
BOSS = Definition("medium", "Yönetici asistan.", (), 0.1, delegates=(Delegate("jira-yazici", "Jira'da kayıt açmak"),))


def runner(model, store, pending, saver, client=None, limits=None, gate=None):
    return AgentRunner(model, limits or Limits(mcp_action_ttl_s=900, delegates_per_assistant=3,
                                               delegate_timeout_s=60),
                       Search(), Library(), gate or ConcurrencyGate(), store, {}, Dir(), client or Client(),
                       pending=pending, checkpoints=checkpoints_of(saver), model_context=lambda role: 16384)


def chain_store():
    return VersionedStore({("yonetici", None): StoredAssistant("yonetici", "Yönetici", BOSS, ()),
                           ("jira-yazici", None): StoredAssistant("jira-yazici", "Jira yazıcısı", WRITER, ())})


async def _propose(store, pending, saver, client):
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "jira-yazici", "question": "SCRUM'a kayıt aç"}, cid="d1"),
                          tool_call("jira__createJiraIssue", ARGS, cid="w1"))
    out = await runner(model, store, pending, saver, client).handle(PORTAL, ask("Kayıt aç",
                                                                                model="assistant:yonetici"))
    return out.body["metadata"]


async def test_delegate_write_proposal_becomes_parent_card_and_approval_resumes_chain():
    store, pending, saver, client = chain_store(), Pending(), InMemorySaver(), Client()
    meta = await _propose(store, pending, saver, client)
    assert len(saver.storage) == 1                       # tek thread (kökün); alt asistanın durumu onun ad alanında
    assert client.calls == []                                             # onaysız yazılmadı
    card = meta["pending_action"]
    assert card["tool"] == "createJiraIssue" and card["via"] == ["jira-yazici"] and card["arguments"] == ARGS
    (step,) = meta["steps"]
    assert step["tool"] == "assistant:jira-yazici" and step["pending"] is True
    assert step["steps"][0]["tool"] == "mcp:Atlassian Cloud/createJiraIssue" and step["steps"][0]["pending"] is True
    (row,) = pending.rows.values()
    assert row[1] == "yonetici" and row[3] == "d1/w1"                     # kökün asistanı, zincirle önekli çağrı

    model = ScriptedModel(answer("SCRUM-12 açıldı."), answer("Alt asistan kaydı açtı: SCRUM-12."))
    done = await runner(model, store, pending, saver, client).handle(
        PORTAL, ask("Onaylıyorum", model="assistant:yonetici", hisar_action={"id": card["id"], "decision": "approve"}))
    assert client.calls == [("sk-chat", "hx_jira-createJiraIssue", ARGS)]   # tam bir kez, müşterinin anahtarıyla
    meta = done.body["metadata"]
    assert meta["action"] == {"id": card["id"], "status": "approved"} and "pending_action" not in meta
    assert done.body["choices"][0]["message"]["content"] == "Alt asistan kaydı açtı: SCRUM-12."
    sub_turn = model.calls[0][1]["messages"]
    assert sub_turn[-1]["role"] == "tool" and "SCRUM-12 oluşturuldu" in sub_turn[-1]["content"]
    # H20 adım 5: alt asistan kökün thread'inde iç içe (LangGraph ad alanı); bitince hepsi silinir, ayrı thread yok
    assert not saver.storage and not saver.writes


async def test_delegate_write_rejected_never_runs():
    store, pending, saver, client = chain_store(), Pending(), InMemorySaver(), Client()
    card = (await _propose(store, pending, saver, client))["pending_action"]
    model = ScriptedModel(answer("Kayıt açılmadı."), answer("İşlem onaylanmadı."))
    done = await runner(model, store, pending, saver, client).handle(
        PORTAL, ask("Vazgeç", model="assistant:yonetici", hisar_action={"id": card["id"], "decision": "reject"}))
    assert client.calls == [] and done.body["metadata"]["action"]["status"] == "rejected"
    assert "onaylamadı" in model.calls[0][1]["messages"][-1]["content"]


A = Definition("medium", "A.", (), 0.1, delegates=(Delegate("b", "B'ye sor"),))
B = Definition("medium", "B.", (), 0.1, delegates=(Delegate("c", "C'ye sor"), Delegate("a", "geri")))
C = Definition("medium", "C.", (), 0.1, delegates=(Delegate("a", "geri"),))


def abc_store():
    return VersionedStore({(s, None): StoredAssistant(s, s.upper(), d, ()) for s, d in (("a", A), ("b", B), ("c", C))})


async def test_depth_two_chain_without_cycles():
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "b", "question": "x"}, cid="1"),
                          tool_call("ask_assistant", {"assistant": "c", "question": "y"}, cid="2"),
                          answer("C cevabı"), answer("B cevabı"), answer("A cevabı"))
    out = await runner(model, abc_store(), Pending(), InMemorySaver()).handle(PORTAL, ask("x", model="assistant:a"))
    assert "ask_assistant" in tool_names(model, 0)
    b_tool = next(t for t in model.calls[1][1]["tools"] if t["function"]["name"] == "ask_assistant")
    assert b_tool["function"]["parameters"]["properties"]["assistant"]["enum"] == ["c"]   # zincirdeki A verilmez
    assert "ask_assistant" not in tool_names(model, 2)                                   # derinlik 2: C'de yok
    (step,) = out.body["metadata"]["steps"]
    assert step["tool"] == "assistant:b" and step["steps"][0]["tool"] == "assistant:c" and step["steps"][0]["ok"]
    assert out.body["choices"][0]["message"]["content"] == "A cevabı"


async def test_depth_limit_from_tenant_setting():
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "b", "question": "x"}, cid="1"), answer("B"),
                          answer("A"))
    limits = Limits(mcp_action_ttl_s=900, delegates_per_assistant=3, delegate_timeout_s=60, delegate_depth_max=1)
    await runner(model, abc_store(), Pending(), InMemorySaver(), limits=limits).handle(
        PORTAL, ask("x", model="assistant:a"))
    assert "ask_assistant" not in tool_names(model, 1)


class OneSlotGate(ConcurrencyGate):
    """Kurumun kapısı tek yer ve kaç kez girildiği sayılır: kök onu tutar."""

    def __init__(self):
        super().__init__()
        self.entries = 0

    async def try_enter(self, tenant_id, limit):
        entered = await super().try_enter(tenant_id, 1)
        self.entries += entered
        return entered


async def test_parallel_delegates_run_from_the_roots_share_not_the_tenant_gate():
    """ADR-087: alt asistanlar kurumun kapısından yer almaz (bir koşu başkalarının yerini yemez); paralellik koşu
    başına delegate_parallel_max."""
    two = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "p1", "type": "function", "function": {"name": "ask_assistant",
                                                      "arguments": json.dumps({"assistant": "b", "question": "x"})}},
        {"id": "p2", "type": "function", "function": {"name": "ask_assistant",
                                                      "arguments": json.dumps({"assistant": "b", "question": "y"})}}]}
    limits = Limits(mcp_action_ttl_s=900, delegates_per_assistant=3, delegate_timeout_s=60, delegate_depth_max=1)
    gate = OneSlotGate()
    model = ScriptedModel(two, answer("B1"), answer("B2"), answer("A"))
    out = await runner(model, abc_store(), Pending(), InMemorySaver(), limits=limits, gate=gate).handle(
        PORTAL, ask("x", model="assistant:a"))
    steps = out.body["metadata"]["steps"]
    assert [s["tool"] for s in steps] == ["assistant:b", "assistant:b"] and all(s["ok"] for s in steps)
    assert gate.entries == 1                                              # yalnızca kök
    for _ in range(5):                                                   # bırakma ayrı görevde (ADR-050)
        await asyncio.sleep(0)
    assert await gate.try_enter(PORTAL.tenant_id, 1)                    # her şey bırakıldı
