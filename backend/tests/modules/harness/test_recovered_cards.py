"""Kurtarılan koşuda onay kartları (CY adım 3): karar yalnız kendi kartına uygulanır; bekleyen başka kart (yazma, plan,
bellek) aynı kimlik, argüman ve süreyle yeniden gösterilir, o onaylanmadan hiçbir işlem yapılmaz. Gerçek Postgres:
tests/contracts/harness/test_recovered_write_db.py."""
import asyncio
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.errors import AppError
from modules.connections.contract import ToolRule
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.webhook_service import WebhookNotifier
from modules.studio.contract import Definition
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, answer, tool_call
from tests.modules.harness.test_long_memory import MANAGER, _store
from tests.modules.harness.test_mcp_write import API, PORTAL, Client, Pending, ask
from tests.modules.harness.test_plan import PLAN_CALL, PLAN_DEF, build, done, plan, review, step
from tests.modules.harness.test_runs import Store, service
from tests.modules.harness.test_stale_approval import ARGS, BOSS, CRM, World, closed

APPROVE = replace(CRM, api_write="approve")
JIRA = "jira__createJiraIssue"
DELEGATE = tool_call("ask_assistant", {"assistant": "alt", "question": "Aç"}, cid="d1")
KINDS = ["approve", "edit", "reject", "respond"]


def script(*messages):
    return ScriptedModel(*messages, *(answer("Bitti.") for _ in range(4)))


def second(tool="crm__kayit_ac"):
    return tool_call(tool, {"ad": "2"}, cid="w2")


# --- kök ve alt asistan ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("kind", KINDS)
async def test_decision_applies_only_to_its_own_card(kind, nested, stream):
    world, rid = World(BOSS) if nested else World(APPROVE, caller=API), uuid.uuid4()
    first = await world.propose(*([DELEGATE] if nested else []))
    world.stream = stream
    meta = await world.decide(first, kind, ScriptedModel(second()), run_id=rid, durable=True)
    card, calls = meta["pending_action"], 1 if kind in ("approve", "edit") else 0
    assert len(world.client.calls) == calls and card["id"] != first
    for _ in range(2):                                                   # ikinci kurtarma da aynı sonuç
        model = ScriptedModel()
        meta = await world.decide(first, kind, model, run_id=rid, durable=True, recovering=True)
        assert meta["pending_action"] == card and len(world.client.calls) == calls and model.calls == []
    assert world.pending.proposed == 2 and card.get("via") == (["alt"] if nested else None)
    meta = await world.decide(card["id"], "approve", script(), run_id=uuid.uuid4(), durable=True)
    assert [c[2] for c in world.client.calls[calls:]] == [{"ad": "2"}] and meta["action"]["status"] == "approved"


@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("kind", KINDS)
async def test_decision_not_yet_applied_is_applied_once_after_recovery(kind, nested):
    """Karar yazıldı, ilk adım bitmeden düşüldü (son checkpoint önceki koşunun): kurtarma kararı kendi kartına verir."""
    world, rid = World(BOSS) if nested else World(APPROVE, caller=API), uuid.uuid4()
    first = await world.propose(*([DELEGATE] if nested else []))
    row = world.pending.rows[uuid.UUID(first)]
    await world.pending.decide(None, uuid.UUID(first), row[0], row[1], kind in ("approve", "edit"))
    meta = await world.decide(first, kind, script(), run_id=rid, durable=True, recovering=True)
    assert "pending_action" not in meta and meta["action"]["id"] == first
    assert [c[2] for c in world.client.calls] == {"approve": [ARGS], "edit": [{"ad": "y"}]}.get(kind, [])


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("nested", [False, True])
async def test_first_run_shows_its_open_card_again(nested, stream):
    world, rid = World(BOSS) if nested else World(APPROVE, caller=API), uuid.uuid4()
    world.stream = stream
    before = [DELEGATE] if nested else []
    card = (await world.handle(ScriptedModel(*before, tool_call(world.tool, ARGS, cid="w1")), run_id=rid,
                               durable=True))["pending_action"]
    meta = await world.handle(ScriptedModel(), run_id=rid, durable=True, recovering=True)
    assert meta["pending_action"] == card and world.pending.proposed == 1 and world.client.calls == []
    assert [s.get("pending") for s in meta["steps"]] == [True]
    await world.decide(card["id"], "approve", script(), run_id=rid, durable=True)
    assert len(world.client.calls) == 1


async def test_card_whose_tool_was_closed_is_shown_again_and_still_calls_nothing():
    world, rid = World(APPROVE, caller=API), uuid.uuid4()
    card = (await world.handle(ScriptedModel(tool_call(world.tool, ARGS, cid="w1")), run_id=rid,
                               durable=True))["pending_action"]
    closed(world.catalog)
    again = (await world.handle(ScriptedModel(), run_id=rid, durable=True, recovering=True))["pending_action"]
    assert {**again, "connection": card["connection"]} == card
    await world.refused(card["id"], run_id=rid, durable=True)


async def test_expired_and_four_eyes_cards_keep_their_time_and_flag():
    world, rid = World(), uuid.uuid4()
    world.catalog.rows = [ToolRule(uuid.uuid4(), "İkinci kişi", "crm", "kayit_ac", (), "second")]
    card = (await world.handle(ScriptedModel(tool_call(world.tool, ARGS, cid="w1")), run_id=rid,
                               durable=True))["pending_action"]
    past = datetime.now(UTC) - timedelta(minutes=1)
    world.pending._mark(uuid.UUID(card["id"]), expires_at=past)
    meta = await world.handle(ScriptedModel(), run_id=rid, durable=True, recovering=True)
    assert meta["pending_action"] == {**card, "expires_at": past.isoformat()} and card["four_eyes"] is True
    for kind in ("approve", "reject"):                                   # süresi geçmiş kartta ret de 410
        with pytest.raises(AppError) as e:
            await world.decide(card["id"], kind, run_id=rid, durable=True)
        assert (e.value.code, e.value.status) == ("mcp_action_expired", 410)
    assert world.client.calls == []


# --- kart kime, ne zaman gösterilir --------------------------------------------------------------------------------
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("change", ["approved", "rejected", "failed", "user", "assistant"])
async def test_decided_or_foreign_card_is_not_shown(change, nested):
    world, rid = World(BOSS) if nested else World(APPROVE, caller=API), uuid.uuid4()
    action = uuid.UUID((await world.handle(ScriptedModel(*([DELEGATE] if nested else []), tool_call(
        world.tool, ARGS, cid="w1")), run_id=rid, durable=True))["pending_action"]["id"])
    if change in ("user", "assistant"):
        world.pending._mark(action, **{"user": "u-baska"} if change == "user" else {"assistant_slug": "baska"})
    else:
        world.pending.rows[action] = (*world.pending.rows[action][:4], change)
    with pytest.raises(AppError) as e:
        await world.handle(script(), run_id=rid, durable=True, recovering=True)
    assert (e.value.code, e.value.status) == ("mcp_action_decided", 409) and world.client.calls == []


async def test_state_that_does_not_wait_for_the_action_refuses_the_decision():
    """Kurtarma değil: thread'in durumu bu işlemi beklemiyorsa karar başka karta kaymaz, işlem düşer."""
    world = World()
    first = await world.propose()
    other = await world.pending.propose(PORTAL.tenant_id, PORTAL.user, "talep", "crm", "kayit_ac", ARGS, 900,
                                        thread_id=world.pending.rows[uuid.UUID(first)][2].thread_id,
                                        tool_call_id="w9")
    with pytest.raises(AppError) as e:
        await world.decide(str(other.id))
    assert (e.value.code, e.value.status) == ("mcp_action_expired", 410)
    assert world.client.calls == [] and world.pending.failed_ids == [other.id]
    assert (await world.decide(first))["action"]["status"] == "approved"


@pytest.mark.parametrize("late", ["w1", "w2"])
async def test_only_one_card_opens_after_two_parallel_writes(late):
    """w1'in kartı açıldı, paralel w2 önerisini yazamadan süreç düştü. Kurtarmada hangi çağrı önce davranırsa
    davransın tek kart w1'inkidir."""
    world, rid = World(APPROVE, caller=API), uuid.uuid4()
    find, crash = world.pending.find, True

    async def found(tenant, thread, call_id):
        await asyncio.sleep(0.02 if call_id == ("w2" if crash else late) else 0)
        if crash and call_id == "w2":
            raise ConnectionResetError("süreç düştü")
        return await find(tenant, thread, call_id)
    world.pending.find = found
    both = tool_call(world.tool, ARGS, cid="w1")
    both["tool_calls"] += second()["tool_calls"]
    with pytest.raises(ConnectionResetError):
        await world.handle(ScriptedModel(both), run_id=rid, durable=True)
    crash = False
    (action,) = world.pending.rows
    meta = await world.handle(ScriptedModel(), run_id=rid, durable=True, recovering=True)
    assert meta["pending_action"]["id"] == str(action) and world.pending.proposed == 1
    model = script()
    await world.decide(str(action), "approve", model, run_id=rid, durable=True)
    assert [c[2] for c in world.client.calls] == [ARGS]
    assert any("zaten onay bekleyen" in m["content"] for m in model.calls[0][1]["messages"] if m["role"] == "tool")


# --- aynı thread'de yeni ileti (denetmen notu 1) -----------------------------------------------------------------------
async def test_new_message_is_not_lost_when_the_second_run_dies_before_its_first_checkpoint():
    world, thread = World(APPROVE, caller=API), str(uuid.uuid4())
    await world.handle(ScriptedModel(answer("Bir.")), "Birinci", run_id=uuid.uuid4(), durable=True, thread=thread)
    model = ScriptedModel(answer("İki."))
    await world.handle(model, "İkinci", run_id=uuid.uuid4(), durable=True, recovering=True, thread=thread)
    assert [m["content"] for m in model.calls[0][1]["messages"] if m["role"] == "user"] == ["Birinci", "İkinci"]


async def test_old_card_does_not_run_when_a_new_message_is_recovered():
    world, thread = World(APPROVE, caller=API), str(uuid.uuid4())
    await world.handle(ScriptedModel(tool_call(world.tool, ARGS, cid="w1")), run_id=uuid.uuid4(), durable=True,
                       thread=thread)
    model = ScriptedModel(answer("Yeni soru."))
    meta = await world.handle(model, "Başka bir soru", run_id=uuid.uuid4(), durable=True, recovering=True,
                              thread=thread)
    assert model.calls[0][1]["messages"][-1]["content"] == "Başka bir soru" and "pending_action" not in meta
    assert world.client.calls == []


# --- plan ve bellek kartları ------------------------------------------------------------------------------------------
class PlanWorld:
    """`test_plan.py` asistanı: plan onayı açık; adımlar `kayit` skill'iyle yazar."""

    def __init__(self, definition=PLAN_DEF):
        self.definition = replace(definition, plan_approval=definition is not PLAN_DEF)
        self.client, self.pending, self.saver = Client(), Pending(), InMemorySaver()
        self.limits, self.fallback = {}, None              # ek kısıtlar ve yedek model adı

    async def handle(self, model, action=None, kind="approve", **kw):
        meta = {"hisar_action": {"id": action, "decision": kind}} if action else {}
        out = await build(model, self.definition, pending=self.pending, client=self.client,
                          saver=self.saver, fallback=self.fallback,
                          limits=Limits(mcp_action_ttl_s=900, **self.limits)).handle(
                              PORTAL, ask("Rapor", **meta), durable=True, **kw)
        self.text = out.body["choices"][0]["message"]["content"]
        return out.body["metadata"]


WRITE_STEPS = plan(step("Birinci", id="a", skill="kayit"), step("İkinci", id="b", skill="kayit"))


async def test_plan_approval_never_runs_the_write_of_its_step():
    world, rid = PlanWorld(replace(PLAN_DEF, plan_approval=True)), uuid.uuid4()
    first = (await world.handle(ScriptedModel(PLAN_CALL, WRITE_STEPS), run_id=rid))["pending_action"]
    again = await world.handle(ScriptedModel(), run_id=rid, recovering=True)           # plan kartı da aynı döner
    assert again["pending_action"] == first and first["tool"] == "write_todos"
    card = (await world.handle(ScriptedModel(tool_call(JIRA, {"n": 1}, cid="w1")), first["id"],
                               run_id=rid))["pending_action"]
    meta = await world.handle(ScriptedModel(), first["id"], run_id=rid, recovering=True)
    assert meta["pending_action"] == card and world.client.calls == [] and world.pending.proposed == 2


async def test_write_of_one_plan_step_never_approves_the_next():
    world, rid = PlanWorld(), uuid.uuid4()
    first = (await world.handle(ScriptedModel(PLAN_CALL, WRITE_STEPS, tool_call(JIRA, {"n": 1}, cid="w1")),
                                run_id=rid))["pending_action"]
    card = (await world.handle(ScriptedModel(done(), review(), tool_call(JIRA, {"n": 2}, cid="w2")), first["id"],
                               run_id=rid))["pending_action"]
    meta = await world.handle(ScriptedModel(), first["id"], run_id=rid, recovering=True)
    assert meta["pending_action"] == card and len(world.client.calls) == 1
    await world.handle(ScriptedModel(done(), answer("Bitti.")), card["id"], run_id=rid)
    assert [c[2] for c in world.client.calls] == [{"n": 1}, {"n": 2}]


async def test_write_approval_never_starts_the_plan():
    world, rid = PlanWorld(replace(PLAN_DEF, plan_approval=True)), uuid.uuid4()
    first = (await world.handle(ScriptedModel(tool_call(JIRA, {"n": 1}, cid="w1")), run_id=rid))["pending_action"]
    card = (await world.handle(ScriptedModel(PLAN_CALL, WRITE_STEPS), first["id"], run_id=rid))["pending_action"]
    assert card["tool"] == "write_todos"
    model = ScriptedModel()
    meta = await world.handle(model, first["id"], run_id=rid, recovering=True)
    assert meta["pending_action"] == card and len(world.client.calls) == 1 and model.calls == []


async def test_write_approval_never_saves_a_memory_note():
    definition = Definition("medium", "S", (), 0.1, mcp=("crm",), mcp_write=True, assistant_memory=True)
    world, rid, notes = World(definition, caller=MANAGER), uuid.uuid4(), _store()

    async def stores(tenant, index=None):
        return notes

    async def handle(model, action=None, **kw):
        from modules.harness.ports import StoredAssistant
        from tests.modules.harness.test_agent_runner import Store as Assistants
        runner = AgentRunner(model, Limits(mcp_action_ttl_s=900, memory_retention_days=0), Search(), Library(),
                             ConcurrencyGate(), Assistants(StoredAssistant("jira-asistani", "J", definition, ())), {},
                             world.catalog, world.client, pending=world.pending, stores=stores,
                             checkpoints=checkpoints_of(world.saver), model_context=lambda role: 16384)
        meta = {"hisar_action": {"id": action, "decision": "approve"}} if action else {}
        return (await runner.handle(MANAGER, ask("Aç", **meta), run_id=rid, durable=True, **kw)).body["metadata"]

    first = (await handle(ScriptedModel(tool_call(world.tool, ARGS, cid="w1"))))["pending_action"]
    card = (await handle(ScriptedModel(tool_call("propose_memory", {"note": "Ankara VPN"}, cid="m1")),
                         first["id"]))["pending_action"]
    assert card["connection"] == "Asistan belleği"
    meta = await handle(ScriptedModel(), first["id"], recovering=True)
    assert meta["pending_action"] == card and len(world.client.calls) == 1
    assert await notes.asearch((), limit=5) == []
    await handle(ScriptedModel(answer("Not alındı.")), card["id"])
    assert [i.value["note"] for i in await notes.asearch((), limit=5)] == ["Ankara VPN"]


# --- dış koşu API'si -----------------------------------------------------------------------------------------------------
class Hooks:
    def __init__(self):
        self.sent = []

    async def subscribers(self, tenant_id, event):
        return [uuid.uuid4()]

    async def add_delivery(self, tenant_id, webhook_id, event, payload, source_key=None):
        self.sent.append((event, payload["data"]["run_id"]))


class Runs:
    """`/v1/runs` arka plan koşusu; sonuç yazılmadan düşen işçi (`dies`) ve DBOS'un yeniden yürütmesi."""

    def __init__(self, world):
        self.world, self.store, self.hooks, self.model, self.dies = world, Store(), Hooks(), None, False
        self.svc = service(self.handle, self.store, notify=WebhookNotifier(self.hooks).run_changed)

    async def handle(self, caller, body, **kw):
        out = await runner_of(self.world, self.model).handle(caller, body, **kw)
        self.last = out.body["metadata"]
        if self.dies:
            raise asyncio.CancelledError
        return out

    async def work(self, rid, model, dies=False):
        self.model, self.dies = model, dies
        if dies:
            with pytest.raises(asyncio.CancelledError):
                await self.svc.execute_queued(API.tenant_id, rid)
            return None
        return await self.svc.execute_queued(API.tenant_id, rid)

    async def start(self):
        run = (await self.svc.start(API, {"model": "assistant:talep", "input": "Aç", "background": True})).run
        return uuid.UUID(run["id"])

    async def act(self, rid, action, decision="approve"):
        return await self.svc.act(API, rid, uuid.UUID(action), {"decision": decision, "background": True})


def runner_of(world, model):
    from modules.harness.ports import StoredAssistant
    from tests.modules.harness.test_agent_runner import Store as Assistants
    return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Assistants(StoredAssistant("talep", "Talep", world.definition, ())), {}, world.catalog,
                       world.client, pending=world.pending, checkpoints=world.checkpoints,
                       model_context=lambda role: 16384)


async def test_recovered_run_api_returns_the_same_action_with_one_event():
    runs = Runs(World(APPROVE, caller=API))
    rid = await runs.start()
    await runs.work(rid, ScriptedModel(tool_call("crm__kayit_ac", ARGS, cid="w1")), dies=True)
    card = runs.last["pending_action"]
    assert await runs.work(rid, ScriptedModel()) == "requires_action"
    shown = (await runs.svc.get(API, rid))["required_action"]
    assert shown == {"type": "approve_tool_call", "action": card}
    assert set(card) == {"id", "connection", "tool", "arguments", "expires_at"} and card["connection"] == "CRM"
    assert runs.hooks.sent == [("run.requires_action", str(rid))]
    await runs.act(rid, card["id"])
    await runs.work(rid, ScriptedModel(tool_call("crm__kayit_ac", {"ad": "2"}, cid="w2")), dies=True)
    assert await runs.work(rid, ScriptedModel()) == "requires_action"
    nxt = (await runs.svc.get(API, rid))["required_action"]["action"]
    assert nxt == runs.last["pending_action"] and nxt["arguments"] == {"ad": "2"} and nxt["id"] != card["id"]
    assert runs.hooks.sent == [("run.requires_action", str(rid))] * 2 and len(runs.world.client.calls) == 1
    await runs.act(rid, nxt["id"])
    assert await runs.work(rid, ScriptedModel(answer("Bitti."))) == "completed"
    assert len(runs.world.client.calls) == 2 and json.dumps((await runs.svc.get(API, rid))["output"])


async def test_decision_on_an_expired_card_fails_with_its_code():
    runs = Runs(World(APPROVE, caller=API))
    for background in (False, True):
        rid = await runs.start()
        assert await runs.work(rid, ScriptedModel(tool_call("crm__kayit_ac", ARGS, cid="w1"))) == "requires_action"
        action = uuid.UUID((await runs.svc.get(API, rid))["required_action"]["action"]["id"])
        runs.world.pending._mark(action, expires_at=datetime.now(UTC) - timedelta(seconds=1))
        if background:
            await runs.act(rid, str(action))
            assert await runs.work(rid, ScriptedModel()) == "failed"
        else:
            with pytest.raises(AppError) as e:
                await runs.svc.act(API, rid, action, {"decision": "approve"})
            assert (e.value.code, e.value.status) == ("mcp_action_expired", 410)
        run = await runs.svc.get(API, rid)
        assert run["status"] == "failed" and run["error"]["code"] == "mcp_action_expired"
    assert runs.world.client.calls == []
