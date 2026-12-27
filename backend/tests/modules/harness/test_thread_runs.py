"""Thread'de koşu (H20 adım 8a, Agent Protocol): geçmiş checkpoint'te, durum ve geçmiş checkpointer'dan, onayda
`command.resume`, `multitask_strategy` (reject / enqueue), arka plan (DBOS işi, bölüm = thread), akış, liste, sil."""
import asyncio
import json
import uuid
from dataclasses import replace

import anyio
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.errors import AppError
from modules.harness.services.run_service import RunService
from modules.harness.services.thread_runs import ThreadRunService
from modules.harness.services.thread_service import ThreadService
from tests.agent_service.fakes import FakeTenantLimits, checkpoints_of
from tests.contracts.conversations.fakes import FakeThreads
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import API, ARGS, WRITE_DEF, Client, Pending, runner
from tests.modules.harness.test_runs import CRYPTO, Limits, Store, authenticate, generated_files

APPROVE_DEF = replace(WRITE_DEF, api_write="approve")
ASSISTANT = "assistant:jira-asistani"


def ask(text, **extra):
    return {"assistant_id": ASSISTANT, "input": {"messages": [{"role": "user", "content": text}]}, **extra}


class World:
    def __init__(self, model, definition=WRITE_DEF):
        self.saver, self.store, self.client, self.pending = InMemorySaver(), Store(), Client(), Pending()
        self.threads = FakeThreads()
        self.model, self.definition = model, definition

    def handle(self, caller, body, **kw):
        return runner(self.model, self.definition, self.client, self.pending, self.saver).handle(caller, body, **kw)

    def service(self):
        threads = ThreadService(self.threads, FakeTenantLimits(), self.store, checkpoints_of(self.saver))
        runs = RunService(self.store, self.handle, Limits(), generated_files(), CRYPTO, None, authenticate)
        return ThreadRunService(threads, self.store, runs, self.handle, Limits()), threads

    async def thread(self):
        from modules.harness.domain.run import key_ref
        return str((await self.threads.create(API.tenant_id, key_ref(API.key), {})).id)


async def test_second_run_sees_history_and_state_comes_from_checkpoint():
    world = World(ScriptedModel(answer("İlk cevap."), answer("İkinci cevap.")))
    runs, threads = world.service()
    tid = await world.thread()
    first = await runs.wait(API, tid, ask("Birinci soru"))
    assert [m["type"] for m in first["messages"]] == ["human", "ai"]
    second = await runs.wait(API, tid, ask("İkinci soru"))
    seen = [m["content"] for m in world.model.calls[-1][1]["messages"] if m["role"] in ("user", "assistant")]
    assert seen == ["Birinci soru", "İlk cevap.", "İkinci soru"]                      # geçmiş checkpoint'ten
    assert [m["content"] for m in second["messages"]] == ["Birinci soru", "İlk cevap.", "İkinci soru",
                                                          "İkinci cevap."]
    assert all("artifact" not in m and "usage_metadata" not in m for m in second["messages"])
    thread = await threads.get(API, tid)
    assert thread["status"] == "idle" and len(thread["values"]["messages"]) == 4
    history = await threads.history(API, tid, {"limit": 3})
    assert len(history) == 3 and history[0]["checkpoint"]["checkpoint_id"]
    older = await threads.history(API, tid, {"limit": 100, "before": history[0]["checkpoint"]})
    assert older[0]["checkpoint"] == history[0]["parent_checkpoint"]
    listed = await runs.list(API, tid, 10, 0, None)
    assert [r["status"] for r in listed] == ["success", "success"] and listed[0]["thread_id"] == tid


async def test_approval_stops_thread_and_resume_continues_once():
    world = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("SCRUM-12 açıldı.")), APPROVE_DEF)
    runs, threads = world.service()
    tid = await world.thread()
    stopped = await runs.wait(API, tid, ask("SCRUM'a kayıt aç"))
    (interrupt,) = stopped["__interrupt__"]
    assert interrupt["value"]["tool"] == "createJiraIssue" and interrupt["value"]["arguments"] == ARGS
    assert (await threads.get(API, tid))["status"] == "interrupted" and world.client.calls == []
    with pytest.raises(AppError) as e:
        await runs.wait(API, tid, ask("Başka bir şey"))
    assert e.value.code == "thread_interrupted"
    done = await runs.wait(API, tid, {"assistant_id": ASSISTANT, "command": {"resume": "approve"}})
    assert done["messages"][-1]["content"] == "SCRUM-12 açıldı." and len(world.client.calls) == 1
    assert "__interrupt__" not in done and (await threads.get(API, tid))["status"] == "idle"
    with pytest.raises(AppError) as again:
        await runs.wait(API, tid, {"assistant_id": ASSISTANT, "command": {"resume": {"decision": "approve"}}})
    assert again.value.code == "thread_not_interrupted"
    assert [r["status"] for r in await runs.list(API, tid, 10, 0, None)] == ["success", "interrupted"]


async def test_thread_resume_with_respond_note_does_not_run():
    """OT O4: Agent Protocol `command.resume = {decision: respond, message}` — işlem yapılmaz, not modele döner."""
    world = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Notu aldım.")), APPROVE_DEF)
    runs, _ = world.service()
    tid = await world.thread()
    await runs.wait(API, tid, ask("SCRUM'a kayıt aç"))
    done = await runs.wait(API, tid, {"assistant_id": ASSISTANT, "command": {
        "resume": {"decision": "respond", "message": "Önce özeti kısalt"}}})
    assert world.client.calls == [] and done["messages"][-1]["content"] == "Notu aldım."


async def test_busy_thread_rejects_or_enqueues_behind_the_running_one():
    gate = asyncio.Event()
    world = World(ScriptedModel(answer("Bir."), answer("İki.")))
    slow = world.handle

    async def held(caller, body, **kw):
        await gate.wait()
        return await slow(caller, body, **kw)
    world.handle = held
    runs, _ = world.service()
    tid = await world.thread()
    first = asyncio.create_task(runs.wait(API, tid, ask("Bir")))
    await asyncio.sleep(0)
    with pytest.raises(AppError) as e:
        await runs.wait(API, tid, ask("İki"))
    assert e.value.code == "thread_busy"
    queued = await runs.background(API, tid, ask("İki", multitask_strategy="enqueue"))
    assert queued["status"] == "pending"
    rid = uuid.UUID(queued["run_id"])
    (job,) = world.store.jobs
    assert job.partition == tid                                                          # bölüm = thread
    svc = RunService(world.store, world.handle, Limits(), generated_files(), CRYPTO, None, authenticate)
    assert await svc.execute_queued(API.tenant_id, rid) == "busy"                        # önceki koşu sürüyor
    gate.set()
    await first
    assert await svc.execute_queued(API.tenant_id, rid) == "completed"
    assert (await runs.join(API, tid, rid))["messages"][-1]["content"] == "İki."
    assert (await runs.get(API, tid, rid))["status"] == "success"


async def test_enqueued_wait_joins_the_background_run():
    gate = asyncio.Event()
    world = World(ScriptedModel(answer("Bir."), answer("İki.")))
    slow = world.handle

    async def held(caller, body, **kw):
        await gate.wait()
        return await slow(caller, body, **kw)
    world.handle = held
    runs, _ = world.service()
    tid = await world.thread()
    first = asyncio.create_task(runs.wait(API, tid, ask("Bir")))
    await asyncio.sleep(0)
    joined = asyncio.create_task(runs.wait(API, tid, ask("İki", multitask_strategy="enqueue")))
    await asyncio.sleep(0.05)
    rid = next(r.id for r in world.store.rows.values() if r.durable)
    gate.set()
    await first
    svc = RunService(world.store, world.handle, Limits(), generated_files(), CRYPTO, None, authenticate)
    assert await svc.execute_queued(API.tenant_id, rid) == "completed"
    assert (await joined)["messages"][-1]["content"] == "İki."


async def test_stream_events_carry_run_and_thread_ids_and_final_state():
    world = World(ScriptedModel(answer("Merhaba.")))
    runs, _ = world.service()
    tid = await world.thread()
    raw = b"".join([c async for c in await runs.stream(API, tid, ask("Selam"))]).decode()
    events = [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in raw.strip().split("\n\n")]
    names = [n for n, _ in events]
    assert names[0] == "metadata" and names[-1] == "end" and "values" in names
    meta = events[0][1]
    assert meta["thread_id"] == tid and (await runs.get(API, tid, uuid.UUID(meta["run_id"])))["status"] == "success"
    values = dict(events)["values"]
    assert [m["type"] for m in values["messages"]] == ["human", "ai"]


async def test_background_limit_owner_only_and_delete():
    world = World(ScriptedModel(answer("Tamam.")))
    runs, _ = world.service()
    tid = await world.thread()
    for _ in range(10):
        await runs.background(API, tid, ask("x", multitask_strategy="enqueue"))
    with pytest.raises(AppError) as e:
        await runs.background(API, tid, ask("x"))
    assert e.value.code == "background_run_limit"
    rid = next(iter(world.store.rows))
    with pytest.raises(AppError) as active:
        await runs.delete(API, tid, rid)
    assert active.value.code == "run_active"
    assert (await runs.cancel(API, tid, rid))["status"] == "interrupted"
    await runs.delete(API, tid, rid)
    other = replace(API, key="sk-baska")
    for call in (runs.get(other, tid, rid), runs.wait(other, tid, ask("x"))):
        with pytest.raises(AppError) as missing:
            await call
        assert missing.value.code == "not_found"                                       # başkasının thread'i yok


@pytest.mark.parametrize("payload, code", [
    ({"assistant_id": "strong", "input": {"messages": [{"role": "user", "content": "x"}]}}, "assistant_not_found"),
    ({"assistant_id": ASSISTANT, "input": {"messages": []}}, "validation_error"),
    ({"assistant_id": ASSISTANT, "input": {"messages": [{"role": "user", "content": "x"}]},
      "command": {"resume": "approve"}}, "validation_error"),
    ({"assistant_id": ASSISTANT, "command": {"resume": "belki"}}, "validation_error"),
    (ask("x", multitask_strategy="rollback"), "validation_error"),
    (ask("x", webhook="https://ornek.test/h"), "webhook_not_registered"),         # kayıtlı değil
    ({"assistant_id": ASSISTANT, "input": {"messages": [{"role": "user", "content": [            # GR K5: yalnızca metin
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo="}}]}]}}, "validation_error"),
])
async def test_invalid_run_requests(payload, code):
    world = World(ScriptedModel())
    runs, _ = world.service()
    with pytest.raises(AppError) as e:
        await runs.wait(API, await world.thread(), payload)
    assert e.value.code == code


async def test_thread_status_filter_uses_runs():
    world = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS)), APPROVE_DEF)
    runs, threads = world.service()
    waiting, idle = await world.thread(), await world.thread()
    await runs.wait(API, waiting, ask("kayıt aç"))
    assert [t["thread_id"] for t in await threads.search(API, {"status": "interrupted"})] == [waiting]
    assert [t["thread_id"] for t in await threads.search(API, {"status": "idle"})] == [idle]
    assert await threads.count(API, {"status": "interrupted"}) == 1 and await threads.count(API, {}) == 2


async def test_prefetch_messages_accumulate_with_valid_tool_pairs(monkeypatch):
    """Ön aramanın yapay çağrısı her koşuda tekil kimlikle: thread'de birikir, öncekini ezmez; her araç sonucu
    kendinden önceki çağrıya bağlı (katı modeller eşleşmeyen araç sonucunu reddeder)."""
    from modules.harness.domain import assistant as assistants
    from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate

    from .test_agent_runner import Library, Search
    from .test_agent_runner import Limits as RunnerLimits
    from .test_agent_runner import Store as Assistants
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", assistants.DOCUMENT_ASSISTANT)
    world = World(ScriptedModel(answer("On dört gün [1]."), answer("Üç gün [1].")))
    model = world.model

    def handle(caller, body, **kw):
        return AgentRunner(model, RunnerLimits(), Search(), Library(), ConcurrencyGate(), Assistants(),
                           checkpoints=checkpoints_of(world.saver), model_context=lambda role: 16384).handle(caller, body, **kw)
    world.handle = handle
    runs, threads = world.service()
    tid = await world.thread()
    for q in ("Yıllık izin kaç gün?", "Mazeret izni?"):
        await runs.wait(API, tid, {"assistant_id": "assistant:document-assistant",
                                   "input": {"messages": [{"role": "user", "content": q}]}})
    messages = (await threads.state(API, tid))["values"]["messages"]
    assert [m["type"] for m in messages] == ["human", "ai", "tool", "ai"] * 2
    called: set[str] = set()
    for m in messages:
        called |= {c["id"] for c in m.get("tool_calls") or []}
        if m["type"] == "tool":
            assert m["tool_call_id"] in called
    assert len(called) == 2


def _parse(raw: bytes) -> list[tuple[str, object]]:
    return [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in raw.decode().strip().split("\n\n")]


async def test_reconnect_streams_steps_then_final_state_without_text_chunks():
    """K7a: bağlanan istemci checkpoint'e giren adımları (koşu sürerken yenileri), son durumu ve `end`'i alır."""
    world = World(ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}), answer("Bulundu.")))
    runs, _ = world.service()
    tid = await world.thread()
    queued = await runs.background(API, tid, ask("Ara"))
    rid = uuid.UUID(queued["run_id"])
    follow = asyncio.create_task(_collect(await runs.reconnect(API, tid, rid)))      # koşu başlamadan bağlandı
    await asyncio.sleep(0)
    svc = RunService(world.store, world.handle, Limits(), generated_files(), CRYPTO, None, authenticate)
    assert await svc.execute_queued(API.tenant_id, rid) == "completed"
    live = _parse(await follow)
    names = [n for n, _ in live]
    assert names[0] == "metadata" and names[-2:] == ["values", "end"] and "messages" not in names
    steps = [d for n, d in live if n == "custom"]
    assert [s["tool"] for s in steps] == ["mcp:Atlassian Cloud/searchJiraIssuesUsingJql"] and steps[0]["ok"] is True
    assert dict(live)["values"]["messages"][-1]["content"] == "Bulundu."
    again = _parse(await _collect(await runs.reconnect(API, tid, rid)))                # bittikten sonra
    assert [n for n, _ in again] == ["metadata", "custom", "values", "end"]


async def _collect(chunks) -> bytes:
    return b"".join([c async for c in chunks])


async def test_run_touches_thread_and_delete_publishes_event():
    """Koşu thread'in son etkinliğini günceller (konuşma saklaması kullanılan thread'i silmesin); silme olayı (8c)."""
    from modules.harness.domain.run import key_ref
    world = World(ScriptedModel(answer("Tamam.")))
    runs, threads = world.service()
    tid = await world.thread()
    before = (await world.threads.get(API.tenant_id, key_ref(API.key), uuid.UUID(tid))).updated_at
    await runs.wait(API, tid, ask("x"))
    assert (await world.threads.get(API.tenant_id, key_ref(API.key), uuid.UUID(tid))).updated_at > before
    await threads.delete(API, tid)
    assert [e.thread_id for e in world.threads.events] == [uuid.UUID(tid)]


def test_thread_event_subscriptions_match_across_publishers():
    """Yayımcı iki süreç (agent-service, ingest-worker) aynı aboneyi bilir (servisler birbirini import etmez)."""
    from apps.ingest_worker.ports import THREAD_EVENT_SUBSCRIPTIONS as INGEST
    from modules.harness.ports import THREAD_EVENT_SUBSCRIPTIONS as AGENT
    assert AGENT == INGEST


class Hooks:
    """Kurumun webhook kayıtları: yalnızca etkin ve kayıtlı adres eşleşir."""

    def __init__(self, registered):
        self.registered = registered

    async def active_by_url(self, tenant_id, url):
        return self.registered.get(url)


async def test_run_webhook_must_be_registered_and_receives_the_runs_events():
    world = World(ScriptedModel(answer("Tamam.")))
    hook = uuid.uuid4()
    notified = []

    async def notify(tenant_id, run, run_webhook=None):
        notified.append((run["status"], run_webhook))
    threads = ThreadService(world.threads, FakeTenantLimits(), world.store, checkpoints_of(world.saver))
    runs = ThreadRunService(threads, world.store,
                            RunService(world.store, world.handle, Limits(), generated_files(), CRYPTO, notify, authenticate),
                            world.handle, Limits(), Hooks({"https://uygulama.test/hisar": hook}))
    tid = await world.thread()
    with pytest.raises(AppError) as e:
        await runs.wait(API, tid, ask("x", webhook="https://baska.test/h"))
    assert e.value.code == "webhook_not_registered" and notified == []
    await runs.wait(API, tid, ask("x", webhook="https://uygulama.test/hisar"))
    assert notified == [("completed", hook)]


async def test_end_user_goes_to_run_record_and_litellm_with_tenant_prefix():
    world = World(ScriptedModel(answer("Bir."), answer("İki.")))
    runs, _ = world.service()
    tid = await world.thread()
    await runs.wait(API, tid, ask("x", metadata={"user_id": "musteri-42"}))
    assert world.model.calls[-1][1]["user"] == f"t:{API.tenant_id}:musteri-42"
    with pytest.raises(AppError) as e:
        await runs.wait(API, tid, ask("x", metadata={"user_id": "ali@ornek.com"}))     # biçim dışı: 422
    assert e.value.code == "validation_error"
    await runs.wait(API, tid, ask("y"))
    assert "user" not in world.model.calls[-1][1]


async def _approved_then(world, decision, follow_up="Oluştu mu?"):
    runs, threads = world.service()
    tid = await world.thread()
    await runs.wait(API, tid, ask("SCRUM'a kayıt aç"))
    await runs.wait(API, tid, {"assistant_id": ASSISTANT, "command": {"resume": decision}})
    return tid, threads, await runs.wait(API, tid, ask(follow_up))


async def test_follow_up_after_executed_write_is_kept_and_marker_stays_out_of_dumps():
    """YI K5: aynı thread'in önceki turunda yürütülmüş yazma varsa takip özeti iddia sayılmaz. K7: işaret
    checkpoint'te kalır, `/threads/{id}/state` ve `/history` dökümünde yok; öteki alanlar bugünkü gibi."""
    from langchain_core.messages import ToolMessage

    from modules.harness.services.answer_checks import EXECUTED_WRITE, PLAN_NOTICE
    from modules.harness.services.thread_service import message_out

    world = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("SCRUM-12 açıldı."),
                                answer("Evet, talebiniz oluşturuldu.")), APPROVE_DEF)
    tid, threads, second = await _approved_then(world, "approve")
    assert second["messages"][-1]["content"] == "Evet, talebiniz oluşturuldu." and len(world.model.calls) == 3
    saved = (await world.saver.aget_tuple({"configurable": {"thread_id": tid}})).checkpoint["channel_values"]
    (inner,) = [m for m in saved["messages"] if isinstance(m, ToolMessage)]
    assert inner.additional_kwargs == {EXECUTED_WRITE: True}
    state, history = await threads.get(API, tid), await threads.history(API, tid, {"limit": 20})
    dumps = [second["messages"], state["values"]["messages"], *(h["values"]["messages"] for h in history)]
    tools = [m for messages in dumps for m in messages if m["type"] == "tool"]
    assert tools and all(m["additional_kwargs"] == {} for m in tools)
    plain = message_out(ToolMessage(content="x", tool_call_id="c1", name="n"))
    assert all(set(m) == set(plain) for m in tools)
    noted = ToolMessage(content="x", tool_call_id="c1", name="n", additional_kwargs={PLAN_NOTICE: "Not"})
    assert message_out(noted)["additional_kwargs"] == {}


@pytest.mark.parametrize("decision, client", [("reject", None), ("approve", "failing")])
async def test_follow_up_after_unexecuted_write_is_replaced(decision, client):
    """YI K5: önceki turda ret ya da hatayla dönen yazma işaretsiz (yürütülmemiş): takip turundaki "talebiniz
    oluşturuldu" dürüst metinle değişir."""
    from langchain_core.messages import ToolMessage

    from modules.harness.services.answer_checks import EXECUTED_WRITE, WRITE_NOT_DONE
    from tests.modules.harness.test_mcp_write import FailingClient

    world = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Kayıt açılmadı."),
                                answer("Evet, talebiniz oluşturuldu.")), APPROVE_DEF)
    if client:
        world.client = FailingClient()
    tid, _, second = await _approved_then(world, decision)
    assert second["messages"][-1]["content"] == WRITE_NOT_DONE
    saved = (await world.saver.aget_tuple({"configurable": {"thread_id": tid}})).checkpoint["channel_values"]
    assert not any(EXECUTED_WRITE in m.additional_kwargs for m in saved["messages"] if isinstance(m, ToolMessage))


async def test_dropped_stream_is_recorded_as_interrupted_with_its_steps():
    """CY2 Y5, A4: akış ortasında istemci kopar (anyio iptali) → koşu `interrupted`, yapılmış adım kayıtta."""
    from modules.harness.domain.chat import Stream
    from modules.harness.domain.run_stream import AgentProtocolParts
    world, parts = World(ScriptedModel()), AgentProtocolParts()
    async with anyio.create_task_group() as group:
        async def chunks():
            yield parts.step({"type": "step", "tool": "mcp:Jira/createJiraIssue", "ok": True, "arguments": ARGS})
            group.cancel_scope.cancel()
            await asyncio.sleep(3600)

        async def handle(caller, body, **kw):
            return Stream(chunks())
        world.handle = handle
        runs, _ = world.service()
        tid = await world.thread()

        async def read():
            async for _ in await runs.stream(API, tid, ask("Aç")):
                pass
        group.start_soon(read)
    (run,) = world.store.rows.values()
    assert (run.status, run.error_code) == ("failed", "interrupted")
    assert run.output["steps"] == [{"tool": "mcp:Jira/createJiraIssue", "ok": True, "arguments": ARGS}]


async def test_streamed_thread_run_that_fails_before_its_first_event_keeps_steps_and_details():
    """CY2 A4, Y7: akışı kapalı asistanın hatası ilk olaydan önce yükselir; `error` olayı yazmanın yapıldığını
    söyler (`details`), kayıtta adım durur."""
    definition = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",), stream=False)
    world = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("")), definition)
    runs, _ = world.service()
    events = _parse(await _collect(await runs.stream(API, await world.thread(), ask("Aç"))))
    assert [name for name, _ in events] == ["error", "end"]
    assert events[0][1]["error"] == "empty_answer" and events[0][1]["message"]
    assert events[0][1]["details"] == [{"field": "write", "issue": "done"}]
    (run,) = world.store.rows.values()
    assert run.status == "failed"
    assert [(s["tool"], s["ok"]) for s in run.output["steps"]] == [("mcp:Atlassian Cloud/createJiraIssue", True)]
