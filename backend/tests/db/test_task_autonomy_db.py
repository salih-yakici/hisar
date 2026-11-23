"""OT O3 gerçek SQL: onaysız yazma kaydı — koşu / gün bütçesi, aynı işlemin tekrarı, üst üste hatada kademe 2'ye
iniş (neden, denetim); argüman saklanmaz, yalnızca özet; kiracı ayrımı (RLS)."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.harness.adapters.pg_task_autonomy import PgTaskAutonomy
from modules.harness.adapters.pg_tasks import PgTaskRepository
from modules.harness.domain.tasks import TaskDraft, write_digest
from modules.platform.adapters.pg_audit import PgAuditLog


async def test_budget_dedupe_and_lowering(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        task = await PgTaskRepository(s, acme).create(
            TaskDraft("Kapat", uuid.uuid4(), "Kartı kapat", "0 8 * * *", "none", 2), "kc-1")
        await PgTaskRepository(s, acme).set_level(task.id, 3)
    store, run = PgTaskAutonomy(sessions, PgAuditLog, None), uuid.uuid4()
    a = write_digest("jira", "transition", {"issue": "SCRUM-1", "to": "Done"})
    b = write_digest("jira", "transition", {"to": "Done", "issue": "SCRUM-2"})
    assert a == write_digest("jira", "transition", {"to": "Done", "issue": "SCRUM-1"})      # anahtar sırası önemsiz
    assert await store.blocked(acme, task.id, run, a, 2, 50, 24) is None
    first = await store.record(acme, task.id, run, "jira", "transition", a, "kc-1", "jira-asistani")
    assert await store.blocked(acme, task.id, run, a, 2, 50, 24) == "duplicate"          # aynı işlem 24 saatte
    await store.record(acme, task.id, run, "jira", "transition", b, "kc-1", "jira-asistani")
    assert await store.blocked(acme, task.id, run, write_digest("j", "t", {}), 2, 50, 24) == "over_run"
    assert await store.blocked(acme, task.id, uuid.uuid4(), write_digest("j", "t", {}), 5, 2, 24) == "over_day"
    async with tenant_session(sessions, globex) as s:                                      # RLS
        assert (await s.execute(text("SELECT count(*) FROM task_auto_writes WHERE task_id = :i"),
                                {"i": task.id})).scalar_one() == 0

    assert await store.finish(acme, task.id, first, ok=False, failures_to_lower=2) is False                    # tek hata: inmez
    assert await store.blocked(acme, task.id, uuid.uuid4(), a, 5, 50, 24) is None           # başarısız tekrar sayılmaz
    third = await store.record(acme, task.id, uuid.uuid4(), "jira", "transition", a, "kc-1", "jira-asistani")
    assert await store.finish(acme, task.id, third, ok=False, failures_to_lower=2) is True                     # ikinci hata: kademe 2
    async with tenant_session(sessions, acme) as s:
        lowered = await PgTaskRepository(s, acme).get(task.id)
        audit = (await s.execute(text("SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r"),
                                 {"t": acme, "r": str(task.id)})).scalars().all()
        stored = (await s.execute(text("SELECT args_hash FROM task_auto_writes WHERE task_id = :i"),
                                  {"i": task.id})).scalars().all()
    assert lowered.level == 2 and lowered.lowered_reason
    assert audit.count("task.auto_write") == 3 and "task.level_lowered" in audit
    assert all(len(h) == 64 for h in stored)                                              # argüman yok, özet
    assert await store.finish(acme, task.id, third, ok=False, failures_to_lower=2) is False                    # zaten inmiş


async def test_task_autonomy_change_request_is_stored(app_engine, tenants):
    """Dört göz isteğinin türü veritabanı kısıtında (göç 0067): sahte depo kısıtı görmez, burada gerçek SQL."""
    from modules.platform.adapters.pg_approvals import PgApprovals
    from modules.platform.contract import Proposal

    class Jobs:
        async def enqueue(self, job):
            pass

    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        pending = await PgApprovals(s, acme, Jobs(), PgAuditLog(s, acme)).propose(
            "kc-1", Proposal("task_autonomy", str(uuid.uuid4()), "Görev", {"task_id": "x"}, "f" * 32))
    assert pending.request.kind == "task_autonomy" and pending.request.status == "pending"
    target = pending.request.target_ref
    async with tenant_session(sessions, acme) as s:                       # aynı hedefte bekleyen: tekil dizin
        approvals = PgApprovals(s, acme, Jobs(), PgAuditLog(s, acme))
        with pytest.raises(AppError) as exc:
            await approvals.propose("kc-1", Proposal("task_autonomy", target, "Görev", {}, "f" * 32))
        assert exc.value.code == "change_request_exists"
    with pytest.raises(IntegrityError):                                    # başka bütünlük hatası gizlenmez
        async with tenant_session(sessions, acme) as s:
            await PgApprovals(s, acme, Jobs(), PgAuditLog(s, acme)).propose(
                "kc-1", Proposal("bilinmeyen_tur", str(uuid.uuid4()), "X", {}, "f" * 32))


async def test_budget_and_awaiting_always_notify_owner(app_engine, owner_engine, tenants, urls):
    """OT O4: bütçeye takılan görev koşusu (LiteLLM `budget_exceeded`) bildirim tercihi "hiç" olsa da sahibine gider;
    sıradan başarısızlık "hiç"te gitmez. İş yalnızca kimlik taşır."""
    from dataclasses import replace as dc_replace
    from datetime import UTC, datetime

    from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
    from hisar_core.durable import make_client
    from modules.harness.adapters.pg_task_notices import PgTaskNotices
    from modules.harness.domain.run import Run

    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        task = await PgTaskRepository(s, acme).create(
            TaskDraft("Bütçe", uuid.uuid4(), "Özetle", "0 8 * * *", "none"), "kc-butce")
    client = make_client(urls["app"], instances=WORKFLOW_CLASSES)
    now = datetime.now(UTC)
    run = Run(uuid.uuid4(), acme, "k", "a", "assistant:x", "failed", {}, None, None, "budget_exceeded", now, now,
              True, None, task.id)
    notices = PgTaskNotices(sessions, client)
    await notices.finished(run)
    await notices.finished(dc_replace(run, id=uuid.uuid4(), error_code="tool_error"))
    client.destroy()
    async with owner_engine.connect() as conn:
        ids = (await conn.execute(text("SELECT workflow_uuid FROM dbos.workflow_status WHERE workflow_uuid LIKE :p"),
                                  {"p": f"notify:task_run:{task.id}:%"})).scalars().all()
    assert len(ids) == 1 and ":budget:kc-butce" in ids[0]


async def test_weekly_counts_per_owner(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgTaskRepository(s, acme)
        task = await repo.create(TaskDraft("Hafta", uuid.uuid4(), "x", "0 8 * * *", "none", 2), "kc-hafta")
        await repo.set_level(task.id, 3)
        await repo.set_level(task.id, 2, "iniş")
    store, run = PgTaskAutonomy(sessions, PgAuditLog, None), uuid.uuid4()
    first = await store.record(acme, task.id, run, "jira", "t", "a" * 64, "kc-hafta", "x")
    await store.finish(acme, task.id, first, ok=False, failures_to_lower=5)
    await store.record(acme, task.id, run, "jira", "t", "b" * 64, "kc-hafta", "x")
    async with tenant_session(sessions, acme) as s:
        assert await PgTaskRepository(s, acme).weekly("kc-hafta") == [("kc-hafta", 2, 1, 1)]
