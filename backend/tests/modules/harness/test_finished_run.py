"""Biten arka plan koşusunun durumu, sonucu yazıldıktan sonra silinir (CY). Arada düşen koşu biten grafikten aynı
sonuçla kurtarılır: araç yeniden çağrılmaz, model çağrılmaz. Kalan thread'i saklama süpürmesi toplar (gerçek Postgres:
tests/db/test_checkpointer.py)."""
import asyncio
import uuid
from dataclasses import replace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from modules.connections.contract import Condition, ToolRule
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import Definition
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    PORTAL_USER,
    FakeFiles,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    code_runner,
    code_sandbox,
    tool_call,
)
from tests.modules.harness.test_long_memory import MANAGER, _store
from tests.modules.harness.test_mcp_write import API, PORTAL, Pending, ask
from tests.modules.harness.test_plan import FLOW_DEF, PLAN_CALL, PLAN_DEF, build, done, plan, step
from tests.modules.harness.test_recovered_cards import DELEGATE, PlanWorld, Runs
from tests.modules.harness.test_stale_approval import World
from tests.modules.harness.test_unknown_outcome import APPROVE, AUTO, WRITE, world_of

CLAIM = answer("Talebi açtım.")


async def automatic(runs, dies, *before):
    """Onaysız yazan koşu: (koşu, son turunda düşen ya da biten iş)."""
    rid = await runs.start()
    return rid, await runs.work(rid, ScriptedModel(*before, WRITE, CLAIM), dies)


async def approved(runs, dies):
    """Arka planda başlayıp onayla süren koşu: thread koşu kimliği."""
    rid = await runs.start()
    assert await runs.work(rid, ScriptedModel(WRITE)) == "requires_action"
    assert set(runs.world.saver.storage) == {str(rid)}                             # onayda duran koşunun durumu kalır
    await runs.act(rid, runs.last["pending_action"]["id"])
    return rid, await runs.work(rid, ScriptedModel(CLAIM), dies)


async def decided(runs, dies, decision="approve"):
    """İstek içinde başlayıp arka planda kararla süren koşu: thread kartınki, koşu kimliği değil."""
    runs.model = ScriptedModel(WRITE)
    run = (await runs.svc.start(API, {"model": "assistant:talep", "input": "Aç"})).run
    rid = uuid.UUID(run["id"])
    (thread,) = runs.world.saver.storage
    assert thread != str(rid)
    await runs.act(rid, run["required_action"]["action"]["id"], decision)
    return rid, await runs.work(rid, ScriptedModel(CLAIM), dies)


PATHS = pytest.mark.parametrize("path,definition", [(automatic, AUTO), (approved, APPROVE), (decided, APPROVE)])


def shown(run):
    return run["status"], run["output"]["text"], run["output"].get("action", {}).get("status"), \
        [(s["tool"], s["ok"]) for s in run["output"]["steps"]]


@PATHS
async def test_state_is_removed_right_after_the_result_is_written(path, definition):
    runs, order = Runs(World(definition, caller=API)), []
    update, delete = runs.store.update, runs.world.saver.adelete_thread

    async def written(tenant, run_id, status, *args, **kw):
        order.append(status)
        return await update(tenant, run_id, status, *args, **kw)

    async def deleted(thread):
        order.append("silindi")
        await delete(thread)
    runs.store.update, runs.world.saver.adelete_thread = written, deleted
    rid, status = await path(runs, False)
    assert status == "completed" and order[-2:] == ["completed", "silindi"] and order.count("silindi") == 1
    assert not runs.world.saver.storage and runs.hooks.sent[-1] == ("run.completed", str(rid))


@PATHS
async def test_crash_before_the_result_is_written_ends_with_the_same_result(path, definition):
    whole, runs = Runs(World(definition, caller=API)), Runs(World(definition, caller=API))
    expected = shown(await whole.svc.get(API, (await path(whole, False))[0]))
    rid, _ = await path(runs, True)
    assert (await runs.svc.get(API, rid))["status"] == "running" and len(runs.world.saver.storage) == 1
    for dies in (True, False):                                                     # kurtarma da aynı yerde düşer
        model = ScriptedModel()
        status = await runs.work(rid, model, dies)
        assert model.calls == [] and len(runs.world.client.calls) == 1
    assert status == "completed" and shown(await runs.svc.get(API, rid)) == expected
    assert expected[1:3] == ("Talebi açtım.", None if path is automatic else "approved")
    assert not runs.world.saver.storage and runs.hooks.sent.count(("run.completed", str(rid))) == 1


@PATHS
async def test_crash_after_the_result_is_written_never_runs_again(path, definition):
    runs = Runs(World(definition, caller=API))
    delete = runs.world.saver.adelete_thread

    async def crashes(thread):
        raise asyncio.CancelledError
    runs.world.saver.adelete_thread = crashes
    with pytest.raises(asyncio.CancelledError):
        await path(runs, False)
    runs.world.saver.adelete_thread = delete
    rid = next(iter(runs.store.rows))
    before, model = await runs.svc.get(API, rid), ScriptedModel()
    assert before["status"] == "completed" and len(runs.world.saver.storage) == 1  # kalanı süpürme toplar
    assert await runs.work(rid, model) == "skipped"
    assert await runs.svc.get(API, rid) == before and model.calls == [] and len(runs.world.client.calls) == 1


async def test_rejected_card_and_nested_write_recover_from_the_finished_graph():
    runs = Runs(World(APPROVE, caller=API))
    rid, _ = await decided(runs, True, "reject")
    model = ScriptedModel()
    assert await runs.work(rid, model) == "completed" and model.calls == runs.world.client.calls == []
    assert (await runs.svc.get(API, rid))["output"]["action"]["status"] == "rejected"
    world = world_of(True, True)
    rid, meta = uuid.uuid4(), None
    for recovering, model in ((False, ScriptedModel(DELEGATE, WRITE, answer("Alt açtı."), CLAIM)),
                              (True, ScriptedModel())):
        again = await world.handle(model, run_id=rid, durable=True, recovering=recovering)
        assert world.text == "Talebi açtım." and (meta is None or again["steps"] == meta["steps"])
        meta = again
    assert len(world.client.calls) == 1


async def test_edit_blocked_by_a_rule_is_not_shown_as_approved_after_a_crash():
    """Düzenleme onaylandı, kural yeni argümanı engelledi: satır `approved`, çağrı hiç başlamadı."""
    shown_results = []
    for dies in (False, True):
        runs = Runs(World(APPROVE, caller=API))
        runs.world.catalog.rows = [ToolRule(uuid.uuid4(), "Yasak", "crm", "kayit_ac", (Condition("ad", "eq", "yasak"),),
                                            "deny")]
        rid = await runs.start()
        await runs.work(rid, ScriptedModel(WRITE))
        await runs.svc.act(API, rid, uuid.UUID(runs.last["pending_action"]["id"]),
                           {"decision": "edit", "args": {"ad": "yasak"}, "background": True})
        await runs.work(rid, ScriptedModel(answer("Kural izin vermedi.")), dies)
        if dies:
            (row,) = runs.world.pending.rows.values()
            assert row[4] == "approved" and not row[2].started
            assert await runs.work(rid, ScriptedModel()) == "completed"
        assert runs.world.client.calls == []
        shown_results.append(shown(await runs.svc.get(API, rid)))
    assert shown_results[0][:3] == shown_results[1][:3] == ("completed", "Kural izin vermedi.", "rejected")


async def test_approved_plan_and_memory_cards_stay_approved_after_a_crash():
    """Dış çağrısı olmayan kartların "başladı" işareti hep boştur."""
    world, rid = PlanWorld(replace(PLAN_DEF, plan_approval=True)), uuid.uuid4()
    card = (await world.handle(ScriptedModel(PLAN_CALL, plan(step("Oku"))), run_id=rid))["pending_action"]
    whole = await world.handle(ScriptedModel(done(), answer("Bitti.")), card["id"], run_id=rid)
    again = await world.handle(ScriptedModel(), card["id"], run_id=rid, recovering=True)
    assert whole["action"] == again["action"] == {"id": card["id"], "status": "approved"}

    notes, saver, pending, rid = _store(), InMemorySaver(), Pending(), uuid.uuid4()

    async def stores(tenant, index=None):
        return notes
    definition = Definition("medium", "S", (), 0.1, mcp=("jira",), mcp_write=True, assistant_memory=True)

    async def handle(model, action=None, **kw):
        runner = AgentRunner(model, Limits(mcp_action_ttl_s=900, memory_retention_days=0), Search(), Library(),
                             ConcurrencyGate(), Store(StoredAssistant("jira-asistani", "J", definition, ())), {},
                             pending=pending, stores=stores, checkpoints=checkpoints_of(saver),
                             model_context=lambda role: 16384)
        meta = {"hisar_action": {"id": action, "decision": "approve"}} if action else {}
        return (await runner.handle(MANAGER, ask("Not al", **meta), run_id=rid, durable=True, **kw)).body["metadata"]
    card = (await handle(ScriptedModel(tool_call("propose_memory", {"note": "Ankara VPN"}, cid="m1"))))["pending_action"]
    whole = await handle(ScriptedModel(answer("Alındı.")), card["id"])
    again = await handle(ScriptedModel(), card["id"], recovering=True)
    assert whole["action"] == again["action"] == {"id": card["id"], "status": "approved"}
    assert len(await notes.asearch((), limit=5)) == 1


async def test_cancelled_and_empty_runs_remove_their_state_after_the_status():
    runs = Runs(World(AUTO, caller=API))
    rid = await runs.start()

    class Cancels(ScriptedModel):
        async def complete(self, caller, body):
            await runs.svc.cancel(API, rid)
            return await super().complete(caller, body)
    await runs.work(rid, Cancels(answer("Bitti.")))
    assert (await runs.svc.get(API, rid))["status"] == "cancelled" and not runs.world.saver.storage
    rid = await runs.start()
    assert await runs.work(rid, ScriptedModel(WRITE, answer(""))) == "failed"
    assert (await runs.svc.get(API, rid))["error"] == {"code": "empty_answer"} and not runs.world.saver.storage


async def test_permanent_thread_and_failed_delete_change_nothing(caplog):
    runs, rid, thread = Runs(World(AUTO, caller=API)), uuid.uuid4(), uuid.uuid4()
    await runs.svc.enqueue(API, rid, "assistant:talep", {"messages": [{"role": "user", "content": "Aç"}]}, {},
                           thread_id=thread)
    assert await runs.work(rid, ScriptedModel(WRITE, CLAIM)) == "completed"
    assert set(runs.world.saver.storage) == {str(thread)}

    async def broken(thread):
        raise ConnectionError("veritabanı yok")
    runs.world.saver.adelete_thread = broken
    rid, status = await automatic(runs, False)
    assert status == "completed" and runs.hooks.sent[-1] == ("run.completed", str(rid))
    assert "runs.state_delete_failed" in caplog.text


async def test_runs_of_the_request_process_remove_their_state_at_once():
    """Sonucu `runs`'a yazmayan ya da istek sürecinde yürüyen yollar (portal, sohbet tamamlama, akış, `/v1/runs`)."""
    for stream in (False, True):
        world = World(AUTO, caller=API)
        world.stream = stream
        await world.handle(ScriptedModel(WRITE, CLAIM))
        assert len(world.client.calls) == 1 and not world.saver.storage
    runs = Runs(World(AUTO, caller=API))
    runs.model = ScriptedModel(WRITE, CLAIM)
    assert (await runs.svc.start(API, {"model": "assistant:talep", "input": "Aç"})).run["status"] == "completed"
    assert not runs.world.saver.storage


async def test_recovered_finished_run_still_lists_its_files_and_plan_note():
    saver, files, rid = InMemorySaver(), FakeFiles(), uuid.uuid4()
    seen = []
    for recovering, model in ((False, ScriptedModel(tool_call("run_code", {"code": "print(42)"}), answer("Hazır."))),
                              (True, ScriptedModel())):
        out = await code_runner(model, code_sandbox(), files, checkpoints=checkpoints_of(saver)).handle(
            PORTAL_USER, body(model="assistant:veri"), run_id=rid, durable=True, recovering=recovering)
        seen.append(out.body["metadata"]["files"])
    assert seen[0] == seen[1] and [f["name"] for f in seen[1]] == ["rapor.xlsx"] and len(files.saved) == 1
    for scripted, note in (((plan(step("Bülteni oku", workflow_row=1)), done(), answer("Bitti.")), ""),
                           ((plan(step("Başka")), plan(step("Yine")), answer("Bitti.")),
                            "\n\nNot: asistanın iş akışındaki zorunlu adım yapılmadı.")):
        rid = uuid.uuid4()
        for recovering, model in ((False, ScriptedModel(*scripted)), (True, ScriptedModel())):
            out = await build(model, FLOW_DEF, saver=saver).handle(PORTAL, ask("Rapor"), run_id=rid, durable=True,
                                                                   recovering=recovering)
            assert out.body["choices"][0]["message"]["content"] == f"Bitti.{note}"
