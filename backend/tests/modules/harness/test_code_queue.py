"""Kod çalıştırma sırası (CAK): önce kurumun, sonra platformun kapısı; geliş düzeni, adil pay, toplam bekleme, akışta
`queued` olayı (`reason: "code"`, 0 = sıra geldi) ve her çıkışta yerlerin bırakılması."""
import asyncio
import json
import logging
import uuid
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.harness.services import code_queue, code_session, code_tools, gate_queue
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.code_queue import PLATFORM, CodeQueue, QueueNotice, Shares, shares
from modules.studio.contract import Definition, Delegate, Skill
from tests.modules.harness.test_agent_runner import (
    CALLER,
    PORTAL_USER,
    TENANT,
    FakeFiles,
    Library,
    ScriptedModel,
    Search,
    Store,
    StoredAssistant,
    answer,
    body,
    code_limits,
    code_runner,
    code_sandbox,
    tool_call,
)
from tests.modules.harness.test_code_sessions import BUSY, DOWN, ask, gates, run_code, settled, tool_texts

OTHER = uuid.uuid4()
FREEING: list[asyncio.Task[None]] = []
EMBED = replace(CALLER, purpose="embed", user=None)


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(gate_queue, "POLL_S", 0.01)
    monkeypatch.setattr(code_queue, "RETRY_S", 0.02)


def queue(code_gates, *, tenant=TENANT, per_tenant=2, total=3, wait_s=5.0, events=None):
    notice = QueueNotice((events if events is not None else []).append)
    return CodeQueue(code_gates, tenant, Shares(per_tenant, total, wait_s, 60), notice)


async def holds(q, seconds, done, name):
    wait = q.wait()
    slot = await q.enter(wait)
    try:
        await asyncio.sleep(seconds)
        done.append(name)
    finally:
        await slot.release()
        q.leave(wait)


# --- kapılar -------------------------------------------------------------------------------------------------------

async def test_first_come_first_served_within_the_tenant():
    code_gates, done = gates(), []
    q = queue(code_gates, per_tenant=1)
    tasks = []
    for name in "abcd":
        tasks.append(asyncio.create_task(holds(q, 0.03, done, name)))
        await asyncio.sleep(0.002)
    await asyncio.gather(*tasks)
    assert done == list("abcd")


def test_no_tenant_can_take_every_platform_place():
    """Kurum değeri yükseltilse de etkin pay toplamın bir eksiği; toplam 1 ise 1."""
    assert [shares(per, total, 120, 60).per_tenant for per, total in ((8, 10), (16, 10), (10, 10), (5, 1), (0, 5))] == [
        8, 9, 9, 1, 1]


async def test_another_tenant_gets_in_while_one_fills_its_share():
    code_gates, done = gates(), []
    first = [asyncio.create_task(holds(queue(code_gates, per_tenant=2), 0.2, done, "a")) for _ in range(6)]
    await asyncio.sleep(0.02)
    await asyncio.wait_for(holds(queue(code_gates, tenant=OTHER, per_tenant=2), 0, done, "b"), 0.1)
    assert done == ["b"]
    for task in first:
        task.cancel()
    await asyncio.gather(*first, return_exceptions=True)


async def test_waits_of_one_call_share_one_budget():
    code_gates = gates()
    held = await code_gates.platform.enter(PLATFORM, 1)
    q = queue(code_gates, total=1, per_tenant=1, wait_s=0.1)
    wait = q.wait()
    with pytest.raises(AppError) as exc:
        await q.enter(wait)
    assert (exc.value.code, exc.value.status, exc.value.message) == ("sandbox_busy", 429, BUSY)
    await code_gates.platform.leave(PLATFORM, held)
    assert wait.left == 0
    await asyncio.sleep(0.02)                                   # vazgeçen bilet arkada sıradan düşer
    slot = await q.enter(wait)                                  # yer boşsa süre bitmiş çağrı da girer
    await slot.release()
    await asyncio.sleep(0.02)
    assert not any(code_gates.tenant._leases.values()) and not any(code_gates.platform._waiting.values())


@pytest.mark.parametrize("ends", ["cancel", "error"])
async def test_waiting_for_the_platform_gives_the_tenant_place_back(ends):
    code_gates = gates()
    await code_gates.platform.enter(PLATFORM, 1)
    waiting = asyncio.create_task(queue(code_gates, total=1, per_tenant=1).enter(queue(code_gates).wait()))
    await asyncio.sleep(0.03)
    assert any(code_gates.tenant._leases.values())              # beklerken kurumun yeri tutuluyor
    if ends == "cancel":
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
    else:
        async def down(*args):
            raise ConnectionError("redis yok")
        code_gates.platform.join = down
        with pytest.raises(AppError) as exc:
            await waiting
        assert (exc.value.code, exc.value.message) == ("sandbox_unavailable", DOWN)
    await asyncio.sleep(0.02)
    assert not any(code_gates.tenant._leases.values()) and not any(code_gates.platform._waiting.values())


async def test_tenant_place_is_kept_alive_while_waiting_for_the_platform(monkeypatch):
    from modules.harness.services import gate_lease

    monkeypatch.setattr(gate_lease, "HEARTBEAT_S", 0.01)
    code_gates, renewed = gates(), []
    await code_gates.platform.enter(PLATFORM, 1)
    real = code_gates.tenant.renew

    async def renew(key, lease):
        renewed.append(key)
        return await real(key, lease)
    code_gates.tenant.renew = renew
    q = queue(code_gates, total=1, per_tenant=1, wait_s=0.1)
    with pytest.raises(AppError):
        await q.enter(q.wait())
    assert len(renewed) >= 2


async def test_redis_down_means_no_code_not_unqueued_code():
    code_gates, sandbox = gates(), code_sandbox()

    async def down(*args):
        raise ConnectionError("redis yok")
    code_gates.tenant.join = down
    model = ScriptedModel(run_code(), answer("Olmadı."))
    await code_runner(model, sandbox, FakeFiles(), code_gates=code_gates).handle(PORTAL_USER, ask())
    assert DOWN in tool_texts(model)[0] and sandbox.opened == []


# --- açık alan dolu --------------------------------------------------------------------------------------------------

async def test_open_space_limit_is_waited_without_blocking_open_spaces():
    """Açık alan sınırı (2) dolu: üçüncü koşu yerini bırakıp bekler, açık alanların komutları sürer, yer açılınca açar."""
    code_gates, sandbox = gates(), code_sandbox()
    others = [(await sandbox.open(TENANT, {}, 5)).id for _ in range(2)]
    late = asyncio.create_task(code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, FakeFiles(),
                                           code_gates=code_gates).handle(PORTAL_USER, ask()))
    await asyncio.sleep(0.05)
    done: list[str] = []
    await asyncio.wait_for(asyncio.gather(*(holds(queue(code_gates), 0, done, n) for n in "ab")), 0.5)
    assert sorted(done) == ["a", "b"] and not late.done()
    await sandbox.close(TENANT, others[0])
    out = await asyncio.wait_for(late, 1)
    assert out.body["metadata"]["steps"][0]["ok"] is True
    await sandbox.close(TENANT, others[1])
    await settled(sandbox, code_gates)


async def test_open_space_never_frees_ends_with_the_busy_message():
    code_gates, sandbox = gates(), code_sandbox()
    held = [(await sandbox.open(TENANT, {}, 5)).id for _ in range(2)]
    model = ScriptedModel(run_code(), answer("Sonra dene."))
    limits = code_limits(sandbox_queue_wait_s=0.1)
    out = await code_runner(model, sandbox, FakeFiles(), code_gates=code_gates, limits=limits).handle(
        PORTAL_USER, ask())
    step = out.body["metadata"]["steps"][0]
    assert BUSY in tool_texts(model)[0] and (step["ok"], step["error"]) == (False, "failed")
    for session in held:
        await sandbox.close(TENANT, session)
    await settled(sandbox, code_gates)


# --- akış olayı ------------------------------------------------------------------------------------------------------

async def full_then_freed(code_gates):
    """Kurumun iki yeri dolu; biri, sıraya giren olunca bırakılır (süreye bağlı değil)."""
    gate = code_gates.tenant
    held = [await gate.enter(TENANT, 2) for _ in range(2)]

    waiting, join = asyncio.Event(), gate.join

    async def joined(*args):
        waiting.set()
        return await join(*args)
    gate.join = joined

    async def free():
        await waiting.wait()
        await asyncio.sleep(0.02)
        await gate.leave(TENANT, held[0])
    FREEING.append(asyncio.create_task(free()))


async def streamed(model, code_gates, sandbox=None, caller=CALLER, protocol="openai", **kw):
    out = await code_runner(model, sandbox or code_sandbox(), FakeFiles(), code_gates=code_gates, **kw).handle(
        caller, body(model="assistant:veri", stream=True), protocol=protocol)
    return b"".join([c async for c in out.chunks]).decode()


def queued_in(raw):
    return [json.loads(line[6:])["hisar"] for line in raw.splitlines()
            if line.startswith("data: ") and '"queued"' in line]


async def test_queue_event_carries_the_reason_and_zero_when_the_turn_comes():
    code_gates = gates()
    await full_then_freed(code_gates)
    said = {**run_code(), "content": "Hesaplıyorum."}                     # metinden sonra gelen olay
    raw = await streamed(ScriptedModel(said, answer("Sonuç 42.")), code_gates)
    assert queued_in(raw) == [{"type": "queued", "position": 1, "reason": "code"},
                              {"type": "queued", "position": 0, "reason": "code"}]
    chunks = [json.loads(line[6:]) for line in raw.splitlines() if line.startswith("data: {")]
    assert all(c["choices"][0]["delta"] == {} for c in chunks if "hisar" in c)
    assert chunks[-1]["metadata"]["answer"].strip() == "Sonuç 42."
    text = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks if c.get("choices"))
    assert text.replace(" ", "") == "Hesaplıyorum.Sonuç42."


async def test_agent_protocol_carries_the_same_body_as_a_custom_event():
    code_gates = gates()
    await full_then_freed(code_gates)
    raw = await streamed(ScriptedModel(run_code(), answer("Tamam.")), code_gates, caller=PORTAL_USER, protocol="agent")
    events = [e for e in raw.split("\n\n") if '"queued"' in e]
    assert events == ['event: custom\ndata: {"type": "queued", "position": 1, "reason": "code"}',
                      'event: custom\ndata: {"type": "queued", "position": 0, "reason": "code"}']


async def test_no_queue_event_when_nothing_was_waited():
    assert "queued" not in await streamed(ScriptedModel(run_code(), answer("Tamam.")), gates())


async def test_expired_wait_sends_no_zero_the_failed_step_ends_it():
    code_gates = gates()
    for _ in range(2):
        await code_gates.tenant.enter(TENANT, 2)
    raw = await streamed(ScriptedModel(run_code(), answer("Sonra dene.")), code_gates,
                         limits=code_limits(sandbox_queue_wait_s=0.05))
    assert {e["position"] for e in queued_in(raw)} == {1}
    step = next(json.loads(line[6:])["hisar"] for line in raw.splitlines() if '"type": "step"' in line)
    assert (step["ok"], step["error"]) == (False, "failed")


async def test_position_comes_only_from_the_tenants_own_queue():
    """Y4: platform kapısında başka kurumların bekleyenleri sayıyı değiştirmez, sabit 1."""
    code_gates, events = gates(), []
    await code_gates.platform.enter(PLATFORM, 1)
    for n in range(4):
        await code_gates.platform.join(PLATFORM, 1, f"baska-{n}")
    q = queue(code_gates, total=1, per_tenant=1, wait_s=0.05, events=events)
    with pytest.raises(AppError):
        await q.enter(q.wait())
    assert {e["position"] for e in events} == {1}


async def test_parallel_calls_end_the_queue_only_when_none_waits():
    code_gates, events = gates(), []
    q = queue(code_gates, per_tenant=1, events=events)
    held = await code_gates.tenant.enter(TENANT, 1)
    calls = [asyncio.create_task(holds(q, 0.04, [], n)) for n in "ab"]
    await asyncio.sleep(0.03)
    await code_gates.tenant.leave(TENANT, held)
    await asyncio.gather(*calls)
    assert [e["position"] for e in events] == [1, 0]             # ilki girince 0 yok, ikinci hâlâ sırada


async def test_opening_left_by_its_starter_stops_counting_in_the_queue_when_it_ends():
    """Açılışı başlatan çağrı gitti, paralel çağrı onu bekliyor. Açık alan sınırı dolu olduğu için açılış, gidenin
    adına sıra yazmayı sürdürür; açılış düşünce yazı kalkar. Kalmasa sonraki çağrının sırası gelince 0 yayımlanmazdı."""
    code_gates, events = gates(), []
    q = queue(code_gates, per_tenant=1, wait_s=0.15, events=events)

    async def full():
        raise AppError("sandbox_busy", 429, BUSY)
    session = code_session.CodeSession(code_sandbox(), TENANT, q, full, None, None)
    first, second = q.wait(), q.wait()
    starter = asyncio.create_task(session.ready(first))
    await asyncio.sleep(0.01)
    other = asyncio.create_task(session.ready(second))
    await asyncio.sleep(0.01)
    starter.cancel()
    await asyncio.wait({starter})
    q.leave(first)                                               # `CodeTools` bitişte bırakır; açılış yeniden yazar
    with pytest.raises(AppError):
        await other
    held = await code_gates.tenant.enter(TENANT, 1)
    events.clear()
    asyncio.get_running_loop().call_later(0.03, lambda: FREEING.append(
        asyncio.ensure_future(code_gates.tenant.leave(TENANT, held))))
    await holds(q, 0, [], "sonraki")
    assert events[-1]["position"] == 0


async def test_last_event_repeats_while_waiting_in_both_queues(monkeypatch):
    monkeypatch.setattr(gate_queue, "HEARTBEAT_S", 0.03)
    monkeypatch.setattr(code_queue, "HEARTBEAT_S", 0.03)
    code_gates, events = gates(), []
    await code_gates.tenant.enter(TENANT, 1)
    q = queue(code_gates, per_tenant=1, wait_s=0.2, events=events)
    with pytest.raises(AppError):
        await q.enter(q.wait())
    assert len(events) >= 3 and events[0] == events[-1] == {"type": "queued", "position": 1, "reason": "code"}
    gate = ConcurrencyGate()
    await gate.enter(TENANT, 1)
    seen = []
    with pytest.raises(AppError):
        async for position in gate_queue.turns(gate, TENANT, 1, 0.2, "bilet"):
            seen.append(position)
    assert len(seen) >= 3 and set(seen) == {1}


async def test_queue_wait_is_logged_with_its_scope_and_no_content(caplog):
    code_gates = gates()
    await code_gates.platform.enter(PLATFORM, 1)
    q = queue(code_gates, total=1, per_tenant=1, wait_s=0.03)
    with caplog.at_level(logging.INFO, "hisar.agent"), pytest.raises(AppError):
        await q.enter(q.wait())
    (record,) = [r for r in caplog.records if r.message == "agent.code_queue"]
    assert (record.outcome, record.scope) == ("timeout", "platform") and record.waited_ms >= 30


RESULT = {"summary": "42", "findings": [], "files": [], "status": "done"}
CODE_SKILL = Skill("hesapla", "Hesapla", "Genel", "Hesap işi", "Kodla hesapla.", kind="task", tool_scope=("code",))
NESTED = {
    "alt_asistan": (Definition("medium", "Yönet.", (), 0.1, delegates=(Delegate("hesap", "Hesap işi"),)),
                    (tool_call("ask_assistant", {"assistant": "hesap", "question": "42 yap"}), run_code(), answer("42"))),
    "alt_gorev": (Definition("medium", "Yönet.", (), 0.1, code_exec=True, subtasks=True,
                             skills=("hesapla",)),
                  (tool_call("sub_task", {"skill": "hesapla", "task": "42 yap"}), run_code(),
                   tool_call("SubTaskResult", RESULT))),
}


async def nested(kind, code_gates, **limits):
    """İç içe koşunun kod çağrısı sırada; ana akışın ham metni."""
    boss, script = NESTED[kind]
    store = Store(StoredAssistant("hesap", "Hesap", Definition("medium", "Hesapla.", (), 0.1, code_exec=True), ()),
                  StoredAssistant("yonetici", "Yönetici", boss, ()))
    runner = AgentRunner(ScriptedModel(*script, answer("Sonuç 42.")),
                         code_limits(delegates_per_assistant=3, **limits), Search(), Library(), ConcurrencyGate(), store,
                         {"hesapla": CODE_SKILL}, model_context=lambda role: 16384, sandbox=code_sandbox(),
                         files=FakeFiles(), code_gates=code_gates)
    out = await runner.handle(PORTAL_USER, body(model="assistant:yonetici", stream=True))
    return b"".join([c async for c in out.chunks]).decode()


@pytest.mark.parametrize("kind", NESTED)
async def test_nested_runs_wait_shows_on_the_main_stream(kind):
    """İç içe grafiğin kendi yazıcısı ana akışa ulaşmaz (LangGraph `subgraphs` kapalı): bildirim kökünkü, tek."""
    code_gates = gates()
    await full_then_freed(code_gates)
    assert [e["position"] for e in queued_in(await nested(kind, code_gates))] == [1, 0]


@pytest.mark.parametrize("kind", NESTED)
async def test_nested_runs_expired_wait_sends_no_zero_and_fails_the_code_step(kind):
    code_gates = gates()
    for _ in range(2):
        await code_gates.tenant.enter(TENANT, 2)
    raw = await nested(kind, code_gates, sandbox_queue_wait_s=0.05)
    assert {e["position"] for e in queued_in(raw)} == {1}
    end = json.loads([line for line in raw.splitlines() if line.startswith("data: {")][-1][6:])
    code = end["metadata"]["steps"][0]["steps"][0]                       # iç koşunun adımı ana adımın altında
    assert (code["tool"], code["ok"], code["error"]) == ("run_code", False, "failed")


@pytest.mark.parametrize("caller", [PORTAL_USER, EMBED], ids=["portal", "embed"])
async def test_stream_off_assistant_keeps_the_internal_stream_alive(caller):
    """Akışı kapalı asistan, portal ve gömme: sıra olayı gelir, metin ve adım gelmez, cevap sonda tek parça."""
    code_gates = gates()
    await full_then_freed(code_gates)
    raw = await quiet_stream(caller, code_gates, "agent")
    parts = [p for p in raw.split("\n\n") if p]
    assert [p for p in parts if p.startswith(":")] and {p for p in parts if p.startswith(":")} == {": bekliyor"}
    events = [p.split("\n")[0][7:] for p in parts if p.startswith("event: ")]
    assert events == ["metadata", "custom", "custom", "values", "end"]
    assert "ARAMETIN" not in raw and "run_code" not in raw.split("event: values")[0]
    final = json.loads(raw.split("event: values\ndata: ")[1].split("\n\n")[0])
    assert final["messages"][0]["content"].strip() == "Sonuç 42."


@pytest.mark.parametrize("caller, protocol", [(CALLER, "openai"), (CALLER, "agent"), (PORTAL_USER, "openai")])
async def test_stream_off_assistant_is_unchanged_for_other_callers(caller, protocol):
    raw = await quiet_stream(caller, gates(), protocol)
    assert ": bekliyor" not in raw and "queued" not in raw and "ARAMETIN" not in raw


async def test_platform_switch_off_stays_a_single_answer():
    raw = await quiet_stream(PORTAL_USER, gates(), "agent", streaming=False)
    assert ": bekliyor" not in raw and raw.count("event: ") == 3


async def quiet_stream(caller, code_gates, protocol, **kw):
    said = {**run_code(), "content": "ARAMETIN yazıyorum."}
    definition = Definition("medium", "Hesapla.", (), 0.1, code_exec=True, stream=False)
    runner = AgentRunner(ScriptedModel(said, answer("Sonuç 42.")), code_limits(), Search(), Library(),
                         ConcurrencyGate(), Store(StoredAssistant("veri", "Veri", definition, ())),
                         model_context=lambda role: 16384, sandbox=code_sandbox(), files=FakeFiles(),
                         code_gates=code_gates, **kw)
    out = await runner.handle(caller, body(model="assistant:veri", stream=True), protocol=protocol)
    return b"".join([c async for c in out.chunks]).decode()


async def test_each_share_is_cut_on_its_own(monkeypatch):
    """Teslim notu 3: yavaş açılış komutun payını yemez; ikisi ayrı ayrı kesilir."""
    monkeypatch.setattr(code_session, "OPEN_S", 0.3)
    monkeypatch.setattr(code_tools, "COMMAND_MAX_S", 0.15)
    sandbox = code_sandbox()
    opened, executed = sandbox.open, sandbox.exec

    async def slow_open(*args, **kw):
        await asyncio.sleep(0.2)                         # komut payından uzun, açılış payından kısa
        return await opened(*args, **kw)

    async def slow_exec(tenant_id, session_id, argv, timeout_s=None):
        await asyncio.sleep(0.1 if argv[0] == "python" else 0)
        return await executed(tenant_id, session_id, argv, timeout_s)
    sandbox.open, sandbox.exec = slow_open, slow_exec
    out = await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, FakeFiles(),
                            code_gates=gates()).handle(PORTAL_USER, ask())
    assert out.body["metadata"]["steps"][0]["ok"] is True


async def test_a_long_wait_never_shows_as_a_tool_timeout():
    """Kod aracının süresi bekleme + açılış + komut; genel araç süresi (burada 30 sn) sırayı kesmez."""
    from modules.harness.services.toolbox import Toolbox

    async def inputs():
        return {}
    from modules.harness.services.code_tools import CodeTools
    tools = CodeTools(code_sandbox(), TENANT, {}, 2, inputs, 60, queue=queue(gates(), wait_s=120), output_chars=100)
    box = Toolbox(replace(CALLER), (), (), None, None, code=tools, document_chars=10)
    assert box.timeout_for("run_code", 30) >= 240 and box.timeout_for("search_documents", 30) == 30
    await code_session.drain(0)


async def test_runs_api_stream_never_shows_the_queue():
    """Dış sözleşme: `/v1/runs` akışında sıra olayı çıkmaz, olay düzeni aynı."""
    from tests.modules.harness.test_runs import service

    code_gates = gates()
    await full_then_freed(code_gates)
    out = await service(code_runner(ScriptedModel(run_code(), answer("Sonuç 42.")), code_sandbox(), FakeFiles(),
                                    code_gates=code_gates).handle).start(
        CALLER, {"model": "assistant:veri", "input": "hesapla", "stream": True})
    raw = b"".join([c async for c in out.chunks]).decode()
    names = [line[7:] for line in raw.splitlines() if line.startswith("event: ")]
    assert "position" not in raw and code_gates.tenant._waiting[TENANT] == []
    assert names == ["run.created", "run.step", *["run.delta"] * (len(names) - 3), "run.completed"]


async def test_drain_waits_for_open_close_jobs_and_gives_up_after_its_time():
    started, go = asyncio.Event(), asyncio.Event()

    async def job():
        started.set()
        await go.wait()
    task = code_session._detached(job())
    await started.wait()
    await code_session.drain(0.01)
    assert not task.done()
    go.set()
    await code_session.drain(1)
    assert task.done()
