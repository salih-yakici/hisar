"""İkinci onaydan sonra görev koşusunun sürmesi (KK-B, CY2 K6), gerçek DBOS ve Postgres: iş kararla aynı işlemde
kuyruğa girer; asistan servisi yanıt vermezse yineler, yazma bir kez gider, kimse bir şeye basmaz."""
import json
import logging
import uuid
from contextlib import asynccontextmanager

import pytest
from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.jobs import Job, Queue
from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.adapters.pg_tasks import PgTaskRepository
from modules.harness.contract import TASK_APP, TASK_QUEUE, TASK_RESUME_WORKFLOW
from modules.harness.domain.tasks import TaskDraft
from modules.harness.ports import CallStart
from modules.harness.services.action_approvals import ActionApprovalsService
from modules.harness.services.task_fire import TaskFire
from modules.harness.workflows.tasks import TaskWorkflows
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.contract import ChangeKind
from modules.platform.services.change_requests import ChangeRequestsService
from modules.studio.contract import Definition
from tests.contracts.conftest import pg_scope
from tests.workflow_instances import fresh

OWNER = "kc-gorev-sahibi"


@asynccontextmanager
async def _worker(app_engine, fire):
    workflows = fresh(TaskWorkflows, fire)
    await durable.launch(TASK_APP, app_engine, [Queue(TASK_QUEUE, worker_concurrency=1)], instances=[workflows])
    try:
        yield workflows
    finally:
        await durable.shutdown()


class Runs:
    """agent-service: ilk istek düşer (502 ya da kopan bağlantı); sonra işlemi yürütür (karar ve dış çağrı hakkı gerçek depodan)."""

    def __init__(self, store, sessions, tenant, first):
        self.first, self.store, self.sessions, self.tenant, self.asked, self.writes = first, store, sessions, tenant, [], 0

    async def act(self, key, run_id, action_id, decision):
        self.asked.append((key, run_id, decision))
        if len(self.asked) == 1:
            raise self.first
        await self.store.decide(self.tenant, action_id, OWNER, "jira", approve=True)
        self.writes += await self.store.start(self.tenant, action_id) == CallStart.GRANTED
        async with tenant_session(self.sessions, self.tenant) as s:
            await s.execute(text("UPDATE runs SET status = 'success', required_action = NULL "
                                 "WHERE tenant_id = :t AND id = :i"), {"t": self.tenant, "i": run_id})


async def _team(owner_engine, tenant, team):
    async with tenant_session(async_sessionmaker(owner_engine), tenant) as s:
        changed = await s.execute(text("UPDATE tenants SET litellm_team_id = :v WHERE id = :t"), {"v": team, "t": tenant})
        assert changed.rowcount == 1


async def _waiting_task(scope, sessions, store, tenant, assistant=None, ttl=900):
    """Görev koşusu dört gözlü işlemde duruyor; sahibi kurumun üyesi."""
    async with scope(tenant) as uow:
        member = await uow.users.create(OWNER, "gorev-sahibi@acme.test", Role.MEMBER, ())
    action = await store.propose(tenant, OWNER, "jira", "atlassian", "createJiraIssue", {"summary": "gizli"}, ttl,
                                 thread_id=str(uuid.uuid4()), tool_call_id="c1", four_eyes=True)
    run_id = uuid.uuid4()
    async with tenant_session(sessions, tenant) as s:
        task = await PgTaskRepository(s, tenant).create(
            TaskDraft("Kapat", assistant or uuid.uuid4(), "Kartı kapat", "0 8 * * *", "none", 2), OWNER)
        await s.execute(text("""INSERT INTO runs (tenant_id, id, status, channel, model, task_id, required_action)
                                VALUES (:t, :i, 'interrupted', 'task', 'assistant:jira', :task, CAST(:a AS jsonb))"""),
                        {"t": tenant, "i": run_id, "task": task.id,
                         "a": json.dumps({"type": "approve_tool_call", "action": {
                             "id": str(action.id), "expires_at": action.expires_at.isoformat()}})})
    return member, action.id, run_id, task.id


async def _clean(scope, owner_engine, tenant, member, run_id, task_id):
    async with scope(tenant) as uow:
        await uow.users.delete(member)
    await _team(owner_engine, tenant, None)
    async with tenant_session(async_sessionmaker(owner_engine), tenant) as s:        # günlük koşu sayımı ortak kurumda
        await s.execute(text("DELETE FROM runs WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": run_id})
        await s.execute(text("DELETE FROM agent_tasks WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": task_id})


@pytest.mark.parametrize("first", [AppError("assistant_unavailable", 502, "Asistan servisine ulaşılamadı"),
                                   ConnectionResetError("veritabanı bağlantısı koptu")], ids=["502", "unexpected"])
async def test_failed_resume_is_retried_and_the_write_happens_once(first, app_engine, owner_engine, tenants, urls):
    acme = tenants["acme"]["tenant"]
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    scope, sessions = pg_scope(app_engine, client)
    await _team(owner_engine, acme, "team-devam")
    store = PgPendingActions(sessions, PgAuditLog)
    member, action, run_id, task_id = await _waiting_task(scope, sessions, store, acme)
    minted = []

    async def key(tenant_id, team, slug, subject, groups, **kw):
        minted.append((subject, kw["task_id"]))
        return f"sk-{len(minted)}"
    runs, approvals = Runs(store, sessions, acme, first), ActionApprovalsService(scope)
    owner = Principal(acme, Actor.USER, OWNER, Role.MEMBER, ())
    cr = (await approvals.request(owner, action, None)).request_id
    changes = ChangeRequestsService(scope, {ChangeKind.AGENT_ACTION: approvals.apply})
    job_id = f"task-resume:{action}"
    try:
        reviewer = Principal(acme, Actor.USER, "kc-acme", Role.OWNER, ())
        assert (await changes.approve(reviewer, cr)).status == "approved" and runs.asked == []
        async with _worker(app_engine, TaskFire(scope, None, key, runs)):
            assert await (await DBOS.retrieve_workflow_async(job_id)).get_result() == "resumed"
        assert runs.writes == 1 and [a[0] for a in runs.asked] == ["sk-1", "sk-2"]
        assert {a[1] for a in runs.asked} == {run_id} and minted == [(OWNER, task_id)] * 2
        assert await TaskFire(scope, None, key, runs).resume(acme, action) == "skipped" and len(runs.asked) == 2
    finally:
        client.destroy()
        await _clean(scope, owner_engine, acme, member.id, run_id, task_id)
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM dbos.workflow_status WHERE workflow_uuid LIKE :p"),
                               {"p": f"notify:change_%:{cr}:%"})


async def test_exhausted_and_refused_resume_end_quietly(app_engine, tenants, urls, caplog):
    """Denemeler tükendi: içeriksiz log, iş biter. Karar verilmiş ya da süresi dolmuş işlem (4xx) yinelenmez."""
    acme, asked = tenants["acme"]["tenant"], []

    class Refuses:
        async def resume(self, tenant_id, action_id):
            asked.append(action_id)
            raise AppError("mcp_action_decided", 409, "gizli ayrıntı")

    async def exhausted(tenant_id, action_id):
        raise DBOSMaxStepRetriesExceeded("_resume", 6, [])
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    _, sessions = pg_scope(app_engine)
    caplog.set_level(logging.INFO, "hisar.tasks")
    async with _worker(app_engine, Refuses()) as workflows:
        for result in ("skipped", "failed"):
            job = Job(TASK_APP, TASK_QUEUE, TASK_RESUME_WORKFLOW, f"task-resume:{uuid.uuid4()}", (acme, uuid.uuid4()))
            async with tenant_session(sessions, acme) as s:
                await DbosJobs(s, client).enqueue(job)
            assert await (await DBOS.retrieve_workflow_async(job.job_id)).get_result() == result
            workflows._resume = exhausted
    client.destroy()
    assert len(asked) == 1 and {"task.resume_skipped", "task.resume_gave_up"} <= set(caplog.messages)
    assert "gizli" not in caplog.text


@pytest.mark.parametrize(("ttl", "result"), [(-1, "started"), (900, "skipped")])
async def test_an_expired_card_does_not_hold_the_next_trigger(app_engine, owner_engine, tenants, ttl, result):
    """Cevapsız kartın süresi dolunca görev sonraki tetikte çalışır; eski koşu değişmez, eski karttan yazılamaz."""
    acme, started = tenants["acme"]["tenant"], []
    scope, sessions = pg_scope(app_engine)
    await _team(owner_engine, acme, "team-devam")
    store, definition = PgPendingActions(sessions, PgAuditLog), Definition("strong", "Kart", (), 0.1, "markdown", 6)
    async with scope(acme) as uow:
        assistant = await uow.assistants.create(f"kart-{uuid.uuid4().hex[:6]}", "Kart", None, None, None,
                                                definition, None)
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE assistants SET published_version = 1 WHERE tenant_id = :t AND id = :i"),
                        {"t": acme, "i": assistant})
    member, action, run_id, task_id = await _waiting_task(scope, sessions, store, acme, assistant, ttl)

    class Starts:
        async def start(self, key, slug, text, idempotency_key=None):
            started.append(idempotency_key)
            return uuid.uuid4()

    async def key(*a, **kw):
        return "sk-1"

    async def old_run():
        async with tenant_session(sessions, acme) as s:
            return (await s.execute(text("SELECT status, required_action, updated_at FROM runs "
                                         "WHERE tenant_id = :t AND id = :i"), {"t": acme, "i": run_id})).one()
    try:
        before = await old_run()
        assert await TaskFire(scope, None, key, Starts()).fire(acme, task_id, trigger="sched-2") == result
        assert started == (["sched-2"] if result == "started" else []) and await old_run() == before
        if ttl < 0:
            with pytest.raises(AppError) as e:
                await store.decide(acme, action, OWNER, "jira", approve=True)
            assert e.value.code == "mcp_action_expired"
    finally:
        await _clean(scope, owner_engine, acme, member.id, run_id, task_id)
        async with scope(acme) as uow:
            await uow.assistants.delete(assistant)
