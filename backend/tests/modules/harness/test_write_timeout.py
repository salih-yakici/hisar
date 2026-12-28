"""Cevap gelmeyen yazma (CY2 adım 4b): zaman aşımı "işlem yapılmış olabilir" olarak söylenir ve kaydedilir; bilinen sonuç
kurtarmada bilinir; görevde aynı araç bundan sonra onaya düşer; ağa çıkan kod kurtarmada yeniden koşmaz."""
import asyncio
import uuid
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.connections.contract import MCP_CALL_TIMEOUT_S, ToolRule
from modules.harness.domain.four_eyes import NETWORK_CODE, NoReplyError
from modules.harness.services.run_result import RunError
from modules.harness.services.toolbox import Toolbox
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness.test_agent_runner import (
    PORTAL_USER,
    FakeDomains,
    FakeFiles,
    ScriptedModel,
    answer,
    body,
    code_runner,
    code_sandbox,
    tool_call,
)
from tests.modules.harness.test_mcp_write import API, ARGS, SAVER, Client, Pending, ask
from tests.modules.harness.test_recovered_cards import DELEGATE
from tests.modules.harness.test_stale_approval import BOSS, CRM, World
from tests.modules.harness.test_task_autonomy import Autonomy, caller, runner
from tests.modules.harness.test_unknown_outcome import AUTO, CRASH, WRITE, recover, told, world_of

TIMED_OUT = "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir"


class Raises(Client):
    """Dış çağrı gitti, `error` ile bitti."""

    def __init__(self, error):
        super().__init__()
        self.error = error

    async def call(self, *args, **kw):
        await super().call(*args, **kw)
        raise self.error


def outcomes(pending):
    return [r[2].outcome for r in pending.rows.values()]


@pytest.mark.parametrize("error", [TimeoutError(), NoReplyError(), NoReplyError("köprü cevap alamadı")])
@pytest.mark.parametrize("auto", [False, True])
async def test_write_without_a_reply_says_it_may_have_happened(auto, error):
    world = world_of(auto, False)
    model = ScriptedModel(answer("Kontrol edin."))
    if auto:
        world.client = Raises(error)
        model = ScriptedModel(WRITE, answer("Kontrol edin."))
        meta = await world.handle(model)
    else:
        action = await world.propose()
        world.client = Raises(error)
        meta = await world.decide(action, model=model)
        assert meta["action"] == {"id": action, "status": "failed"}
    step = meta["steps"][-1]
    assert (step["ok"], step["error"], step["message"]) == (False, "timeout", TIMED_OUT)
    assert TIMED_OUT in told(model, -1) and "YAPILMADI" not in told(model, -1)
    assert len(world.client.calls) == 1 and outcomes(world.pending) == ["no_reply"]


async def test_read_tool_without_a_reply_stays_an_ordinary_error():
    """Okumada köprünün metni bugünkü gibi görünür; yazma uyarısı yok, sonuç kaydı yok."""
    from tests.modules.harness.test_stale_approval import became_read
    for error, shown in ((NoReplyError("köprü cevap alamadı"), "köprü cevap alamadı"), (NoReplyError(), "ulaşılamadı")):
        world = World(CRM)
        became_read(world.catalog)
        world.client, model = Raises(error), ScriptedModel(WRITE, answer("Olmadı."))
        meta = await world.handle(model)
        assert shown in told(model, 1) and TIMED_OUT not in told(model, 1)
        assert meta["steps"][0]["error"] != "timeout" and world.pending.rows == {}


async def test_unexpected_error_during_the_call_is_an_unknown_outcome():
    """Beklenmeyen hata koşuyu düşürür (bugünkü gibi); satır "cevap gelmedi" kalır, "yapıldı" görünmez (G5)."""
    world = world_of(True, False)
    world.client = Raises(RuntimeError("x"))
    with pytest.raises(Exception):  # noqa: B017
        await world.handle(ScriptedModel(WRITE, answer("x")))
    assert outcomes(world.pending) == ["no_reply"]


async def test_reply_is_recorded_as_done_or_error():
    class Refuses(Client):
        async def call(self, *args, **kw):
            await super().call(*args, **kw)
            return "alan eksik", True
    for client, outcome in ((Client(), "done"), (Refuses(), "error")):
        world = world_of(True, False)
        world.client = client
        meta = await world.handle(ScriptedModel(WRITE, answer("Tamam.")))
        assert outcomes(world.pending) == [outcome] and meta["steps"][0]["ok"] is (outcome == "done")


async def test_outcome_that_cannot_be_saved_does_not_turn_a_done_write_into_an_error(caplog):
    world = world_of(True, False)

    async def broken(*args):
        raise RuntimeError("db")
    world.pending.finish = broken
    meta = await world.handle(ScriptedModel(WRITE, answer("Açıldı.")))
    assert meta["steps"][0]["ok"] is True and "agent.write_outcome_not_saved" in caplog.text


@pytest.mark.parametrize("outcome,ok,error,text", [
    ("done", True, None, "İşlem yapıldı"), ("error", False, "tool_error", "Bağlı sistem hata döndü")])
@pytest.mark.parametrize("auto", [False, True])
async def test_recovery_tells_the_known_outcome(auto, outcome, ok, error, text):
    """Dış çağrı bitti ve sonucu yazıldı, süreç checkpoint'ten önce düştü (D3)."""
    world, rid = world_of(auto, False), uuid.uuid4()
    if not auto:
        action = await world.propose()
    finish = world.pending.finish

    async def dies(tenant, action_id, saved):
        if saved == "done":                                  # sahte istemci başarı döner; istenen sonuç yazılır
            await finish(tenant, action_id, outcome)
        raise asyncio.CancelledError
    world.pending.finish = dies
    with pytest.raises(CRASH):
        await (world.handle(ScriptedModel(WRITE), run_id=rid, durable=True) if auto
               else world.decide(action, run_id=rid, durable=True))
    world.pending.finish = finish
    meta, model = await recover(world, None if auto else action, rid)
    step = meta["steps"][-1]
    assert len(world.client.calls) == 1 and (step["ok"], step.get("error")) == (ok, error) and text in step["message"]
    assert text in told(model) and "yapılmış olabilir" not in told(model)
    if not auto:
        assert meta["action"]["status"] == ("approved" if ok else "failed")


async def test_next_write_of_the_same_tool_warns_on_the_card():
    """Uyarı yalnız cevapsız yazmadan sonra, aynı thread ve araçta; insanın onayladığı başarılı yazma kaldırır."""
    world, thread = World(replace(AUTO, api_write="approve"), caller=API), str(uuid.uuid4())

    async def propose():
        call = tool_call("crm__kayit_ac", {"ad": "x"}, cid=str(uuid.uuid4()))
        return (await world.handle(ScriptedModel(call), thread=thread))["pending_action"]

    first = await propose()
    assert "outcome_unknown_before" not in first
    world.client = Raises(TimeoutError())
    await world.decide(first["id"])
    world.client = Client()
    second = await propose()
    assert second["outcome_unknown_before"] is True
    await world.decide(second["id"])
    assert "outcome_unknown_before" not in await propose()


def test_connected_system_call_never_outlives_the_gateway():
    """Geçit çağrıyı 30 sn'de keser (D5): bizim süremiz ondan uzun olursa cevapsızlık sıradan hatadan ayrılamaz."""
    box = object.__new__(Toolbox)
    box._mcp, box._web, box._subtask_timeout, box._presentation = {"crm__x": object()}, {}, 0, None
    assert box.timeout_for("crm__x", 90) == MCP_CALL_TIMEOUT_S == 30
    assert box.timeout_for("crm__x", 5) == 5 and box.timeout_for("search_documents", 90) == 90


# --- Otonom görev (Y2, Y3, G3) ---------------------------------------------------------------------------------------
async def _task(model, autonomy, client, **kw):
    pending = Pending()
    out = await runner(model, autonomy, client=client, pending=pending).handle(
        caller(), ask(), run_id=kw.pop("run_id", None) or uuid.uuid4(), durable=True, **kw)
    return out.body["metadata"], pending


async def test_task_write_without_a_reply_sends_the_same_tool_to_approval_even_with_new_arguments():
    autonomy, client = Autonomy(), Raises(TimeoutError())
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS, cid="w1"),
                          tool_call("jira__createJiraIssue", {**ARGS, "summary": "başka"}, cid="w2"), answer("x"))
    meta, pending = await _task(model, autonomy, client)
    assert len(client.calls) == 1 and pending.proposed == 1 and autonomy.finished == [(None, 3)]
    assert meta["pending_action"]["outcome_unknown_before"] is True


async def test_parallel_task_write_that_is_still_running_does_not_ask():
    both = tool_call("jira__createJiraIssue", ARGS, cid="w1")
    other = tool_call("jira__createJiraIssue", {**ARGS, "summary": "başka"}, cid="w2")
    both["tool_calls"] += other["tool_calls"]
    autonomy, client = Autonomy(), Client()
    _, pending = await _task(ScriptedModel(both, answer("x")), autonomy, client)
    assert len(client.calls) == 2 and pending.proposed == 0 and autonomy.finished == [(True, 3)] * 2


async def test_earlier_unanswered_task_write_asks_with_the_warning():
    autonomy, client = Autonomy(), Client()
    autonomy.lost = True
    meta, pending = await _task(ScriptedModel(tool_call("jira__createJiraIssue", ARGS)), autonomy, client)
    assert client.calls == [] and pending.proposed == 1 and meta["pending_action"]["outcome_unknown_before"] is True


@pytest.mark.parametrize("earlier,ok,error", [("done", True, None), ("error", False, "tool_error"),
                                              ("no_reply", False, "failed")])
async def test_recovered_task_does_not_repeat_or_ask_for_its_own_write(earlier, ok, error):
    autonomy, client = Autonomy(), Client()
    autonomy.earlier = earlier
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("x"))
    meta, pending = await _task(model, autonomy, client, recovering=True)
    assert client.calls == [] and pending.proposed == 0
    assert (meta["steps"][0]["ok"], meta["steps"][0].get("error")) == (ok, error)


async def _card_in_recovery(earlier="error"):
    """Koşuda aynı argümanlı ilk yazma kesin hata almış, ikincisinin kartı açılmış; süreç düştü."""
    autonomy, client, pending, rid = Autonomy(blocked="over_run"), Client(), Pending(), uuid.uuid4()
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS, cid="w2"))
    out = await runner(model, autonomy, client=client, pending=pending).handle(
        caller(), ask(), run_id=rid, durable=True)
    autonomy.earlier = earlier

    async def again(model, **meta):
        out = await runner(model, autonomy, client=client, pending=pending).handle(
            caller(), ask(**meta), run_id=rid, durable=True, recovering=True)
        return out.body["metadata"]
    return out.body["metadata"]["pending_action"], again, client, pending


async def test_recovered_task_shows_its_open_card_instead_of_an_earlier_outcome():
    card, again, client, pending = await _card_in_recovery()
    meta = await again(ScriptedModel())
    assert meta["pending_action"] == card and client.calls == [] and pending.proposed == 1


async def test_recovered_task_runs_its_approved_card_once_and_tells_the_real_outcome():
    card, again, client, pending = await _card_in_recovery()
    row = pending.rows[uuid.UUID(card["id"])]
    await pending.decide(None, uuid.UUID(card["id"]), row[0], row[1], True)      # karar yazıldı, çağrı başlamadı
    model = ScriptedModel(answer("Açıldı."))
    meta = await again(model, hisar_action={"id": card["id"], "decision": "approve"})
    assert len(client.calls) == 1 and meta["action"] == {"id": card["id"], "status": "approved"}
    assert meta["steps"][-1]["ok"] is True and "SCRUM-12 oluşturuldu" in told(model)


# --- Yazma sürerken alt koşunun süresi dolar / koşu iptal edilir ------------------------------------------------------
class Hangs(Client):
    """Dış çağrı gitti, cevap gelmeden alt koşunun süresi doluyor."""

    async def call(self, *args, **kw):
        await super().call(*args, **kw)
        await asyncio.sleep(30)


def _nested(**kw):
    world = world_of(True, True)
    world.client, world.limits = Hangs(), {"delegate_timeout_s": 1}
    for name, value in kw.items():
        setattr(world, name, value)
    return world


async def test_sub_run_that_times_out_during_a_write_is_recorded_and_the_root_answer_is_left_alone():
    world = _nested()
    model = ScriptedModel(DELEGATE, WRITE, *(answer("Talebi açtım.") for _ in range(3)))
    meta = await world.handle(model)
    assert len(world.client.calls) == 1 and outcomes(world.pending) == ["no_reply"]
    assert world.text == "Talebi açtım." and len(model.calls) == 3
    assert [(s["ok"], s["error"]) for s in meta["steps"]] == [(False, "timeout")]


async def test_error_after_a_sub_run_timed_out_during_a_write_says_no_reply():
    class Breaks(ScriptedModel):
        async def complete(self, caller, body):
            if len(self.calls) == 2:
                raise AppError("assistant_unavailable", 502, "x")
            return await super().complete(caller, body)
    world = _nested()
    with pytest.raises(RunError) as e:
        await world.handle(Breaks(DELEGATE, WRITE))
    assert e.value.code == "assistant_unavailable" and {"field": "write", "issue": "no_reply"} in e.value.details


async def test_task_asks_after_a_sub_run_timed_out_during_a_write():
    """Alt asistanın yazması sürerken süresi doldu: kök aynı aracı başka argümanla da onaysız çalıştırmaz (G3)."""
    rule = ToolRule(uuid.uuid4(), "Kendisi", "crm", "kayit_ac", (), "auto", channels=("task",))
    world = _nested(autonomy=Autonomy(), caller=caller(), child=CRM,
                    definition=replace(BOSS, mcp=("crm",), mcp_write=True))
    world.catalog.rows, approved = [rule], world.catalog.approved

    async def personal(tenant_id, slugs):
        return [replace(s, identity_mode="user") for s in await approved(tenant_id, slugs)]
    world.catalog.approved = personal
    meta = await world.handle(ScriptedModel(DELEGATE, WRITE, tool_call("crm__kayit_ac", {"ad": "başka"}, cid="w2")),
                              run_id=uuid.uuid4(), durable=True)
    assert len(world.client.calls) == 1 and len(world.autonomy.records) == 1 and world.pending.proposed == 1
    assert meta["pending_action"]["outcome_unknown_before"] is True


async def test_outcome_is_saved_even_when_the_run_is_cancelled_while_saving():
    world, saving, go = world_of(True, False), asyncio.Event(), asyncio.Event()
    finish = world.pending.finish

    async def slow(*args):
        saving.set()
        await go.wait()
        await finish(*args)
    world.pending.finish = slow
    run = asyncio.create_task(world.handle(ScriptedModel(WRITE, answer("Açıldı."))))
    await asyncio.wait_for(saving.wait(), 5)
    run.cancel()
    await asyncio.wait([run], timeout=5)
    go.set()
    await asyncio.sleep(0.01)
    assert run.done() and outcomes(world.pending) == ["done"]


# --- Ağa çıkan kod (Y6) ----------------------------------------------------------------------------------------------
def _coder(model, pending, sandbox, network=True):
    return code_runner(model, sandbox, FakeFiles(), network=network, domains=FakeDomains("pypi.org"), pending=pending,
                       checkpoints=checkpoints_of(SAVER))


CODE = tool_call("run_code", {"code": "gizli_kod()"}, cid="k1")
CODER = body(model="assistant:veri")


async def test_network_code_is_not_rerun_after_a_crash():
    ran = []

    def dies(files, argv):
        ran.append(1)
        raise asyncio.CancelledError
    pending, rid = Pending(), uuid.uuid4()
    with pytest.raises(CRASH):
        await _coder(ScriptedModel(CODE), pending, FakeSandboxes(script=dies)).handle(
            PORTAL_USER, CODER, run_id=rid, durable=True)
    ((_, _, row, _, _),) = pending.rows.values()
    assert (row.connection_slug, row.tool, row.arguments) == (*NETWORK_CODE, {})             # kod metni yok
    model = ScriptedModel(answer("Kontrol edin."))
    out = await _coder(model, pending, FakeSandboxes(script=dies)).handle(
        PORTAL_USER, CODER, run_id=rid, durable=True, recovering=True)
    step = out.body["metadata"]["steps"][-1]
    assert ran == [1] and (step["ok"], step["error"]) == (False, "failed")
    assert "yeniden çalıştırılmadı" in told(model)


async def test_only_background_network_code_is_marked():
    for network, durable, marked in ((True, True, ["done"]), (False, True, []), (True, False, [])):
        pending = Pending()
        out = await _coder(ScriptedModel(CODE, answer("Bitti.")), pending, code_sandbox(), network).handle(
            PORTAL_USER, CODER, run_id=uuid.uuid4(), durable=durable)
        assert out.body["metadata"]["steps"][0]["ok"] is True and outcomes(pending) == marked
