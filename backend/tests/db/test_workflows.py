"""İş akışları gerçek DBOS ve Postgres'te (H17 adım 3): iş verisiyle aynı transaction'da kuyruğa girer, işçi
yürütür; DBOS tablolarında içerik ve hata metni yoktur (ANAYASA §2)."""
import uuid
from contextlib import asynccontextmanager

import pytest
from dbos import DBOS
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core import durable
from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.jobs import Queue
from hisar_core.limits import load_defaults
from hisar_core.processes import INGEST_APP, PORTAL_APP, RUNS_APP, WEBHOOK_APP
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.contract import WEBHOOK_QUEUE
from modules.harness.services.webhook_service import WebhookDeliverer, WebhookNotifier
from modules.harness.workflows.events import HarnessEvents
from modules.harness.workflows.webhook import WebhookWorkflows
from modules.knowledge.adapters.parsers import parse
from modules.knowledge.adapters.pg_jobs import PgTenantJobScope
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import INGEST_QUEUE, ingest_job, ingest_job_id
from modules.knowledge.services.ingest_service import IngestService, Throttle
from modules.knowledge.workflows.ingest import IngestWorkflows
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.contract import NOTIFY_QUEUE, Notice, notify_job
from modules.platform.services.notification import NotificationService
from modules.platform.workflows.notify import NotifyWorkflows
from modules.studio.adapters.pg_tables import PgStudioTables
from tests.contracts.platform.fakes import FakeNotifier
from tests.workflow_instances import fresh

DEFAULTS = load_defaults(get_settings().limits_file)
SECRET_TEXT = "gizli sözleşme maddesi 4711"


@asynccontextmanager
async def running(app: str, engine, queue: str, *instances):
    await durable.launch(app, engine, [Queue(queue, worker_concurrency=2)], instances=instances)
    try:
        yield
    finally:
        await durable.shutdown()


@pytest.fixture
def client(urls):
    c = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    yield c
    c.destroy()


async def _result(job_id: str):
    return await (await DBOS.retrieve_workflow_async(job_id)).get_result()


async def _dbos_text(owner_engine, workflow_id: str) -> str:
    """İş akışının DBOS'ta sakladığı her şey (girdi, çıktı, hata, adım sonuçları) tek metin."""
    async with owner_engine.connect() as conn:
        rows = await conn.execute(text("""
            SELECT coalesce(s.output, '') || coalesce(s.error, '') || coalesce(i.inputs, '') FROM dbos.workflow_status s
              LEFT JOIN dbos.workflow_input i USING (workflow_uuid) WHERE s.workflow_uuid = :id
            UNION ALL SELECT coalesce(output, '') || coalesce(error, '') FROM dbos.operation_outputs
             WHERE workflow_uuid = :id"""), {"id": workflow_id})
        return " ".join(r[0] for r in rows)


class _Store:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    async def read(self, key):
        if self.fail:
            raise ValueError(f"okunamadı: {SECRET_TEXT}")          # içerik taşıyan beklenmeyen hata
        return f"MADDE 1 Konu\n{SECRET_TEXT}.\n".encode()

    async def document_objects(self, tenant_id):
        return {}

    async def delete(self, keys):
        pass


class _Embedder:
    model = "bge-m3"

    async def embed(self, texts, tenant_id, document_id):
        return [[0.01] * 1024 for _ in texts]


class _Gauge:
    async def queue_depth(self):
        return None


async def _upload(sessions, client, tenant) -> uuid.UUID:
    """Portal'ın yüklemesi gibi: doküman satırı ve iş aynı transaction'da."""
    async with PgTenantScope(sessions, DEFAULTS, client, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)(tenant) as uow:
        cid = await uow.collections.create(f"wf-{uuid.uuid4().hex[:6]}", None, ())
        did = uuid.uuid4()
        await uow.documents.create(did, cid, "s.txt", "text/plain", f"k/{did}/v1", 10, "h", None)
        await uow.jobs.enqueue(ingest_job(tenant, did, 1))
    return did


async def _document(sessions, tenant, did):
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text("SELECT status, error FROM documents WHERE tenant_id = :t AND id = :d"),
                                {"t": tenant, "d": did})).one()


@pytest.mark.parametrize("fail", [False, True])
async def test_ingest_workflow_indexes_or_fails_without_content_in_dbos(app_engine, owner_engine, client, tenants,
                                                                        fail):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    workflow = fresh(IngestWorkflows, IngestService(PgTenantJobScope(sessions, PgAuditLog), _Store(fail), _Embedder(),
                                                    _Gauge(), PgTenantLimits(sessions, DEFAULTS), Throttle(32, 0, 20),
                                                    parse),
                     PgAuditLog)
    async with running(INGEST_APP, app_engine, INGEST_QUEUE, workflow):
        did = await _upload(sessions, client, acme)
        outcome = await _result(ingest_job_id(did, 1))
    assert (outcome, tuple(await _document(sessions, acme, did))) == (
        ("failed", ("failed", "processing_failed")) if fail else ("ready", ("ready", None)))
    stored = await _dbos_text(owner_engine, ingest_job_id(did, 1))
    assert str(did) in stored and SECRET_TEXT not in stored and "okunamadı" not in stored


async def test_webhook_delivery_is_queued_with_its_record_and_delivered(app_engine, client, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE tenant_webhooks SET status = 'active', failures = 0 WHERE tenant_id = :t"),
                        {"t": acme})

    class Sender:
        sent = 0

        async def post(self, url, body, headers):
            self.sent += 1
            return True, None

        async def aclose(self):
            pass

    sender = Sender()
    hooks = PgWebhooks(sessions, PgAuditLog, client)
    workflow = fresh(WebhookWorkflows, WebhookDeliverer(PgWebhooks(sessions, PgAuditLog), sender,
                                                        PgTenantLimits(sessions, DEFAULTS)), client)
    async with running(WEBHOOK_APP, app_engine, WEBHOOK_QUEUE, workflow):
        await WebhookNotifier(hooks).run_changed(acme, {"id": "r1", "status": "completed", "model": "assistant:a"})
        async with tenant_session(sessions, acme) as s:
            did = (await s.execute(text("SELECT id FROM webhook_deliveries WHERE tenant_id = :t "
                                        "ORDER BY created_at DESC LIMIT 1"), {"t": acme})).scalar_one()
        assert await _result(f"wh:{did}") == "delivered"
    assert sender.sent == 1 and (await hooks.delivery(acme, did))["status"] == "delivered"


async def test_notice_is_resolved_and_sent_by_the_worker(app_engine, client, tenants):
    acme, owner = tenants["acme"]["tenant"], tenants["acme"]["user"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    notifier = FakeNotifier()
    workflow = fresh(NotifyWorkflows, NotificationService(PgTenantScope(sessions, DEFAULTS, client, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables), notifier, ""))
    job = notify_job(acme, Notice.TENANT_APPROVED, str(acme), owner)
    async with running(PORTAL_APP, app_engine, NOTIFY_QUEUE, workflow):
        async with PgTenantScope(sessions, DEFAULTS, client, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)(acme) as uow:
            await uow.jobs.enqueue(job)
        assert await _result(job.job_id) == "sent"
    assert notifier.jobs == [job.job_id]                        # e-posta kimliği kuyruktaki işten türer (CY2 K4)
    assert notifier.sent == [("admin@acme.test", "acme")]       # adres gönderimde çözüldü, DBOS'ta yok


async def test_each_approval_of_a_run_is_mailed_once_with_its_own_message_id(app_engine, client, tenants, monkeypatch):
    """CY2 K3: aynı onayın bildirimi ikinci kez gelirse e-posta yinelenmez; aynı koşunun ikinci onayı ayrı e-postadır
    ve Message-ID'si de ayrıdır (yoksa posta sunucusu ya da kutusu onu yineleme sayıp atar)."""
    from dataclasses import replace
    from datetime import UTC, datetime

    from modules.harness.adapters.pg_task_notices import PgTaskNotices
    from modules.harness.adapters.pg_tasks import PgTaskRepository
    from modules.harness.domain.run import Run
    from modules.harness.domain.tasks import TaskDraft
    from modules.platform.adapters import smtp_notifier
    from tests.modules.platform.test_smtp_notifier import FakeSMTP

    acme, owner = tenants["acme"]["tenant"], tenants["acme"]["user"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    monkeypatch.setattr(smtp_notifier.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(FakeSMTP, "sent", [])
    async with tenant_session(sessions, acme) as s:
        subject = (await s.execute(text("SELECT idp_subject FROM users WHERE tenant_id = :t AND id = :i"),
                                   {"t": acme, "i": owner})).scalar_one()
        task = await PgTaskRepository(s, acme).create(TaskDraft("Onay", uuid.uuid4(), "x", "0 8 * * *", "none"), subject)
    now, notices = datetime.now(UTC), PgTaskNotices(sessions, client)
    first = Run(uuid.uuid4(), acme, "k", "a", "assistant:x", "requires_action", {}, None,
                {"type": "approve_tool_call", "action": {"id": str(uuid.uuid4())}}, None, now, now, True, None, task.id)
    second = replace(first, required_action={"type": "approve_tool_call", "action": {"id": str(uuid.uuid4())}})
    for run in (first, first, second):
        await notices.finished(run)
    async with tenant_session(sessions, acme) as s:
        jobs = (await s.execute(text("SELECT workflow_uuid FROM dbos.workflow_status WHERE workflow_uuid LIKE :p"),
                                {"p": f"notify:task_run:{task.id}:%"})).scalars().all()
    scope = PgTenantScope(sessions, DEFAULTS, client, audit=PgAuditLog, approvals=PgApprovals,
                          idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables,
                          connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    mail = smtp_notifier.SmtpNotifier("mailpit", 1025, "a@b.test", "https://portal.test")
    async with running(PORTAL_APP, app_engine, NOTIFY_QUEUE,
                       fresh(NotifyWorkflows, NotificationService(scope, mail, ""))):
        assert [await _result(job) for job in jobs] == ["sent"] * len(jobs)
    assert [m["To"] for m in FakeSMTP.sent] == ["admin@acme.test"] * 2
    assert all("gorevler" in m.get_content() for m in FakeSMTP.sent)
    assert len({m["Message-ID"] for m in FakeSMTP.sent}) == 2


async def test_thread_deleted_event_is_queued_with_delete_and_harness_cleans_up(app_engine, client, tenants):
    """H20 adım 8c: thread silinince olay silmeyle aynı transaction'da; harness tüketicisi (runs-worker) süren koşuyu
    iptal eder, öteki koşuları, karar verilmemiş onayları ve checkpoint'leri siler; karar verilmişler kalır."""
    from hisar_core.durable import DbosJobs
    from hisar_core.jobs import JobEvents
    from modules.conversations.adapters.pg_threads import PgThreads
    from modules.harness.contract import HARNESS_EVENTS_QUEUE
    from modules.harness.ports import THREAD_EVENT_SUBSCRIPTIONS

    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    threads = PgThreads(sessions, lambda s: JobEvents(DbosJobs(s, client), THREAD_EVENT_SUBSCRIPTIONS))
    thread = await threads.create(acme, "d" * 24, {})
    th, active, done = str(thread.id), uuid.uuid4(), uuid.uuid4()
    async with tenant_session(sessions, acme) as s:
        for rid, status in ((active, "running"), (done, "success")):
            await s.execute(text("""INSERT INTO runs (tenant_id, id, thread_id, key_ref, model, status, channel)
                                    VALUES (:t, :id, :th, :k, 'assistant:x', :st, 'api')"""),
                            {"t": acme, "id": rid, "th": thread.id, "k": "d" * 24, "st": status})
        for status in ("pending", "approved"):
            await s.execute(text("""INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug,
                                        connection_slug, tool, arguments, status, expires_at, thread_id, tool_call_id)
                                    VALUES (:t, 'api:x', 'x', 'jira', 'yaz', '{}', :st, now() + interval '1 hour',
                                            :th, :st)"""), {"t": acme, "th": th, "st": status})
        await s.execute(text("""INSERT INTO checkpoints (tenant_id, thread_id, checkpoint_id, checkpoint)
                                VALUES (:t, :th, '1', '{}')"""), {"t": acme, "th": th})
    async with running(RUNS_APP, app_engine, HARNESS_EVENTS_QUEUE, fresh(HarnessEvents)):
        assert await threads.delete(acme, "d" * 24, thread.id)
        assert await _result(f"evt:conversations.thread_deleted:{th}:harness.on_thread_deleted") == 2
    async with tenant_session(sessions, acme) as s:
        runs = (await s.execute(text("SELECT id, status, error_code FROM runs WHERE tenant_id = :t AND thread_id = :th"),
                                {"t": acme, "th": thread.id})).all()
        pending = (await s.execute(text("SELECT status FROM mcp_pending_actions WHERE tenant_id = :t AND thread_id = :th"),
                                   {"t": acme, "th": th})).scalars().all()
        checkpoints = (await s.execute(text("SELECT count(*) FROM checkpoints WHERE tenant_id = :t AND thread_id = :th"),
                                       {"t": acme, "th": th})).scalar()
    assert [(r.id, r.status, r.error_code) for r in runs] == [(active, "interrupted", "cancelled")]
    assert pending == ["approved"] and checkpoints == 0


async def test_installation_removed_event_drops_pending_approvals(app_engine, ops_engine, client, tenants):
    """MP adım 4b: kurulum kaldırılınca olay silmeyle aynı transaction'da (portal-api); harness tüketicisi
    (runs-worker) kurulu ajanın karar bekleyen onaylarını siler, karar verilmişler ve başka ajanınkiler kalır."""
    from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS
    from hisar_core.durable import DbosJobs
    from hisar_core.jobs import JobEvents
    from modules.harness.contract import HARNESS_EVENTS_QUEUE
    from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
    from tests.db.test_marketplace_schema import _package

    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    pkg, version = await _package(ops_engine, "e" * 64)
    store = PgMarketplaceStore(sessions, lambda s: JobEvents(DbosJobs(s, client), EVENT_SUBSCRIPTIONS))
    made = await store.add_installation(acme, pkg, version, "silinecek", {}, "u-1")
    async with tenant_session(sessions, acme) as s:
        for slug, status in (("agent:silinecek", "pending"), ("agent:silinecek", "approved"), ("x", "pending")):
            await s.execute(text("""INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug,
                                        connection_slug, tool, arguments, status, expires_at, thread_id, tool_call_id)
                                    VALUES (:t, 'api:x', :a, 'jira', 'yaz', '{}', :st, now() + interval '1 hour',
                                            :th, :c)"""),
                            {"t": acme, "a": slug, "st": status, "th": str(uuid.uuid4()), "c": uuid.uuid4().hex})
    async with running(RUNS_APP, app_engine, HARNESS_EVENTS_QUEUE, fresh(HarnessEvents)):
        assert await store.remove_installation(acme, "silinecek")
        assert await _result(f"evt:marketplace.installation_removed:{made.id}:harness.on_installation_removed") == 1
    async with tenant_session(sessions, acme) as s:
        left = sorted(tuple(r) for r in await s.execute(text("""SELECT assistant_slug, status FROM mcp_pending_actions
                                 WHERE tenant_id = :t AND assistant_slug IN ('agent:silinecek', 'x')"""), {"t": acme}))
        await s.execute(text("DELETE FROM mcp_pending_actions WHERE tenant_id = :t AND assistant_slug IN "
                             "('agent:silinecek', 'x')"), {"t": acme})
    assert ("agent:silinecek", "pending") not in left and ("agent:silinecek", "approved") in left
    assert ("x", "pending") in left


async def test_user_removed_twice_clears_memory_and_pending_each_time(app_engine, client, tenants):
    """AM5 (KVKK): üye silinince notlar, ayar, karar bekleyen kart ve checkpoint gider; karar verilmiş kart kalır.
    Geri eklenip yeniden çıkarılan kişi için iş yeniden üretilir (üyelik kimliği anahtarda)."""
    from datetime import UTC, datetime

    from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS
    from hisar_core.durable import DbosJobs
    from hisar_core.jobs import JobEvents
    from modules.harness.adapters.pg_run_log import PgRunLog
    from modules.harness.contract import HARNESS_EVENTS_QUEUE
    from modules.harness.domain.run_record import RunRecord
    from modules.harness.services.long_memory import settings_namespace, user_namespace
    from modules.platform.contract import UserRemoved

    acme, subject = tenants["acme"]["tenant"], f"u-{uuid.uuid4().hex}"
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)

    async def seed():
        thread = str(uuid.uuid4())
        async with tenant_session(sessions, acme) as s:
            for ns in (user_namespace(acme, subject, "a"), settings_namespace(acme, subject)):
                await s.execute(text("INSERT INTO store (prefix, key, value) VALUES (:p, 'k', '{\"note\": \"n\"}')"),
                                {"p": ".".join(ns)})
            for status in ("pending", "approved"):
                await s.execute(text("""INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug,
                                            connection_slug, tool, arguments, status, expires_at, thread_id, tool_call_id)
                                        VALUES (:t, :u, 'a', '', 'remember_user', '{}', :st, now() + interval '1 hour',
                                                :th, :c)"""),
                                {"t": acme, "u": subject, "st": status, "th": thread if status == "pending" else None,
                                 "c": uuid.uuid4().hex})
            await s.execute(text("""INSERT INTO checkpoints (tenant_id, thread_id, checkpoint_id, checkpoint)
                                    VALUES (:t, :th, '1', '{}')"""), {"t": acme, "th": thread})
        await PgRunLog(sessions).record(acme, RunRecord("a", "portal", datetime.now(UTC), 10, "answered",
                                                        prompt_tokens=5, user_subject=subject))
        return thread

    async def removed(membership):
        event = UserRemoved(acme, subject, membership)
        async with tenant_session(sessions, acme) as s:
            await JobEvents(DbosJobs(s, client), EVENT_SUBSCRIPTIONS).publish(event)
        return await _result(f"evt:{event.NAME}:{event.key}:harness.on_user_removed")

    async with running(RUNS_APP, app_engine, HARNESS_EVENTS_QUEUE, fresh(HarnessEvents)):
        for _ in range(2):
            thread = await seed()
            assert await removed(uuid.uuid4()) == 2
            async with tenant_session(sessions, acme) as s:
                assert (await s.execute(text("SELECT count(*) FROM store WHERE prefix LIKE :p"),
                                        {"p": f"%{user_namespace(acme, subject, 'a')[2]}%"})).scalar() == 0
                assert (await s.execute(text("SELECT count(*) FROM checkpoints WHERE thread_id = :th"),
                                        {"th": thread})).scalar() == 0
                left = (await s.execute(text("""SELECT status FROM mcp_pending_actions WHERE user_subject = :u
                                                AND status = 'pending'"""), {"u": subject})).all()
                assert left == []
                # KK: koşu kalır (kurum toplamı), kişinin kimliği gider
                assert (await s.execute(text("SELECT count(*) FROM runs WHERE user_subject = :u"),
                                        {"u": subject})).scalar() == 0
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("DELETE FROM mcp_pending_actions WHERE user_subject = :u"), {"u": subject})


async def test_assistant_slug_retired_clears_its_notes_only(app_engine, client, tenants):
    """AM5: asistan silinince ortak belleği ve kullanıcıların o asistandaki notları gider, başka asistanınki kalır."""
    from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS
    from hisar_core.durable import DbosJobs
    from hisar_core.jobs import JobEvents
    from modules.harness.contract import HARNESS_EVENTS_QUEUE
    from modules.harness.services.long_memory import assistant_namespace, user_namespace
    from modules.studio.contract import AssistantSlugRetired

    acme, slug, other = tenants["acme"]["tenant"], f"a-{uuid.uuid4().hex}", f"b-{uuid.uuid4().hex}"
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    spaces = [assistant_namespace(acme, slug), user_namespace(acme, "u", slug), user_namespace(acme, "u", other)]
    async with tenant_session(sessions, acme) as s:
        for ns in spaces:
            await s.execute(text("INSERT INTO store (prefix, key, value) VALUES (:p, 'k', '{}')"), {"p": ".".join(ns)})
    event = AssistantSlugRetired(acme, uuid.uuid4(), slug)
    async with running(RUNS_APP, app_engine, HARNESS_EVENTS_QUEUE, fresh(HarnessEvents)):
        async with tenant_session(sessions, acme) as s:
            await JobEvents(DbosJobs(s, client), EVENT_SUBSCRIPTIONS).publish(event)
        assert await _result(f"evt:{event.NAME}:{event.key}:harness.on_assistant_slug_retired") == 2
    async with tenant_session(sessions, acme) as s:
        left = (await s.execute(text("DELETE FROM store WHERE prefix = ANY(:p) RETURNING prefix"),
                                {"p": [".".join(ns) for ns in spaces]})).scalars().all()
    assert left == [".".join(spaces[2])]
