"""Çalıştırma API'si (ADR-046): API'de yazma kipleri (kapalı / onaylı / listede otomatik), onayda durma ve aynı
anahtarla devam, akış olayları, arka plan, iptal, dosya, sohbet tamamlamadan devralma, gömmede ziyaretçi onayı."""
import asyncio
import base64
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from agent_service.domain.run import Run, key_ref, outcome_of, parse_request
from agent_service.services.run_service import Accepted, Done, Events, RunService
from hisar_core.errors import AppError

from .test_agent_runner import ScriptedModel, answer, tool_call
from .test_mcp_write import API, ARGS, PORTAL, WRITE_DEF, Client, Pending, ask, runner, tool_names

APPROVE_DEF = replace(WRITE_DEF, api_write="approve")
AUTO_DEF = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))


class Store:
    def __init__(self):
        self.rows: dict = {}
        self.files: dict = {}

    async def create(self, tenant_id, key_ref, key_alias, model, status, input):
        now = datetime.now(UTC)
        run = Run(uuid.uuid4(), tenant_id, key_ref, key_alias, model, status, input, None, None, None, now, now)
        self.rows[run.id] = run
        return run

    async def get(self, tenant_id, run_id, key_ref):
        run = self.rows.get(run_id)
        return run if run and run.tenant_id == tenant_id and run.key_ref == key_ref else None

    async def update(self, tenant_id, run_id, status, output=None, required_action=None, error_code=None):
        run = self.rows[run_id]
        run = replace(run, status=status, output=output if output is not None else run.output,
                      required_action=required_action, error_code=error_code, updated_at=datetime.now(UTC))
        self.rows[run_id] = run
        return run

    async def file(self, tenant_id, run_id, file_id):
        return self.files.get((run_id, file_id))

    async def claim(self, tenant_id, run_id):
        run = self.rows.get(run_id)
        if run is None or run.tenant_id != tenant_id or run.status != "queued":
            return None
        return await self.update(tenant_id, run_id, "running")

    async def status(self, tenant_id, run_id):
        run = self.rows.get(run_id)
        return run.status if run else None


class Limits:
    async def get(self, tenant_id, limit):
        return {"api_run_files_max": 2, "api_run_file_max_bytes": 100, "agent_empty_retries": 0,
                "agent_fallback_enabled": 0}.get(str(limit), 10)


class Files:
    async def read_generated(self, key):
        return b"XLSX" if key == "generated/x" else None


def service(handle, store=None, tasks=None):
    return RunService(store or Store(), handle, Limits(), Files(), tasks if tasks is not None else {},
                      datetime.now(UTC) - timedelta(minutes=1))


# --- saf alan ---------------------------------------------------------------------------------------------------
def test_parse_request_accepts_string_or_messages_and_checks_files():
    r = parse_request({"model": "assistant:jira", "input": "merhaba"}, 2, 100)
    assert r.messages == [{"role": "user", "content": "merhaba"}] and not r.stream and not r.background
    r = parse_request({"model": "assistant:jira@v2", "input": [{"role": "user", "content": "x"}], "stream": True,
                       "attachments": [{"name": "a.csv", "content_b64": base64.b64encode(b"a,b").decode()}]}, 2, 100)
    assert r.stream and r.files == {"a.csv": b"a,b"}
    for bad in ({"model": "bp-x", "input": "x"}, {"model": "assistant:a", "input": []},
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

    async def record_auto(tenant_id, approver, assistant_slug, connection_slug, tool):
        recorded.append((approver, tool))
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


async def test_background_run_completes_and_cancel():
    gate = asyncio.Event()

    async def slow(caller, body, **kw):
        await gate.wait()
        return await runner(ScriptedModel(answer("Bitti."))).handle(caller, body, **kw)
    store, tasks = Store(), {}
    svc = service(slow, store, tasks)
    accepted = await svc.start(API, {"model": "assistant:jira-asistani", "input": "x", "background": True})
    assert isinstance(accepted, Accepted) and accepted.run["status"] == "queued"
    rid = uuid.UUID(accepted.run["id"])
    gate.set()
    await tasks[rid]
    assert (await svc.get(API, rid))["status"] == "completed"
    gate.clear()
    second = await svc.start(API, {"model": "assistant:jira-asistani", "input": "y", "background": True})
    sid = uuid.UUID(second.run["id"])
    await asyncio.sleep(0)
    assert (await svc.cancel(API, sid))["status"] == "cancelled"


async def test_interrupted_run_is_reported_failed_after_restart():
    store = Store()
    run = await store.create(API.tenant_id, key_ref(API.key), None, "assistant:x", "running", {"messages": []})
    store.rows[run.id] = replace(run, updated_at=datetime.now(UTC) - timedelta(hours=1))
    got = await service(None, store).get(API, run.id)
    assert got["status"] == "failed" and got["error"] == {"code": "interrupted"}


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
from agent_service.domain import webhook  # noqa: E402
from agent_service.services.webhook_service import WebhookDeliverer, WebhookNotifier  # noqa: E402
from hisar_core.secretbox import SecretBox  # noqa: E402


class Queue:
    def __init__(self):
        self.runs, self.hooks = [], []

    async def enqueue_run(self, job_id, payload):
        self.runs.append((job_id, payload))

    async def enqueue_webhook(self, tenant_id, delivery_id, defer_s=0):
        self.hooks.append((tenant_id, delivery_id, defer_s))


class Hooks:
    def __init__(self, url="https://ornek.test/hook"):
        self.subs = {"run.completed": [uuid.uuid4()]}
        self.deliveries, self.url, self.records, self.suspend = {}, url, [], False

    async def subscribers(self, tenant_id, event):
        return self.subs.get(event, [])

    async def add_delivery(self, tenant_id, webhook_id, event, payload):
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


async def test_background_run_goes_to_queue_with_sealed_key_and_one_worker_claims():
    queue, store, box = Queue(), Store(), SecretBox("s" * 40)
    model = ScriptedModel(answer("Bitti."))
    notified = []

    async def notify(tenant_id, run):
        notified.append(run["status"])
    svc = RunService(store, lambda caller, body, **kw: runner(model).handle(caller, body, **kw), Limits(), Files(),
                     {}, datetime.now(UTC), queue, box, notify)
    accepted = await svc.start(API, {"model": "assistant:jira-asistani", "input": "x", "background": True})
    assert accepted.run["status"] == "queued" and len(queue.runs) == 1
    job_id, payload = queue.runs[0]
    assert API.key not in json.dumps(payload) and payload["key"].startswith("v1.")      # anahtar şifreli
    assert job_id.startswith(f"run:{accepted.run['id']}:")
    assert await svc.execute_queued(payload) == "completed"
    assert await svc.execute_queued(payload) == "skipped"                                 # ikinci kopya alamaz
    assert notified == ["completed"]
    tampered = {**payload, "run_id": str(uuid.uuid4())}
    store.rows[uuid.UUID(tampered["run_id"])] = replace(store.rows[uuid.UUID(payload["run_id"])],
                                                        id=uuid.UUID(tampered["run_id"]), status="queued")
    assert await svc.execute_queued(tampered) == "failed"                                 # anahtar başka işe taşınmaz


async def test_cancelled_while_queued_is_not_executed():
    queue, store = Queue(), Store()
    svc = RunService(store, lambda *a, **k: None, Limits(), Files(), {}, datetime.now(UTC), queue, SecretBox("s" * 40))
    accepted = await svc.start(API, {"model": "assistant:jira-asistani", "input": "x", "background": True})
    await svc.cancel(API, uuid.UUID(accepted.run["id"]))
    assert await svc.execute_queued(queue.runs[0][1]) == "skipped"


async def test_webhook_notify_sign_retry_and_final():
    hooks, queue = Hooks(), Queue()
    tenant = uuid.uuid4()
    await WebhookNotifier(hooks, queue).run_changed(tenant, {"id": "r1", "status": "completed", "model": "assistant:a",
                                                             "output": {"text": "gizli cevap"}})
    await WebhookNotifier(hooks, queue).run_changed(tenant, {"id": "r1", "status": "running", "model": "m"})
    (did,) = hooks.deliveries
    assert "gizli cevap" not in json.dumps(hooks.deliveries[did]["payload"])              # içeriksiz (ANAYASA §7.7)
    sender = Sender(ok=False)
    deliverer = WebhookDeliverer(hooks, queue, sender, type("L", (), {"get": staticmethod(_two)})())
    assert await deliverer.deliver(tenant, did) == "retry" and queue.hooks[-1][2] == webhook.backoff_s(1)
    url, raw, headers = sender.sent[0]
    assert webhook.verify("whsec_x" * 4, raw, headers["X-Hisar-Signature"])
    assert headers["X-Hisar-Event"] == "run.completed" and headers["Idempotency-Key"].startswith("evt_")
    assert await deliverer.deliver(tenant, did) == "failed" and hooks.records[-1] == (False, 2, True)
    assert await deliverer.deliver(tenant, did) == "skipped"


async def _two(tenant_id, limit):
    return 2


def test_signature_rejects_tamper_and_old_timestamp():
    raw = webhook.body({"a": 1})
    header = webhook.sign("sır", raw, now=1000)
    assert webhook.verify("sır", raw, header, now=1100)
    assert not webhook.verify("sır", raw + b" ", header, now=1100)
    assert not webhook.verify("sır", raw, header, now=2000)
    assert not webhook.verify("başka", raw, header, now=1100)
