"""Sonucu bilinmeyen yazma (CY adım 4): dış çağrı başladı, sonucu kaydedilmeden süreç düştü. Kurtarma çağrıyı hiçbir
yoldan yinelemez, "yapıldı" da "yapılmadı" da demez; onaysız yazan araç aynı thread'de insan onayına düşer. Gerçek
Postgres: tests/contracts/harness/test_recovered_write_db.py."""
import asyncio
import logging
import uuid
import warnings
from dataclasses import replace

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import NodeCancelledError

from hisar_core.errors import AppError
from modules.connections.contract import ToolRule
from modules.harness.domain import run_trail
from modules.harness.ports import CallStart
from modules.harness.services import agent_runner
from modules.harness.services.answer_checks import HINTS, UNKNOWN_WRITE, WRITE_NOT_DONE
from modules.harness.services.gateway_model import from_openai
from modules.harness.services.run_result import RunError
from modules.studio.contract import Definition
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import API, WRITE_DEF, Client
from tests.modules.harness.test_plan import PLAN_CALL, done, plan, step
from tests.modules.harness.test_recovered_cards import DELEGATE, PlanWorld, Runs, second
from tests.modules.harness.test_runs import CRYPTO, authenticate, generated_files
from tests.modules.harness.test_runs import Limits as RunLimits
from tests.modules.harness.test_stale_approval import ARGS, BOSS, CRM, World, became_read, closed
from tests.modules.harness.test_thread_runs import World as ThreadWorld
from tests.modules.harness.test_thread_runs import ask as thread_ask

APPROVE = replace(CRM, api_write="approve")
AUTO = replace(CRM, api_write="auto", api_auto_tools=("kayit_ac",))
WARNING = "İşlem sırasında kesinti oldu, sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol et"
# Yazmadan sonraki beklenmeyen hata `RunError` olarak çıkar (CY2 Y7; asıl hata `__cause__`)
CRASH = (NodeCancelledError, asyncio.CancelledError, ConnectionResetError, RunError)
WRITE = tool_call("crm__kayit_ac", ARGS, cid="w1")
RETRIES = {"agent_empty_retries": 2, "agent_fallback_enabled": 1}


class Dies(Client):
    """Verilen sıradaki dış çağrı gitti, sonucu kaydedilmeden süreç düştü."""

    def __init__(self, at=1):
        super().__init__()
        self.at = at

    async def call(self, *args, **kw):
        out = await super().call(*args, **kw)
        if len(self.calls) == self.at:
            await asyncio.sleep(0.01)              # paralel çağrı bitsin
            raise asyncio.CancelledError
        return out


def world_of(auto, nested):
    child = AUTO if auto else APPROVE
    world = World(BOSS if nested else child, caller=API if auto or not nested else World().caller)
    world.child = child if auto else CRM
    return world


async def crash(world, auto, nested, rid, thread=None, call=WRITE):
    """Dış çağrı sırasında düşen arka plan koşusu; onaylı yolda işlem kimliği döner."""
    before, kw = [DELEGATE] if nested else [], {"thread": thread} if thread else {}
    action = None
    if not auto:
        action = (await world.handle(ScriptedModel(*before, call), **kw))["pending_action"]["id"]
        kw = {}                                   # karar thread'i işlemin kaydından alır
    world.client, finish = Dies(), world.pending.finish

    async def lost(*args):
        """Süreç öldü: iptal edilen koşunun son yazımı da yapılmaz (yapıldığı hâl: test_stale_approval.py)."""
    world.pending.finish = lost
    with pytest.raises((*CRASH, AppError) if world.stream else CRASH):       # akışta düşme hata olayı olarak görünür
        await (world.handle(ScriptedModel(*before, call), run_id=rid, durable=True, **kw) if auto
               else world.decide(action, run_id=rid, durable=True))
    world.pending.finish = finish
    assert len(world.client.calls) == 1
    return action


async def recover(world, action, rid, model=None, **kw):
    model = model or ScriptedModel(answer("Kontrol edin."), answer("Kontrol edin."))
    meta = await (world.handle(model, run_id=rid, durable=True, recovering=True, **kw) if action is None
                  else world.decide(action, model=model, run_id=rid, durable=True, recovering=True))
    return meta, model


def told(model, i=0):
    return [m["content"] for m in model.calls[i][1]["messages"] if m["role"] == "tool"][-1]


PATHS = pytest.mark.parametrize("auto,nested", [(False, False), (False, True), (True, False), (True, True)])


# --- çağrı yinelenmez --------------------------------------------------------------------------------------------------
@PATHS
@pytest.mark.parametrize("stream", [False, True])
async def test_started_call_is_never_repeated(auto, nested, stream, caplog):
    caplog.set_level(logging.INFO, "hisar.agent")
    world, rid = world_of(auto, nested), uuid.uuid4()
    action = await crash(world, auto, nested, rid)
    world.stream = stream
    meta, _ = await recover(world, action, rid)
    assert len(world.client.calls) == 1
    assert meta.get("action") == ({"id": action, "status": "failed"} if action else None)
    steps = [s for s in meta["steps"] if s["tool"].startswith("mcp:")] or meta["steps"][0]["steps"]
    assert [(s["ok"], s["error"], s["message"]) for s in steps] == [(False, "failed", WARNING)]
    assert set(world.pending.failed_ids) == {r[2].id for r in world.pending.rows.values()}
    marks = [r.decision for r in caplog.records if getattr(r, "decision", None)]
    assert "outcome_unknown" in marks and '"x"' not in caplog.text
    assert all(ARGS["ad"] != v for r in caplog.records for v in vars(r).values())


@PATHS
async def test_second_recovery_before_the_first_checkpoint_repeats_nothing(auto, nested):
    """İlk kurtarma "bilinmiyor" satırını yazdı, sonucu checkpoint'e girmeden yeniden düştü."""
    world, rid = world_of(auto, nested), uuid.uuid4()
    action = await crash(world, auto, nested, rid)
    finish = world.pending.finish

    async def dies(*args):
        await finish(*args)
        raise asyncio.CancelledError
    world.pending.finish = dies
    with pytest.raises(CRASH):
        await recover(world, action, rid)
    world.pending.finish = finish
    meta, _ = await recover(world, action, rid)
    assert len(world.client.calls) == 1 and meta.get("action", {}).get("status") == ("failed" if action else None)


class Stops(ScriptedModel):
    """Araç sonucu checkpoint'e girdikten sonra model yanıtlarken düşen süreç."""

    async def complete(self, caller, body):
        await super().complete(caller, body)
        raise ConnectionResetError("süreç düştü")


@PATHS
async def test_second_recovery_after_the_checkpoint_repeats_nothing(auto, nested):
    world, rid = world_of(auto, nested), uuid.uuid4()
    action = await crash(world, auto, nested, rid)
    with pytest.raises(CRASH):
        await recover(world, action, rid, Stops())
    model = ScriptedModel(*[answer("Talebi açtım.") for _ in range(3)])
    await recover(world, action, rid, model)
    assert len(world.client.calls) == 1 and world.text == WARNING + "."


def rule(effect):
    return lambda w: setattr(w.catalog, "rows", [ToolRule(uuid.uuid4(), "K", "crm", "kayit_ac", (), effect)])


@pytest.mark.parametrize("auto", [False, True])
@pytest.mark.parametrize("change", [
    lambda w: became_read(w.catalog), lambda w: closed(w.catalog), rule("approve"),
    lambda w: setattr(w, "definition", replace(w.definition, api_auto_tools=(), api_write="approve")),
], ids=["okuma", "kapandi", "kural-onay", "liste-bosaldi"])
async def test_record_is_read_before_the_path_is_chosen(change, auto):
    """Kurtarmada araç okumaya döndü, kapandı, kurala girdi ya da listeden çıktı: çağrı yok, kart yok."""
    world, rid = world_of(auto, False), uuid.uuid4()
    action = await crash(world, auto, False, rid)
    cards = world.pending.proposed
    change(world)
    meta, model = await recover(world, action, rid)
    assert len(world.client.calls) == 1 and world.pending.proposed == cards and "pending_action" not in meta
    assert WARNING in told(model)


async def test_dry_run_recovery_reports_unknown_too(monkeypatch):
    world, rid = world_of(True, False), uuid.uuid4()
    await crash(world, True, False, rid)
    monkeypatch.setattr(agent_runner, "write_mode", lambda *args, **kw: "dry_run")
    meta, model = await recover(world, None, rid)
    assert len(world.client.calls) == 1 and WARNING in told(model) and "dry_run" not in str(meta["steps"])
    fresh = ScriptedModel(second(), answer("Bitti."))                                    # kip gerçekten kuru
    meta = await world.handle(fresh, run_id=uuid.uuid4(), durable=True)
    assert len(world.client.calls) == 1 and "[kuru çalıştırma]" in told(fresh, 1)


async def test_finished_parallel_write_is_not_repeated_or_doubted():
    world, rid = world_of(True, False), uuid.uuid4()
    both = tool_call("crm__kayit_ac", ARGS, cid="w1")
    both["tool_calls"] += second()["tool_calls"]
    world.client = Dies(at=2)
    with pytest.raises(CRASH):
        await world.handle(ScriptedModel(both), run_id=rid, durable=True)
    await asyncio.sleep(0)
    meta, model = await recover(world, None, rid)
    assert len(world.client.calls) == 2 and sorted(s["ok"] for s in meta["steps"]) == [False, True]
    assert len([m for m in model.calls[0][1]["messages"] if m["role"] == "tool" and WARNING in m["content"]]) == 1


async def test_saved_result_and_unstarted_decision_give_no_false_warning():
    world, rid = world_of(False, False), uuid.uuid4()
    action = (await world.handle(ScriptedModel(WRITE)))["pending_action"]["id"]
    start = world.pending.start

    async def dies(tenant, action_id):
        raise asyncio.CancelledError
    world.pending.start = dies                     # karar yazıldı, hak alınmadan düşüldü: bir kez çağrılır
    with pytest.raises(CRASH):
        await world.decide(action, run_id=rid, durable=True)
    assert world.client.calls == []
    world.pending.start = start
    with pytest.raises(CRASH):
        await recover(world, action, rid, Stops())
    assert len(world.client.calls) == 1
    meta, model = await recover(world, action, rid, ScriptedModel(answer("Talebi açtım.")))
    assert len(world.client.calls) == 1 and all(s["ok"] for s in meta["steps"])       # sonucu kaydedilmiş: uyarı yok
    assert world.text == "Talebi açtım." and WARNING not in str(model.calls)


# --- hak ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("status", ["pending", "rejected", "failed"])
async def test_right_not_granted_means_no_call(status):
    world = World()
    first = await world.propose()
    start = world.pending.start

    async def changed(tenant, action_id):
        world.pending.rows[action_id] = (*world.pending.rows[action_id][:4], status)
        return await start(tenant, action_id)
    world.pending.start = changed
    model = ScriptedModel(answer("Yapılmadı."))
    meta = await world.decide(first, model=model)
    assert world.client.calls == [] and "YAPILMADI" in told(model) and meta["steps"][-1]["error"] == "failed"


@pytest.mark.parametrize("auto", [False, True])
async def test_right_that_cannot_be_written_means_no_call(auto):
    world = world_of(auto, False)
    first = None if auto else (await world.handle(ScriptedModel(WRITE)))["pending_action"]["id"]

    async def down(*args, **kw):
        raise ConnectionResetError("veritabanı yok")
    world.pending.start = world.pending.record_auto = down
    with pytest.raises(ConnectionResetError):
        await (world.handle(ScriptedModel(WRITE)) if auto else world.decide(first))
    assert world.client.calls == []


async def test_same_arguments_are_a_new_write():
    """Tekillik çağrıyladır, argümanla değil: iki ardışık aynı yazma ve kesin hatadan sonra yeniden deneme çalışır."""
    world, thread = world_of(True, False), str(uuid.uuid4())
    await world.handle(ScriptedModel(WRITE, tool_call(world.tool, ARGS, cid="w2"), answer("Bitti.")), run_id=uuid.uuid4(),
                       durable=True, thread=thread)
    assert [c[2] for c in world.client.calls] == [ARGS, ARGS] and world.pending.proposed == 0

    class Fails(Client):
        async def call(self, *args, **kw):
            await super().call(*args, **kw)
            return "alan eksik", True
    world.client = Fails()
    await world.handle(ScriptedModel(tool_call(world.tool, ARGS, cid="w3"), tool_call(world.tool, ARGS, cid="w4"),
                                     answer("Olmadı.")), run_id=uuid.uuid4(), durable=True, thread=thread)
    assert len(world.client.calls) == 2 and world.pending.proposed == 0


@pytest.mark.parametrize("stream", [False, True])
async def test_calls_without_an_id_are_separate_writes(stream):
    world = world_of(True, False)
    world.stream = stream
    bare = [tool_call(world.tool, {"ad": str(n)}, cid="") for n in (1, 2)]
    for m in bare:
        del m["tool_calls"][0]["id"]
    await world.handle(ScriptedModel(*bare, answer("Bitti.")), run_id=uuid.uuid4(), durable=True)
    assert [c[2] for c in world.client.calls] == [{"ad": "1"}, {"ad": "2"}]
    assert len({r[3] for r in world.pending.rows.values()}) == 2
    broken = {"tool_calls": [{"function": {"name": "x", "arguments": "{"}}]}
    assert from_openai(broken).invalid_tool_calls[0]["id"] != from_openai(broken).invalid_tool_calls[0]["id"]


@pytest.mark.parametrize("stream", [False, True])
async def test_repeated_call_ids_are_separate_writes(stream):
    """Her turda aynı kimliği veren model: ikinci yazma ilkinin kaydına takılmaz; aynı turdaki eş kimlikler de ayrı."""
    world = world_of(True, False)
    world.stream = stream
    both = tool_call(world.tool, {"ad": "2"}, cid="w1")
    both["tool_calls"] += tool_call(world.tool, {"ad": "3"}, cid="w1")["tool_calls"]
    await world.handle(ScriptedModel(tool_call(world.tool, {"ad": "1"}, cid="w1"), both, answer("Bitti.")),
                       run_id=uuid.uuid4(), durable=True)
    assert sorted(c[2]["ad"] for c in world.client.calls) == ["1", "2", "3"]
    ids = [r[3] for r in world.pending.rows.values()]
    assert ids[0] == "w1" and len(set(ids)) == 3


# --- checkpoint sırası ---------------------------------------------------------------------------------------------------
class Slow(InMemorySaver):
    """Yavaş kayıt; süreç içi iptal yazımı bitirir, `kill` bitirmez: ölçülen, araç başlarken süren yazım sayısı."""
    writing = 0

    async def aput(self, *args, **kw):
        self.writing += 1
        await asyncio.sleep(0.05)
        self.writing -= 1
        return await super().aput(*args, **kw)


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("nested", [False, True])
async def test_model_turn_is_saved_before_the_tool_starts(nested, stream):
    world = world_of(True, nested)
    world.saver = Slow()
    world.checkpoints, world.stream = checkpoints_of(world.saver), stream
    seen = []

    class Watching(Client):
        async def call(self, *args, **kw):
            seen.append(world.saver.writing)
            return await super().call(*args, **kw)
    world.client = Watching()
    before = [DELEGATE] if nested else []
    await world.handle(ScriptedModel(*before, WRITE, answer("Bitti."), answer("Bitti.")), run_id=uuid.uuid4(),
                       durable=True)
    assert seen == [0]


async def test_durable_run_without_a_checkpointer_gives_no_warning():
    world = World(Definition("medium", "Sohbet", (), 0.1), caller=API)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        await world.handle(ScriptedModel(answer("Selam.")), run_id=uuid.uuid4(), durable=True)
    assert world.text == "Selam."


# --- onaysız yazma sonradan onay ister (karar 1) ---------------------------------------------------------------------------
async def test_next_automatic_write_asks_until_a_person_approves_one():
    world, rid, thread = world_of(True, False), uuid.uuid4(), str(uuid.uuid4())
    await crash(world, True, False, rid, thread)
    meta, _ = await recover(world, None, rid, ScriptedModel(second()), thread=thread)      # aynı koşuda
    card = meta["pending_action"]
    assert len(world.client.calls) == 1 and card["arguments"] == {"ad": "2"}
    await world.decide(card["id"], "reject", run_id=rid, durable=True)
    meta = await world.handle(ScriptedModel(tool_call(world.tool, {"ad": "3"}, cid="w3")), run_id=uuid.uuid4(),
                              durable=True, thread=thread)                                 # sonraki koşuda da
    assert len(world.client.calls) == 1 and meta["pending_action"]
    await world.decide(meta["pending_action"]["id"], run_id=uuid.uuid4(), durable=True)
    assert len(world.client.calls) == 2
    meta = await world.handle(ScriptedModel(tool_call(world.tool, {"ad": "4"}, cid="w4"), answer("Açtım.")),
                              run_id=uuid.uuid4(), durable=True, thread=thread)
    assert len(world.client.calls) == 3 and "pending_action" not in meta                   # onaydan sonra yine onaysız


async def test_successful_parallel_automatic_write_does_not_lift_the_question():
    world, rid, thread = world_of(True, False), uuid.uuid4(), str(uuid.uuid4())
    both = tool_call("crm__kayit_ac", ARGS, cid="w1")
    both["tool_calls"] += second()["tool_calls"]
    world.client = Dies()                          # w1 yarım kaldı, w2 bitti
    with pytest.raises(CRASH):
        await world.handle(ScriptedModel(both), run_id=rid, durable=True, thread=thread)
    meta, _ = await recover(world, None, rid, ScriptedModel(tool_call(world.tool, {"ad": "3"}, cid="w3")),
                            thread=thread)
    assert len(world.client.calls) == 2 and meta["pending_action"]["arguments"] == {"ad": "3"}


async def test_approved_card_without_a_reply_makes_automatic_writes_ask_too():
    """Uyarı ve zorunlu onay tek ölçütle (CY2 D2): cevapsız yazma kartla da başlamış olsa sonraki onaysız yapılmaz."""
    world, rid, thread = world_of(False, False), uuid.uuid4(), str(uuid.uuid4())
    action = await crash(world, False, False, rid, thread)
    await recover(world, action, rid)
    world.definition = AUTO
    meta = await world.handle(ScriptedModel(second(), answer("Bitti.")), run_id=uuid.uuid4(), durable=True,
                              thread=thread)
    assert len(world.client.calls) == 1 and meta["pending_action"]["outcome_unknown_before"] is True


async def test_without_an_approval_path_nothing_is_called_and_the_run_ends(monkeypatch):
    world, rid, thread = world_of(True, False), uuid.uuid4(), str(uuid.uuid4())
    await crash(world, True, False, rid, thread)
    from modules.harness.services import write_gate
    real = write_gate.call_context
    monkeypatch.setattr(write_gate, "call_context", lambda request: replace(real(request), approvals_ready=False))
    model = ScriptedModel(second(), answer("Kontrol edin."))
    meta, _ = await recover(world, None, rid, model, thread=thread)
    assert len(world.client.calls) == 1 and "pending_action" not in meta and WARNING in told(model, 1)


async def test_automatic_call_that_already_has_a_card_goes_the_card_way():
    world = world_of(False, False)
    card = (await world.handle(ScriptedModel(WRITE)))["pending_action"]["id"]
    row = world.pending.rows[uuid.UUID(card)]
    assert await world.pending.record_auto(API.tenant_id, "api", "talep", "crm", "kayit_ac",
                                           thread_id=row[2].thread_id, tool_call_id="w1") == CallStart.REFUSED
    world.definition = AUTO                        # kart beklerken araç otomatik listeye alındı
    await world.decide(card, "reject")
    assert world.client.calls == [] and world.pending.autos == []


# --- cevap denetimi ----------------------------------------------------------------------------------------------------------
@PATHS
@pytest.mark.parametrize("claim", ["Talebi açtım.", "Talebiniz oluşturuldu.", "Onayını bekliyorum."])
async def test_claim_after_an_unknown_write_becomes_the_warning(claim, auto, nested):
    """Yeniden deneme hakkı ve yedek model varken de: ikisi de yazmayı yeniden isteten ipucuyla çalışırdı."""
    world, rid = world_of(auto, nested), uuid.uuid4()
    world.limits, world.fallback = RETRIES, "yedek"
    action = await crash(world, auto, nested, rid)
    model = ScriptedModel(*[answer(claim) for _ in range(6)])
    await recover(world, action, rid, model)
    sent = "".join(m["content"] or "" for c in model.calls for m in c[1]["messages"])
    assert world.text == WARNING + "." and WRITE_NOT_DONE not in sent
    assert HINTS["fabricated_write"] not in sent and HINTS["fabricated_approval"] not in sent
    assert len(model.calls) == (2 if nested else 1) and len(world.client.calls) == 1


async def test_plan_step_with_an_unknown_write_marks_the_root_answer():
    world, rid = PlanWorld(), uuid.uuid4()
    world.limits, world.fallback = RETRIES, "yedek"
    write = tool_call("jira__createJiraIssue", {"n": 1}, cid="w1")
    card = (await world.handle(ScriptedModel(PLAN_CALL, plan(step("Kaydı aç", id="a", skill="kayit")), write),
                               run_id=rid))["pending_action"]
    world.client = Dies()
    with pytest.raises(CRASH):
        await world.handle(ScriptedModel(), card["id"], run_id=rid)
    model = ScriptedModel(done("Kaydı açtım"), *[answer("Kaydı açtım.") for _ in range(4)])
    out = await world.handle(model, card["id"], run_id=rid, recovering=True)
    assert len(world.client.calls) == 1 and len(model.calls) == 2
    assert out["action"] == {"id": card["id"], "status": "failed"} and world.text == WARNING + "."


async def test_truthful_answer_and_later_executed_write_are_left_alone():
    world, rid, thread = world_of(True, False), uuid.uuid4(), str(uuid.uuid4())
    await crash(world, True, False, rid, thread)
    await recover(world, None, rid, ScriptedModel(answer("Sonucu bilmiyorum; CRM'den bakın.")), thread=thread)
    assert world.text == "Sonucu bilmiyorum; CRM'den bakın."
    card = (await world.handle(ScriptedModel(second()), run_id=uuid.uuid4(), durable=True,
                               thread=thread))["pending_action"]["id"]
    await world.decide(card, model=ScriptedModel(answer("Talebi açtım.")), run_id=uuid.uuid4(), durable=True)
    assert world.text == "Talebi açtım."


@pytest.mark.parametrize("definition", [AUTO, APPROVE])
async def test_answer_of_a_later_run_is_not_replaced_after_a_check(definition):
    """Kullanıcı sonradan kontrol ettirdi: "bilinmiyor" işareti yazmanın yapıldığı koşuda kalır."""
    world, rid, thread = world_of(True, False), uuid.uuid4(), str(uuid.uuid4())
    await crash(world, True, False, rid, thread)
    await recover(world, None, rid, ScriptedModel(answer("Talebi açtım.")), thread=thread)
    assert world.text == WARNING + "."
    world.definition, world.limits = definition, RETRIES
    model = ScriptedModel(answer("Kontrol ettim: talebiniz oluşturuldu."))
    await world.handle(model, "Kontrol et", run_id=uuid.uuid4(), durable=True, thread=thread)
    assert world.text == "Kontrol ettim: talebiniz oluşturuldu." and len(model.calls) == 1


async def test_write_of_a_delegate_before_the_crash_still_backs_the_roots_claim():
    """Alt asistan yazdı, sonucu checkpoint'te, cevabını yazarken süreç düştü; kökün de yazma yolu var."""
    class StopsThird(ScriptedModel):
        async def complete(self, caller, body):
            if len(self.calls) == 2:
                raise ConnectionResetError("süreç düştü")
            return await super().complete(caller, body)
    world, rid = world_of(True, True), uuid.uuid4()
    world.definition = replace(world.definition, mcp=AUTO.mcp, mcp_write=True, api_write="auto",
                               api_auto_tools=AUTO.api_auto_tools)
    with pytest.raises(CRASH):
        await world.handle(StopsThird(DELEGATE, WRITE), run_id=rid, durable=True)
    model = ScriptedModel(answer("Alt bitti."), answer("Talebi açtım."))
    await recover(world, None, rid, model)
    assert any("kayit_ac" in t["function"]["name"] for t in model.calls[-1][1]["tools"])
    assert world.text == "Talebi açtım." and len(world.client.calls) == 1


def killed(handle):
    """Süreç kapanınca koşunun kendisi de iptal olur (düğümün iptali değil): koşu kaydı `in_progress` kalır."""
    async def run(caller, body, **kw):
        try:
            return await handle(caller, body, **kw)
        except NodeCancelledError as exc:
            raise asyncio.CancelledError from exc
    return run


async def test_sealed_agent_step_carries_no_message(monkeypatch):
    world, rid = world_of(True, False), uuid.uuid4()
    await crash(world, True, False, rid)
    real = run_trail.seal_step
    monkeypatch.setattr(run_trail, "seal_step", lambda step, sealed, hide_tools=False: real(step, sealed=True))
    meta, _ = await recover(world, None, rid)
    assert [(s["error"], "message" in s) for s in meta["steps"]] == [("failed", False)]


# --- dış yüz ----------------------------------------------------------------------------------------------------------------
async def test_run_api_shape_of_an_unknown_write_and_the_next_question():
    runs = Runs(world_of(True, False))
    runs.world.client, runs.svc._handle = Dies(), killed(runs.handle)
    rid = await runs.start()
    runs.model = ScriptedModel(WRITE)
    with pytest.raises(CRASH):
        await runs.svc.execute_queued(API.tenant_id, rid)
    assert await runs.work(rid, ScriptedModel(second())) == "requires_action"
    run = await runs.svc.get(API, rid)
    assert run["required_action"]["type"] == "approve_tool_call"
    assert {k: run["required_action"]["action"][k] for k in ("tool", "arguments")} == {
        "tool": "kayit_ac", "arguments": {"ad": "2"}}
    assert {"id", "expires_at"} <= set(run["required_action"]["action"])
    await runs.act(rid, run["required_action"]["action"]["id"])
    assert await runs.work(rid, ScriptedModel(answer("Bitti."))) == "completed"
    assert [c[2] for c in runs.world.client.calls] == [ARGS, {"ad": "2"}]


async def test_run_api_completes_and_the_unknown_step_has_no_new_key():
    runs = Runs(world_of(True, False))
    runs.world.client, runs.svc._handle = Dies(), killed(runs.handle)
    rid = await runs.start()
    runs.model = ScriptedModel(WRITE)
    with pytest.raises(CRASH):
        await runs.svc.execute_queued(API.tenant_id, rid)
    assert await runs.work(rid, ScriptedModel(answer("Sonucu bilinmiyor."))) == "completed"
    (shown,) = (await runs.svc.get(API, rid))["output"]["steps"]
    assert shown == {"tool": "mcp:CRM/kayit_ac", "arguments": ARGS, "ok": False, "error": "failed",
                     "message": WARNING}


async def test_next_wait_run_of_the_same_thread_is_interrupted():
    from modules.harness.services.run_service import RunService
    definition = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))
    call = tool_call("jira__createJiraIssue", {"n": 1}, cid="w1")
    world = ThreadWorld(ScriptedModel(call), definition)
    world.client = Dies()
    runs, threads = world.service()
    tid = await world.thread()
    rid = uuid.UUID((await runs.background(API, tid, thread_ask("Aç")))["run_id"])
    worker = RunService(world.store, killed(world.handle), RunLimits(), generated_files(), CRYPTO, None, authenticate)
    with pytest.raises(CRASH):
        await worker.execute_queued(API.tenant_id, rid)
    world.model = ScriptedModel(answer("Sonucu bilinmiyor."))
    assert await worker.execute_queued(API.tenant_id, rid) == "completed"
    assert UNKNOWN_WRITE not in str(await runs.join(API, tid, rid)) + str(await threads.get(API, tid)) + str(
        await threads.history(API, tid, {"limit": 20}))
    world.model = ScriptedModel(tool_call("jira__createJiraIssue", {"n": 2}, cid="w2"))
    (stop,) = (await runs.wait(API, tid, thread_ask("Bir daha")))["__interrupt__"]
    assert stop["value"]["arguments"] == {"n": 2} and len(world.client.calls) == 1
