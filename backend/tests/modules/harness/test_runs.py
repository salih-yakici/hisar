"""Çalıştırma API'si (ADR-046): API'de yazma kipleri (kapalı / onaylı / listede otomatik), onayda durma ve aynı
anahtarla devam, akış olayları, arka plan, iptal, dosya, sohbet tamamlamadan devralma, gömmede ziyaretçi onayı."""
import asyncio
import base64
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import anyio
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.secretbox import SecretBox
from modules.harness.domain import webhook_delivery as webhook
from modules.harness.domain.chat import Stream
from modules.harness.domain.run import ACTIVE, Claimed, Run, key_ref, outcome_of, parse_request
from modules.harness.ports import CallStart, run_job
from modules.harness.services.run_service import Accepted, Done, Events, RunService
from modules.harness.services.webhook_service import WebhookDeliverer, WebhookNotifier
from tests.contracts.sandbox.fakes import FakeSandboxFiles
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import API, ARGS, PORTAL, WRITE_DEF, Client, Pending, ask, runner, tool_names

APPROVE_DEF = replace(WRITE_DEF, api_write="approve")
AUTO_DEF = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))


class Store:
    """Koşu deposu; arka plan koşusunun yürütme verisi (`exec`) ve DBOS işleri (`jobs`) — gerçeği DB testinde."""

    def __init__(self):
        self.rows: dict = {}
        self.files: dict = {}
        self.exec: dict = {}
        self.jobs: list = []
        self.keys: dict = {}                                      # koşuyla aynı işlemde yazılan Idempotency-Key

    async def create(self, tenant_id, key_ref, key_alias, model, status, input):
        now = datetime.now(UTC)
        run = Run(uuid.uuid4(), tenant_id, key_ref, key_alias, model, status, input, None, None, None, now, now)
        self.rows[run.id] = run
        return run

    async def get(self, tenant_id, run_id, key_ref):
        run = self.rows.get(run_id)
        return run if run and run.tenant_id == tenant_id and run.key_ref == key_ref else None

    async def get_task_run(self, tenant_id, run_id, task_id):
        run = self.rows.get(run_id)
        return run if run and run.tenant_id == tenant_id and run.task_id == task_id else None

    async def update(self, tenant_id, run_id, status, output=None, required_action=None, error_code=None):
        if status not in ACTIVE:
            self.exec.pop(run_id, None)                          # kuyruktan çıkınca yürütme verisi boşalır
        run = self.rows[run_id]
        run = replace(run, status=status, output=output if output is not None else run.output,
                      required_action=required_action, error_code=error_code, updated_at=datetime.now(UTC),
                      durable=run_id in self.exec)
        self.rows[run_id] = run
        return run

    async def enqueue(self, tenant_id, run_id, key_ref, key_alias, model, input, key_sealed, files, *, limit,
                      thread_id=None, command=None, channel="api", task_id=None, reservation=None):
        key = (tenant_id, reservation.scope, reservation.key) if reservation else None
        if key in self.keys:
            request_hash, first = self.keys[key]
            if request_hash != reservation.request_hash:
                raise AppError("idempotency_key_reused", 422, "x")
            return self.rows[first]
        self.enqueued = getattr(self, "enqueued", []) + [(run_id, channel, task_id)]
        if sum(1 for r in self.rows.values() if r.durable and r.status in ACTIVE) >= limit:
            return None
        now = datetime.now(UTC)
        run = Run(run_id, tenant_id, key_ref, key_alias, model, "queued", input, None, None, None, now, now, True,
                  thread_id, task_id)
        self.rows[run_id], self.exec[run_id] = run, {"key": key_sealed, "files": files, "command": command}
        self.jobs.append(run_job(tenant_id, run_id, thread_id=thread_id))
        if key:
            self.keys[key] = (reservation.request_hash, run_id)
        return run

    async def requeue(self, tenant_id, run_id, action_id, key_ref, key_sealed, command):
        run = self.rows[run_id]
        if run.status != "requires_action" or run.required_action["action"]["id"] != str(action_id):
            return None
        self.exec[run_id] = {"key": key_sealed, "files": {}, "command": command}
        self.rows[run_id] = run = replace(run, status="queued", durable=True, key_ref=key_ref)
        self.jobs.append(run_job(tenant_id, run_id, str(action_id)))
        return run

    async def file(self, tenant_id, run_id, file_id):
        return self.files.get((run_id, file_id))

    async def claim(self, tenant_id, run_id):
        run, ex = self.rows.get(run_id), self.exec.get(run_id)
        if run is None or ex is None or run.tenant_id != tenant_id or run.status not in ACTIVE:
            return None
        if run.thread_id and any(r.thread_id == run.thread_id and r.status == "running" and r.id != run_id
                                 for r in self.rows.values()):
            return "busy"                                         # runs_thread_running
        recovered = run.status == "running"
        self.rows[run_id] = run = replace(run, status="running")
        return Claimed(run, ex["key"], ex["files"], ex["command"], recovered)

    async def start_thread_run(self, tenant_id, run_id, thread_id, key_ref, key_alias, model, input):
        if any(r.thread_id == thread_id and r.status in ACTIVE for r in self.rows.values()):
            return None
        now = datetime.now(UTC)
        run = Run(run_id, tenant_id, key_ref, key_alias, model, "running", input, None, None, None, now, now, False,
                  thread_id)
        self.rows[run_id] = run
        return run

    def _of(self, thread_id):
        """Thread'in koşuları, yeniden eskiye (ekleme sırası; aynı mikrosaniyede açılanlar da sıralı)."""
        return [r for r in reversed(self.rows.values()) if r.thread_id == thread_id]

    async def thread_runs(self, tenant_id, thread_id, key_ref, limit, offset, status=None):
        from modules.harness.domain.thread_run import AP_STATUS
        runs = [r for r in self._of(thread_id) if r.key_ref == key_ref and status in (None, AP_STATUS[r.status])]
        return runs[offset:offset + limit]

    async def last_thread_run(self, tenant_id, thread_id):
        return next(iter(self._of(thread_id)), None)

    async def thread_activity(self, tenant_id, thread_ids=None):
        out = {}
        for th in {r.thread_id for r in self.rows.values() if r.thread_id}:
            runs = self._of(th)
            state = "busy" if any(r.status in ACTIVE for r in runs) else {
                "requires_action": "interrupted", "failed": "error"}.get(runs[0].status, "idle")
            if state != "idle" and (thread_ids is None or th in thread_ids):
                out[th] = state
        return out

    async def delete_run(self, tenant_id, run_id, key_ref):
        run = self.rows.get(run_id)
        if run is None or run.key_ref != key_ref:
            return None
        if run.status in ACTIVE:
            return False
        del self.rows[run_id]
        return True

    async def find(self, tenant_id, run_id):
        run = self.rows.get(run_id)
        return run if run and run.tenant_id == tenant_id else None

    async def status(self, tenant_id, run_id):
        run = self.rows.get(run_id)
        return run.status if run else None


class Limits:
    async def get(self, tenant_id, limit):
        return {"agent_tool_calls_per_run": 0, "agent_calls_per_tool": 0, "api_run_files_max": 2, "api_run_file_max_bytes": 100, "agent_empty_retries": 0,
                "agent_fallback_enabled": 0, "context_summary_trigger_pct": 70, "context_summary_keep_pct": 40,
                "context_summary_tokens": 1500}.get(str(limit), 10)


def generated_files():
    """Sandbox sözleşmesinin sahtesi (tests/contracts/sandbox/fakes/), üretilen dosya hazır."""
    files = FakeSandboxFiles()
    files.generated["generated/x"] = b"XLSX"
    return files


BOX = SecretBox("s" * 40)
CRYPTO = LocalCrypto(BOX)          # servisler asenkron Crypto portunu alır (SG F1.7)


async def authenticate(key):
    """İşçide anahtarın yeniden doğrulanması (LiteLLM + kiracı bağı); iptal edilen anahtar geçmez."""
    if key != API.key:
        raise AppError("invalid_api_key", 401, "x")
    return API


def service(handle, store=None, box=CRYPTO, notify=None):
    return RunService(store or Store(), handle, Limits(), generated_files(), box, notify, authenticate)


# --- saf alan ---------------------------------------------------------------------------------------------------
def test_parse_request_accepts_string_or_messages_and_checks_files():
    r = parse_request({"model": "assistant:jira", "input": "merhaba"}, 2, 100)
    assert r.messages == [{"role": "user", "content": "merhaba"}] and not r.stream and not r.background
    r = parse_request({"model": "assistant:jira@v2", "input": [{"role": "user", "content": "x"}], "stream": True,
                       "attachments": [{"name": "a.csv", "content_b64": base64.b64encode(b"a,b").decode()}]}, 2, 100)
    assert r.stream and r.files == {"a.csv": b"a,b"}
    for bad in ({"model": "hisar-x", "input": "x"}, {"model": "assistant:a", "input": []},
                {"model": "assistant:a", "input": [{"role": "assistant", "content": "x"}]},
                {"model": "assistant:a", "input": "x", "attachments": [{"name": "a", "content_b64": "%%%"}]}):
        with pytest.raises(AppError):
            parse_request(bad, 2, 100)
    with pytest.raises(AppError) as big:
        parse_request({"model": "assistant:a", "input": "x",
                       "attachments": [{"name": "a", "content_b64": base64.b64encode(b"x" * 200).decode()}]}, 2, 100)
    assert big.value.code == "payload_too_large"


def test_outcome_of_maps_pending_action_to_requires_action():
    status, output, required = outcome_of({"pending_action": {"id": "a1", "tool": "t"}, "steps": [1]}, "Onay gerek")
    assert status == "requires_action" and required == {"type": "approve_tool_call", "action": {"id": "a1", "tool": "t"}}
    assert output["text"] == "Onay gerek" and output["steps"] == [1]
    assert outcome_of({}, "Tamam")[0] == "completed"


# --- API'de yazma kipleri (gerçek ajan döngüsü) ------------------------------------------------------------------
async def test_api_write_off_by_default_hides_write_tools():
    model = ScriptedModel(answer("Yapamam."))
    await runner(model).handle(API, ask())
    assert "jira__createJiraIssue" not in tool_names(model)


async def test_api_approve_stops_and_only_same_key_continues():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("SCRUM-12 açıldı."))
    client, pending = Client(), Pending()
    svc = service(lambda caller, body, **kw: runner(model, APPROVE_DEF, client, pending).handle(caller, body, **kw))
    done = await svc.start(API, {"model": "assistant:jira-asistani", "input": "SCRUM'a kayıt aç"})
    assert isinstance(done, Done) and done.run["status"] == "requires_action" and client.calls == []
    action = done.run["required_action"]["action"]
    assert action["tool"] == "createJiraIssue" and action["arguments"] == ARGS
    (row,) = pending.rows.values()
    assert row[0] == "api:" + key_ref(API.key)                                  # onaylayan: bu anahtar
    run_id = uuid.UUID(done.run["id"])
    other = replace(API, key="sk-baska")
    with pytest.raises(AppError) as exc:
        await svc.act(other, run_id, uuid.UUID(action["id"]), {"decision": "approve"})
    assert exc.value.code == "run_not_found"                                    # başka anahtar göremez bile
    resumed = await svc.act(API, run_id, uuid.UUID(action["id"]), {"decision": "approve"})
    assert resumed.run["status"] == "completed" and resumed.run["output"]["text"] == "SCRUM-12 açıldı."
    assert client.calls and client.calls[0][2] == ARGS                          # onaydan sonra bir kez çalıştı
    with pytest.raises(AppError) as again:
        await svc.act(API, run_id, uuid.UUID(action["id"]), {"decision": "approve"})
    assert again.value.code == "run_not_waiting"


async def test_api_auto_tool_runs_without_approval_and_is_recorded():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Açıldı."))
    client, pending = Client(), Pending()
    recorded = []

    async def record_auto(tenant_id, approver, assistant_slug, connection_slug, tool, **key):
        recorded.append((approver, tool))
        return CallStart.GRANTED
    pending.record_auto = record_auto
    out = await runner(model, AUTO_DEF, client, pending).handle(API, ask())
    assert client.calls and "pending_action" not in out.body["metadata"]
    assert recorded == [("api:" + key_ref(API.key), "createJiraIssue")]


async def test_stream_events_and_requires_action():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    svc = service(lambda caller, body, **kw: runner(model, APPROVE_DEF).handle(caller, body, **kw))
    out = await svc.start(API, {"model": "assistant:jira-asistani", "input": "kayıt aç", "stream": True})
    assert isinstance(out, Events)
    raw = b"".join([c async for c in out.chunks]).decode()
    names = [line[7:] for line in raw.splitlines() if line.startswith("event: ")]
    assert names[0] == "run.created" and names[-1] == "run.requires_action" and "run.step" in names


async def test_background_run_is_queued_with_sealed_key_and_one_worker_executes():
    store, notified, seen = Store(), [], []

    async def notify(tenant_id, run, hook=None):
        notified.append(run["status"])

    async def handle(caller, body, **kw):
        seen.append((caller.key, kw.get("durable"), kw.get("recovering"), dict(kw["inline_files"])))
        return await runner(ScriptedModel(answer("Bitti."))).handle(caller, body, **kw)
    svc = service(handle, store, notify=notify)
    accepted = await svc.start(API, {"model": "assistant:jira-asistani", "input": "x", "background": True,
                                     "attachments": [{"name": "a.csv", "content_b64": base64.b64encode(b"1,2").decode()}]})
    assert isinstance(accepted, Accepted) and accepted.run["status"] == "queued"
    rid = uuid.UUID(accepted.run["id"])
    (job,) = store.jobs
    assert job.args == (str(API.tenant_id), str(rid)) and job.partition == str(rid)       # DBOS'ta yalnızca kimlik
    assert API.key not in json.dumps(store.rows[rid].input) and store.exec[rid]["key"].startswith("v1.")
    assert await svc.execute_queued(API.tenant_id, rid) == "completed"
    assert seen == [(API.key, True, False, {"a.csv": b"1,2"})]
    assert rid not in store.exec and not store.rows[rid].durable                          # anahtar ve dosya silindi
    assert await svc.execute_queued(API.tenant_id, rid) == "skipped"                      # ikinci kez yürümez
    assert notified == ["completed"] * 2        # kurtarma bildirimi tamamlar; tekilliği webhook kaynağı sağlar (CY2 K3)


async def test_worker_that_dies_before_the_notice_leaves_it_to_recovery_once():
    """CY2 K3: sonuç yazıldı, bildirimden önce işçi düştü → kurtarma bildirir; bildirimden sonra düştüyse yinelemez.
    Görev sahibinin bildirimi de aynı yoldan. İptal edilen koşu bildirilmez."""
    store, hooks, finished, tid = Store(), Hooks(), [], uuid.uuid4()
    hooks.subs |= {"run.failed": hooks.subs["run.completed"]}

    async def handle(caller, body, **kw):
        return await runner(ScriptedModel(answer("Bitti."))).handle(caller, body, **kw)

    async def dies(*_):
        raise asyncio.CancelledError

    async def task_finished(run):
        finished.append(run.status)

    async def authenticated(key):
        return replace(PORTAL, key=key, purpose="task", task_id=str(tid))

    def worker(notify, authenticate=authenticated):
        return RunService(store, handle, Limits(), generated_files(), CRYPTO, notify, authenticate, None, task_finished)
    alive, body = WebhookNotifier(hooks).run_changed, {"model": "assistant:jira-asistani", "input": "x",
                                                       "background": True}
    task = replace(PORTAL, purpose="task", task_id=str(tid))

    async def queued():
        return uuid.UUID((await worker(alive).start(task, body)).run["id"])
    rid = await queued()
    with pytest.raises(asyncio.CancelledError):
        await worker(dies).execute_queued(API.tenant_id, rid)
    assert store.rows[rid].status == "completed" and hooks.deliveries == {} and finished == []
    for _ in range(2):
        assert await worker(alive).execute_queued(API.tenant_id, rid) == "skipped"
    (sent,) = hooks.deliveries.values()
    assert sent["event"] == "run.completed" and sent["payload"]["data"]["run_id"] == str(rid)
    assert set(finished) == {"completed"}                             # e-posta işi kendi kimliğiyle tekil (notify_job)
    cancelled = await queued()
    await worker(alive).cancel(task, cancelled)
    assert await worker(alive).execute_queued(API.tenant_id, cancelled) == "skipped" and len(hooks.deliveries) == 1


async def test_failed_run_keeps_the_steps_it_has_done():
    """CY2 A4: yazma yapıldıktan sonra hata alan koşunun `output.steps`'i dolu (senkron, arka plan ve akış); metin ve
    ileti yazılmaz. Adımsız hatada çıktı yok."""
    store, body = Store(), {"model": "assistant:jira-asistani", "input": "aç"}

    def wrote(*tail):
        model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), *tail)
        return service(lambda caller, b, **kw: runner(model, AUTO_DEF).handle(caller, b, **kw), store)

    def shown(output):
        assert output["text"] == "" and output["sources"] == output["files"] == []
        return [(s["tool"], s["ok"], "type" in s) for s in output["steps"]]
    write = [("mcp:Atlassian Cloud/createJiraIssue", True, False)]
    with pytest.raises(AppError) as exc:
        await wrote(answer("")).start(API, body)
    assert exc.value.code == "empty_answer"
    (run,) = store.rows.values()
    assert run.status == "failed" and shown(run.output) == write
    svc = wrote(answer(""))
    rid = uuid.UUID((await svc.start(API, body | {"background": True})).run["id"])
    assert await svc.execute_queued(API.tenant_id, rid) == "failed"
    assert shown((await svc.get(API, rid))["output"]) == write
    out = await wrote(answer("")).start(API, body | {"stream": True})
    raw = b"".join([c async for c in out.chunks]).decode()
    failed = json.loads(raw.split("event: run.failed\ndata: ")[1].splitlines()[0])
    assert shown(failed["output"]) == write and failed["error"] == {"code": "empty_answer"}

    async def refuses(caller, b, **kw):
        raise AppError("agent_busy", 429, "x")
    with pytest.raises(AppError):
        await service(refuses, store).start(API, body)
    assert list(store.rows.values())[-1].output is None


async def test_streamed_run_that_fails_before_its_first_event_keeps_the_steps():
    """CY2 A4: akışı kapalı asistan akışlı istekte tek parça koşar, hatası ilk olaydan önce yükselir; yapılmış yazma
    `run.failed` olayında ve kayıtta yine görünür."""
    store, model = Store(), ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer(""))
    svc = service(lambda caller, b, **kw: runner(model, replace(AUTO_DEF, stream=False)).handle(caller, b, **kw), store)
    out = await svc.start(API, {"model": "assistant:jira-asistani", "input": "aç", "stream": True})
    raw = b"".join([c async for c in out.chunks]).decode()
    failed = json.loads(raw.split("event: run.failed\ndata: ")[1].splitlines()[0])
    (run,) = store.rows.values()
    assert run.status == "failed" and run.output == failed["output"] and failed["error"] == {"code": "empty_answer"}
    assert [(s["tool"], s["ok"]) for s in run.output["steps"]] == [("mcp:Atlassian Cloud/createJiraIssue", True)]


async def test_dropped_run_stream_is_recorded_as_interrupted_with_its_steps():
    """CY2 Y5: `POST /v1/runs` akışında istemci kopar (anyio iptali) → koşu `running` kalmaz: `interrupted`, adımlı."""
    store, step = Store(), {"tool": "mcp:Jira/createJiraIssue", "ok": True}
    async with anyio.create_task_group() as group:
        async def chunks():
            yield f"data: {json.dumps({'choices': [], 'hisar': {'type': 'step', **step}})}\n\n".encode()
            group.cancel_scope.cancel()
            await asyncio.sleep(3600)

        async def handle(caller, body, **kw):
            return Stream(chunks())

        async def read():
            out = await service(handle, store).start(API, {"model": "assistant:x", "input": "aç", "stream": True})
            async for _ in out.chunks:
                pass
        group.start_soon(read)
    (run,) = store.rows.values()
    assert (run.status, run.error_code, run.output["steps"]) == ("failed", "interrupted", [step])


async def test_task_run_is_queued_in_task_channel_with_task_id():
    """OT O1: görev anahtarıyla arka plan koşusu `task` kanalında, görev kimliğiyle (görev geçmişi)."""
    store = Store()

    async def handle(caller, body, **kw):
        return await runner(ScriptedModel(answer("Özet."))).handle(caller, body, **kw)
    tid = uuid.uuid4()
    task = replace(PORTAL, purpose="task", task_id=str(tid))
    accepted = await service(handle, store).start(task, {"model": "assistant:jira-asistani", "input": "Özetle",
                                                         "background": True})
    rid = uuid.UUID(accepted.run["id"])
    assert store.enqueued == [(rid, "task", tid)]
    # AM2: her koşu kendi thread'inde (görevden ve koşudan türer); önceki koşuların bağlamı taşınmaz
    assert store.rows[rid].thread_id == uuid.uuid5(tid, str(rid)) != tid


async def test_repeated_task_trigger_returns_the_first_run_even_with_a_new_key_and_a_full_tenant():
    """CY2 K1: kurtarılan tetik yeni görev anahtarıyla gelir; kapsam görevdir. API anahtarında kapsam anahtar kalır."""
    store, tid, body = Store(), str(uuid.uuid4()), {"model": "assistant:jira-asistani", "input": "x", "background": True}
    svc = RunService(store, None, Limits(), None, CRYPTO, None, None, object())
    task = replace(PORTAL, purpose="task", task_id=tid)
    first = await svc.start(task, body, "sched-task-1")
    svc._limits = type("Full", (Limits,), {"get": staticmethod(_zero)})()
    again = await svc.start(replace(task, key="sk-yeni"), body, "sched-task-1")
    assert isinstance(first, Accepted) and isinstance(again, Done) and again.run["id"] == first.run["id"]
    with pytest.raises(AppError) as other:                            # başka görev: kendi kapsamı, sınır dolu
        await svc.start(replace(task, task_id=str(uuid.uuid4())), body, "sched-task-1")
    assert other.value.code == "background_run_limit" and len(store.rows) == len(store.jobs) == 1
    svc._limits = Limits()
    for key in ("sk-a", "sk-b"):
        assert isinstance(await svc.start(replace(API, key=key), body, "sched-task-1"), Accepted)
    assert {scope for _, scope, _ in store.keys} == {f"runs.create:task:{tid}", *(
        f"runs.create:{key_ref(k)}" for k in ("sk-a", "sk-b"))}


async def test_finished_task_run_notifies_owner_hook_but_api_run_does_not():
    """OT O1: görev koşusu bitince bildirim kancası koşuyla çağrılır (tercih ve alıcı kancada); API koşusunda yok."""
    store, finished = Store(), []

    async def handle(caller, body, **kw):
        return await runner(ScriptedModel(answer("Özet."))).handle(caller, body, **kw)

    async def task_finished(run):
        finished.append((run.task_id, run.status))
    tid = uuid.uuid4()
    task = replace(PORTAL, purpose="task", task_id=str(tid))
    svc = RunService(store, handle, Limits(), None, CRYPTO, None, None, None, task_finished)
    accepted = await svc.start(task, {"model": "assistant:jira-asistani", "input": "Özetle", "background": True})
    run = store.rows[uuid.UUID(accepted.run["id"])]
    await svc.settle(replace(run, status="completed"))
    await svc.settle(replace(run, status="running"))                   # bitmemiş: bildirim yok
    await svc.settle(replace(run, status="requires_action"))           # onay bekliyor: bildirim (OT O2)
    await svc.settle(replace(run, status="completed", task_id=None))    # API koşusu: yok
    assert finished == [(tid, "completed"), (tid, "requires_action")]


async def test_queued_run_with_moved_or_revoked_key_fails_and_cancelled_is_skipped():
    store = Store()
    svc = service(lambda *a, **k: None, store)
    first, second = [uuid.UUID((await svc.start(API, {"model": "assistant:jira-asistani", "input": "x",
                                                      "background": True})).run["id"]) for _ in range(2)]
    store.exec[second]["key"] = store.exec[first]["key"]                       # anahtar başka koşuya taşınmaz
    assert await svc.execute_queued(API.tenant_id, second) == "failed"
    assert store.rows[second].error_code == "internal_error"
    store.exec[first]["key"] = BOX.seal("sk-iptal", str(first))               # anahtar bu arada iptal edildi
    assert await svc.execute_queued(API.tenant_id, first) == "failed"
    assert store.rows[first].error_code == "invalid_api_key"
    third = uuid.UUID((await svc.start(API, {"model": "assistant:jira-asistani", "input": "x",
                                             "background": True})).run["id"])
    assert (await svc.cancel(API, third))["status"] == "cancelled"
    assert await svc.execute_queued(API.tenant_id, third) == "skipped" and third not in store.exec


async def test_background_needs_secret_box():
    with pytest.raises(AppError) as exc:
        await service(None, box=None).start(API, {"model": "assistant:x", "input": "x", "background": True})
    assert (exc.value.code, exc.value.status) == ("queue_disabled", 503)


async def test_decision_in_background_resumes_on_worker():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("SCRUM-12 açıldı."))
    client, pending, store = Client(), Pending(), Store()
    svc = service(lambda caller, body, **kw: runner(model, APPROVE_DEF, client, pending).handle(caller, body, **kw),
                  store)
    done = await svc.start(API, {"model": "assistant:jira-asistani", "input": "SCRUM'a kayıt aç"})
    rid, aid = uuid.UUID(done.run["id"]), uuid.UUID(done.run["required_action"]["action"]["id"])
    queued = await svc.act(API, rid, aid, {"decision": "approve", "background": True})
    assert isinstance(queued, Accepted) and queued.run["status"] == "queued"
    assert store.jobs[-1].job_id == f"run:{rid}:{aid}"
    with pytest.raises(AppError) as again:                                   # karar bir kez
        await svc.act(API, rid, aid, {"decision": "approve", "background": True})
    assert again.value.code == "run_not_waiting"
    assert await svc.execute_queued(API.tenant_id, rid) == "completed" and len(client.calls) == 1


async def test_edit_decision_in_background_carries_arguments_to_worker():
    """OT O4: `/v1/runs` onay ucu düzenle kararını argümanlarıyla taşır; işçi düzenlenen hâli çalıştırır."""
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Açıldı."))
    client, pending, store = Client(), Pending(), Store()
    svc = service(lambda caller, body, **kw: runner(model, APPROVE_DEF, client, pending).handle(caller, body, **kw),
                  store)
    done = await svc.start(API, {"model": "assistant:jira-asistani", "input": "SCRUM'a kayıt aç"})
    rid, aid = uuid.UUID(done.run["id"]), uuid.UUID(done.run["required_action"]["action"]["id"])
    edited = {**ARGS, "summary": "Düzeltilmiş"}
    with pytest.raises(AppError):
        await svc.act(API, rid, aid, {"decision": "edit", "background": True})          # argümansız düzenle yok
    await svc.act(API, rid, aid, {"decision": "edit", "args": edited, "background": True})
    assert store.exec[rid]["command"]["action"] == {"id": str(aid), "decision": "edit", "args": edited}
    assert await svc.execute_queued(API.tenant_id, rid) == "completed"
    assert [c[2] for c in client.calls] == [edited]


async def test_task_decision_with_fresh_task_key_resumes_on_worker():
    """OT O2: görevde karar sahibine basılan yeni görev anahtarıyla gelir; koşu o anahtarla sürer (işçi anahtar
    bağını yeni anahtara göre doğrular — eski anahtar kısa ömürlü, çoktan düşmüş olabilir)."""
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("SCRUM-12 açıldı."))
    client, pending, store, tid = Client(), Pending(), Store(), str(uuid.uuid4())
    first = replace(API, key="sk-task-ilk", purpose="task", task_id=tid, task_level=2,
                    user="u-ayse")
    fresh = replace(first, key="sk-task-karar")

    async def auth(key):
        if key != fresh.key:
            raise AppError("invalid_api_key", 401, "x")
        return fresh
    svc = RunService(store, lambda caller, body, **kw: runner(model, APPROVE_DEF, client, pending).handle(
        caller, body, **kw), Limits(), generated_files(), CRYPTO, None, auth)
    done = await svc.start(first, {"model": "assistant:jira-asistani", "input": "SCRUM'a kayıt aç"})
    rid, aid = uuid.UUID(done.run["id"]), uuid.UUID(done.run["required_action"]["action"]["id"])
    store.rows[rid] = replace(store.rows[rid], task_id=uuid.UUID(tid))
    queued = await svc.act(fresh, rid, aid, {"decision": "approve", "background": True})
    assert isinstance(queued, Accepted)
    assert await svc.execute_queued(API.tenant_id, rid) == "completed" and len(client.calls) == 1


async def test_recovered_run_continues_from_checkpoint_without_repeating_steps():
    """DBOS işi kurtarınca grafik checkpointer'daki son süper adımdan sürer: tamamlanan araç yeniden çağrılmaz."""
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}), answer("Bulundu."))
    complete, calls, stuck = model.complete, {"n": 0}, asyncio.Event()

    async def stall_once(caller, body):
        calls["n"] += 1
        if calls["n"] == 2:                                   # araç adımı bitti, ikinci model turunda süreç düşer
            stuck.set()
            await asyncio.sleep(3600)
        return await complete(caller, body)
    model.complete = stall_once
    client, saver, rid = Client(), InMemorySaver(), uuid.uuid4()
    task = asyncio.create_task(runner(model, client=client, saver=saver).handle(API, ask("ara"), run_id=rid,
                                                                                durable=True))
    await stuck.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(client.calls) == 1
    out = await runner(model, client=client, saver=saver).handle(API, ask("ara"), run_id=rid, durable=True,
                                                                 recovering=True)
    assert out.body["choices"][0]["message"]["content"] == "Bulundu." and len(client.calls) == 1
    assert [m["role"] for m in model.calls[-1][1]["messages"]][-2:] == ["assistant", "tool"]   # baştan değil
    await out.release()                                                # sonucu yazan çağırır: durum tutulmaz
    assert await saver.aget_tuple({"configurable": {"thread_id": str(rid)}}) is None


async def test_recovered_run_keeps_prefetched_sources_and_steps(monkeypatch):
    """Kaynaklar ve adımlar araç iletisinin `artifact`'ında checkpoint'e girer: ön aramadan sonra düşen koşu
    kurtarılınca dayanak kaybolmaz (kaynak koruması cevabı "bulunamadı" ile değiştirmez) ve özet adımı içerir."""
    from modules.harness.domain import assistant as assistants
    from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
    from tests.agent_service.fakes import checkpoints_of

    from .test_agent_runner import CALLER, Library, Search, body
    from .test_agent_runner import Limits as RunnerLimits
    from .test_agent_runner import Store as Assistants
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", assistants.DOCUMENT_ASSISTANT)
    model, stuck, saver, rid = ScriptedModel(answer("On dört gün [1].")), asyncio.Event(), InMemorySaver(), uuid.uuid4()
    complete = model.complete

    async def stall_first(caller, body):
        if not stuck.is_set():
            stuck.set()
            await asyncio.sleep(3600)
        return await complete(caller, body)
    model.complete = stall_first

    def make():
        return AgentRunner(model, RunnerLimits(), Search(), Library(), ConcurrencyGate(), Assistants(),
                           checkpoints=checkpoints_of(saver), model_context=lambda role: 16384)
    task = asyncio.create_task(make().handle(CALLER, body(), run_id=rid, durable=True))
    await stuck.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    out = await make().handle(CALLER, body(), run_id=rid, durable=True, recovering=True)
    assert out.body["choices"][0]["message"]["content"] == "On dört gün [1]."
    assert [s["n"] for s in out.body["metadata"]["sources"]] == [1]
    assert [s["tool"] for s in out.body["metadata"]["steps"]] == ["search_documents"]


async def test_recovered_decision_is_not_recorded_twice():
    """Kararla devam eden arka plan koşusu düştüyse kurtarmada karar yeniden yazılmaz (aynı karar geçerli)."""
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Açıldı."))
    client, pending, saver = Client(), Pending(), InMemorySaver()
    out = await runner(model, APPROVE_DEF, client, pending, saver).handle(API, ask())
    aid = out.body["metadata"]["pending_action"]["id"]
    decision = ask("Onaylıyorum", hisar_action={"id": aid, "decision": "approve"})
    await pending.decide(API.tenant_id, uuid.UUID(aid), "api:" + key_ref(API.key), "jira-asistani", True)
    done = await runner(model, APPROVE_DEF, client, pending, saver).handle(
        API, decision, run_id=uuid.uuid4(), durable=True, recovering=True)
    assert done.body["choices"][0]["message"]["content"] == "Açıldı." and len(client.calls) == 1
    assert len(pending.decided) == 1


async def test_interrupted_request_run_is_reported_failed_but_queued_run_is_not():
    store = Store()
    run = await store.create(API.tenant_id, key_ref(API.key), None, "assistant:x", "running", {"messages": []})
    store.rows[run.id] = replace(run, updated_at=datetime.now(UTC) - timedelta(hours=1))
    got = await service(None, store).get(API, run.id)
    assert got["status"] == "failed" and got["error"] == {"code": "interrupted"}
    queued = await store.enqueue(API.tenant_id, uuid.uuid4(), key_ref(API.key), None, "assistant:x",
                                 {"messages": []}, "v1.x", {}, limit=10)
    store.rows[queued.id] = replace(queued, updated_at=datetime.now(UTC) - timedelta(hours=1))
    assert (await service(None, store).get(API, queued.id))["status"] == "queued"         # DBOS kurtarır


async def test_run_file_download_only_for_its_run():
    store = Store()
    run = await store.create(API.tenant_id, key_ref(API.key), None, "assistant:x", "completed", {"messages": []})
    fid = uuid.uuid4()
    store.files[(run.id, fid)] = ("rapor.xlsx", "application/x", "generated/x")
    assert await service(None, store).download(API, run.id, fid) == ("rapor.xlsx", "application/x", b"XLSX")
    with pytest.raises(AppError):
        await service(None, store).download(API, run.id, uuid.uuid4())


async def test_portal_and_embed_keys_cannot_use_runs_api():
    for caller in (PORTAL, replace(API, purpose="embed")):
        with pytest.raises(AppError) as exc:
            await service(None).start(caller, {"model": "assistant:x", "input": "x"})
        assert exc.value.code == "forbidden"


async def test_chat_completion_with_pending_action_is_adopted_as_run():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    out = await runner(model, APPROVE_DEF).handle(API, ask())
    store = Store()
    completion = await service(None, store).adopt(API, ask(), out.body)
    hisar = completion["metadata"]["hisar"]
    run = store.rows[uuid.UUID(hisar["run_id"])]
    assert run.status == "requires_action" and hisar["required_action"]["action"]["tool"] == "createJiraIssue"


# --- gömülü pencere: ziyaretçi onayı -------------------------------------------------------------------------
EMBED = replace(API, key="sk-embed", purpose="embed", embed_assistant="jira-asistani")


async def test_embed_write_needs_tenant_switch_and_visitor_identity():
    for meta in ({}, {"hisar_embed_write": True}):                 # kimlik yok ya da kurum açmadı
        model = ScriptedModel(answer("x"))
        await runner(model).handle(EMBED, ask(**meta))
        assert "jira__createJiraIssue" not in tool_names(model)
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    pending = Pending()
    out = await runner(model, pending=pending).handle(
        EMBED, ask(hisar_embed_write=True, hisar_embed_user="P-1002"))
    assert out.body["metadata"]["pending_action"]["tool"] == "createJiraIssue"
    (row,) = pending.rows.values()
    assert row[0] == "embed:P-1002"


# --- çok kopyalı yürütücü ve webhook (ADR-048) ----------------------------------------------------------------


class Hooks:
    def __init__(self, url="https://ornek.test/hook"):
        self.subs = {"run.completed": [uuid.uuid4()]}
        self.deliveries, self.url, self.records, self.suspend, self.sources = {}, url, [], False, set()

    async def subscribers(self, tenant_id, event):
        return self.subs.get(event, [])

    async def add_delivery(self, tenant_id, webhook_id, event, payload, source_key=None):
        if source_key is not None and (webhook_id, event, source_key) in self.sources:
            return None                                               # göç 0113 tekil dizini
        self.sources.add((webhook_id, event, source_key))
        did = uuid.uuid4()
        self.deliveries[did] = {"event": event, "payload": payload, "attempts": 0, "status": "pending",
                                "webhook_id": webhook_id, "url": self.url, "secret": "whsec_x" * 4,
                                "webhook_status": "active"}
        return did

    async def delivery(self, tenant_id, delivery_id):
        return self.deliveries.get(delivery_id)

    async def record(self, tenant_id, delivery_id, ok, attempts, error, final, suspend_after):
        d = self.deliveries[delivery_id]
        d.update(attempts=attempts, status="delivered" if ok else ("failed" if final else "pending"))
        self.records.append((ok, attempts, final))
        return self.suspend and final and not ok


class Sender:
    def __init__(self, ok=True):
        self.ok, self.sent = ok, []

    async def post(self, url, body, headers):
        self.sent.append((url, body, headers))
        return (True, None) if self.ok else (False, "HTTP 500")


async def test_run_webhook_gets_the_event_even_without_subscription_once():
    """Koşu başına webhook (H20 adım 8d): aboneliği olmasa da o koşunun olayını alır; abone ise iki kez almaz."""
    hooks, tenant = Hooks(), uuid.uuid4()
    (subscribed,) = hooks.subs["run.completed"]
    extra = uuid.uuid4()
    await WebhookNotifier(hooks).run_changed(tenant, {"id": "r1", "status": "completed", "model": "m"}, extra)
    await WebhookNotifier(hooks).run_changed(tenant, {"id": "r2", "status": "completed", "model": "m"}, subscribed)
    assert sorted(str(d["webhook_id"]) for d in hooks.deliveries.values()) == sorted(
        str(w) for w in (subscribed, extra, subscribed))


async def test_webhook_notify_sign_retry_and_final():
    """Teslim işi kayıtla aynı transaction'da (adaptör, H17); her deneme bekleme süresini iş akışına döner."""
    hooks = Hooks()
    tenant = uuid.uuid4()
    await WebhookNotifier(hooks).run_changed(tenant, {"id": "r1", "status": "completed", "model": "assistant:a",
                                                      "output": {"text": "gizli cevap"}})
    await WebhookNotifier(hooks).run_changed(tenant, {"id": "r1", "status": "running", "model": "m"})
    (did,) = hooks.deliveries
    assert "gizli cevap" not in json.dumps(hooks.deliveries[did]["payload"])              # içeriksiz (ANAYASA §7.7)
    sender = Sender(ok=False)
    deliverer = WebhookDeliverer(hooks, sender, type("L", (), {"get": staticmethod(_two)})())
    assert await deliverer.deliver(tenant, did) == ("retry", webhook.backoff_s(1))
    url, raw, headers = sender.sent[0]
    assert webhook.verify("whsec_x" * 4, raw, headers["X-Hisar-Signature"])
    assert headers["X-Hisar-Event"] == "run.completed" and headers["Idempotency-Key"].startswith("evt_")
    assert await deliverer.deliver(tenant, did) == ("failed", 0) and hooks.records[-1] == (False, 2, True)
    assert await deliverer.deliver(tenant, did) == ("skipped", 0)


async def _two(tenant_id, limit):
    return 2


async def _zero(tenant_id, limit):
    return 0


def test_signature_rejects_tamper_and_old_timestamp():
    raw = webhook.body({"a": 1})
    header = webhook.sign("sır", raw, now=1000)
    assert webhook.verify("sır", raw, header, now=1100)
    assert not webhook.verify("sır", raw + b" ", header, now=1100)
    assert not webhook.verify("sır", raw, header, now=2000)
    assert not webhook.verify("başka", raw, header, now=1100)


async def test_task_runs_get_own_threads_but_share_the_task_partition():
    """AM2: aynı görevin iki koşusu ayrı thread'de (önceki koşunun bağlamı taşınmaz), kuyruk bölümü görev (sırayla
    yürür); onaydan sonraki devam da aynı bölümde. API koşusunun bölümü bugünkü gibi koşunun kendisi."""
    from modules.harness.ports import run_job
    store = Store()

    async def handle(caller, body, **kw):
        return await runner(ScriptedModel(answer("Özet."))).handle(caller, body, **kw)
    tid = uuid.uuid4()
    task = replace(PORTAL, purpose="task", task_id=str(tid))
    runs = [uuid.UUID((await service(handle, store).start(task, {"model": "assistant:jira-asistani", "input": "Özetle",
                                                                  "background": True})).run["id"]) for _ in range(2)]
    threads = {store.rows[r].thread_id for r in runs}
    assert len(threads) == 2 and tid not in threads
    t = uuid.uuid4()
    assert run_job(t, runs[0], thread_id=store.rows[runs[0]].thread_id, task_id=tid).partition == str(tid)
    assert run_job(t, runs[0], "karar", thread_id=store.rows[runs[0]].thread_id, task_id=tid).partition == str(tid)
    assert run_job(t, runs[0]).partition == str(runs[0])
