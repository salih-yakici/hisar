"""H14 (ADR-054): alt asistanın yazma önerisi üst çalıştırmanın onay kartı olur ve karar zinciri sürer; derinlik 2,
döngü yok; aynı turda birden çok alt asistan (kurumun kapısından yer almaz, ADR-087)."""
import asyncio
import json
from dataclasses import replace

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
    # başarı yolu: kökün 2 turu + B'nin 2 turu + C'nin 1 turu, her biri bir kez (kayıp ya da çift sayım yok)
    assert out.body["usage"]["total_tokens"] == 5 * 15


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

    async def join(self, tenant_id, limit, ticket):
        position = await super().join(tenant_id, 1, ticket)
        self.entries += position == 0
        return position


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
    assert await gate.enter(PORTAL.tenant_id, 1)                        # her şey bırakıldı


class StallingModel(ScriptedModel):
    """`stall`. çağrıda (0'dan) cevap vermez: alt koşu bir tur harcadıktan sonra zaman aşımına düşer."""

    def __init__(self, *messages, stall):
        super().__init__(*messages)
        self.stall = stall

    async def complete(self, caller, body):
        if len(self.calls) == self.stall:
            self.calls.append((caller.key, body))
            await asyncio.sleep(30)
        return await super().complete(caller, body)


READER = Definition("medium", "Jira okuyucusu.", (), 0.1, mcp=("jira",))
# Alt asistanla aynı koşuda alt görev: alt asistanın harcadığı jeton alt görevin bütçe denetimine girmeli
BOSS_TASKS = Definition("medium", "Yönetici asistan.", (), 0.1, delegates=(Delegate("okuyucu", "Jira'yı okumak"),),
                        subtasks=True)
READ = tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}, cid="r1")
THEN_TASK = tool_call("sub_task", {"skill": "general", "task": "Yine oku"}, cid="t1")


def reader_store():
    return VersionedStore({("yonetici", None): StoredAssistant("yonetici", "Yönetici", BOSS_TASKS, ()),
                           ("okuyucu", None): StoredAssistant("okuyucu", "Okuyucu", READER, ())})


async def _cut_short(model):
    """Kök: alt asistan → (alt asistan bir okuma turu harcar, sonra düşer) → alt görev (bütçe 40) → cevap."""
    limits = Limits(mcp_action_ttl_s=900, delegates_per_assistant=3, delegate_timeout_s=1, run_token_budget=40)
    out = await runner(model, reader_store(), Pending(), InMemorySaver(), limits=limits).handle(
        PORTAL, ask("x", model="assistant:yonetici"))
    return out.body


def _assert_absorbed(body, model, error, child_tokens):
    """Kök kullanımı alt koşunun biriken jetonunu içerir; adımın alt adımları dolu; sonraki alt görev bütçeyi görür."""
    assert body["usage"]["total_tokens"] == 3 * 15 + child_tokens         # kökün üç turu + alt koşu
    first, second = body["metadata"]["steps"]
    assert first["tool"] == "assistant:okuyucu" and not first["ok"] and first["error"] == error
    assert [s["tool"] for s in first["steps"]] == ["mcp:Atlassian Cloud/searchJiraIssuesUsingJql"]
    assert second["tool"] == "sub_task:general" and not second["ok"]
    replies = [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]
    assert "jeton bütçesi doldu" in replies[-1]


async def test_delegate_timeout_keeps_usage_steps_and_budget():
    model = StallingModel(tool_call("ask_assistant", {"assistant": "okuyucu", "question": "Kaç kayıt?"}, cid="d1"),
                          READ, THEN_TASK, answer("Okunamadı."), stall=2)
    body = await _cut_short(model)
    _assert_absorbed(body, model, "timeout", 15)
    replies = [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]
    assert "zamanında cevap vermedi" in replies[0]                        # modelin gördüğü metin aynen


async def test_delegate_error_after_spending_keeps_usage_steps_and_budget():
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "okuyucu", "question": "Kaç kayıt?"}, cid="d1"),
                          READ, answer(""), THEN_TASK, answer("Okunamadı."))
    body = await _cut_short(model)
    _assert_absorbed(body, model, "failed", 30)                           # boş cevap: EmptyAnswerError
    replies = [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]
    assert "Araç başarısız: Asistan şu an cevap üretemedi" in replies[0]


async def test_delegate_approval_path_counts_child_usage_once():
    """Onay yolu: kökün 1 turu + alt asistanın 1 turu, bir kez (kayıp ya da çift sayım yok)."""
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "jira-yazici", "question": "SCRUM'a kayıt aç"},
                                    cid="d1"), tool_call("jira__createJiraIssue", ARGS, cid="w1"))
    out = await runner(model, chain_store(), Pending(), InMemorySaver()).handle(
        PORTAL, ask("Kayıt aç", model="assistant:yonetici"))
    assert out.body["metadata"]["pending_action"]["via"] == ["jira-yazici"]
    assert out.body["usage"]["total_tokens"] == 2 * 15


async def test_record_mode_keeps_live_reads_of_timed_out_delegate():
    """Kayıt kipi (ADR-047): zaman aşımına düşen alt asistanın canlı okuması da dönen kayıtlı yanıtlarda."""
    store = VersionedStore({(slug, version): stored for version in (None, "draft") for slug, stored in (
        ("yonetici", StoredAssistant("yonetici", "Yönetici", BOSS_TASKS, ())),
        ("okuyucu", StoredAssistant("okuyucu", "Okuyucu", READER, ())))})
    model = StallingModel(tool_call("ask_assistant", {"assistant": "okuyucu", "question": "Kaç kayıt?"}, cid="d1"),
                          READ, answer("Okunamadı."), stall=2)
    limits = Limits(mcp_action_ttl_s=900, delegates_per_assistant=3, delegate_timeout_s=1)
    out = await runner(model, store, Pending(), InMemorySaver(), limits=limits).handle(
        PORTAL, ask("x", model="assistant:yonetici", hisar_channel="eval", hisar_record=True))
    assert out.body["metadata"]["steps"][0]["error"] == "timeout"
    (rec,) = out.body["metadata"]["recorded"]
    assert rec["tool"] == "searchJiraIssuesUsingJql" and rec["response"] == "SCRUM-12 oluşturuldu"


class OverlapModel(ScriptedModel):
    """Her çağrı biraz bekler ve aynı anda kaç çağrının sürdüğünü sayar (alt koşular yalnızca model çağırır)."""

    def __init__(self, *messages):
        super().__init__(*messages)
        self.active = self.peak = 0

    async def complete(self, caller, body):
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(0.05)
            return await super().complete(caller, body)
        finally:
            self.active -= 1


async def test_delegates_and_subtasks_share_one_slot_per_run():
    """Alt asistan ve alt görev koşunun tek yuvasını paylaşır: delegate_parallel_max=1 → aynı anda tek alt koşu."""
    calls = [("p1", "ask_assistant", {"assistant": "okuyucu", "question": "x"}),
             ("p2", "ask_assistant", {"assistant": "okuyucu", "question": "y"}),
             ("t1", "sub_task", {"skill": "general", "task": "z"})]
    three = {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        for cid, name, args in calls]}
    model = OverlapModel(three, answer("B1"), answer("B2"), answer("T"), answer("A"))
    limits = Limits(mcp_action_ttl_s=900, delegates_per_assistant=3, delegate_timeout_s=60, delegate_parallel_max=1)
    out = await runner(model, reader_store(), Pending(), InMemorySaver(), limits=limits).handle(
        PORTAL, ask("x", model="assistant:yonetici"))
    steps = out.body["metadata"]["steps"]
    assert sorted(s["tool"] for s in steps) == ["assistant:okuyucu", "assistant:okuyucu", "sub_task:general"]
    assert all(s["ok"] for s in steps)
    assert model.peak == 1                                                # iki araç ayrı semaforla 2 olurdu


BOSS_WRITES = replace(BOSS, mcp=("jira",), mcp_write=True)        # yazma yolu olan kök (YI K6)


async def _delegate_decided(decision, *after):
    store = VersionedStore({("yonetici", None): StoredAssistant("yonetici", "Yönetici", BOSS_WRITES, ()),
                            ("jira-yazici", None): StoredAssistant("jira-yazici", "Jira yazıcısı", WRITER, ())})
    pending, saver, client = Pending(), InMemorySaver(), Client()
    card = (await _propose(store, pending, saver, client))["pending_action"]
    return await runner(ScriptedModel(*after), store, pending, saver, client).handle(
        PORTAL, ask("Karar", model="assistant:yonetici", hisar_action={"id": card["id"], "decision": decision}))


async def test_root_summary_after_executed_write_in_delegate_is_kept(monkeypatch):
    """YI K6: alt asistanda onaylı yürütme köke taşınır; kökün `ask_assistant` iletisi işaretli, özet iddia değil."""
    from modules.harness.services.answer_checks import EXECUTED_WRITE
    from tests.modules.harness.test_subtask import _spy_executed

    seen = _spy_executed(monkeypatch)
    done = await _delegate_decided("approve", answer("SCRUM-12 açıldı."), answer("Kaydı açtım: SCRUM-12."))
    assert done.body["choices"][0]["message"]["content"] == "Kaydı açtım: SCRUM-12."
    marked = [m for m in seen[-1] if getattr(m, "name", None) == "ask_assistant"]
    assert marked and marked[-1].additional_kwargs == {EXECUTED_WRITE: True}


async def test_root_write_claim_after_rejected_delegate_write_is_replaced():
    from modules.harness.services.answer_checks import WRITE_NOT_DONE

    done = await _delegate_decided("reject", answer("Kayıt açılmadı."), answer("Talebi oluşturdum."))
    assert done.body["choices"][0]["message"]["content"] == WRITE_NOT_DONE


def test_executed_write_is_carried_grandchild_to_child_to_root():
    """`absorb`: torun → çocuk → kök aynı yoldan; yürütmesiz kardeş alt koşu işareti silmez."""
    from modules.harness.domain.agent import AgentResult
    from modules.harness.services.sub_run import absorb

    root, child, grandchild = AgentResult(answer=""), AgentResult(answer=""), AgentResult(answer="")
    grandchild.executed_write = True
    absorb(child, grandchild)
    absorb(root, child)
    absorb(root, AgentResult(answer=""))
    assert child.executed_write and root.executed_write
    assert not AgentResult(answer="").executed_write
