"""OT O3 gerçek SQL: onaysız yazma kaydı — koşu / gün bütçesi, aynı işlemin tekrarı, üst üste hatada kademe 2'ye
iniş (neden, denetim); argüman saklanmaz, yalnızca özet; kiracı ayrımı (RLS)."""
import uuid
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.harness.adapters.pg_action_approvals import PgActionApprovals
from modules.harness.adapters.pg_task_autonomy import PgTaskAutonomy
from modules.harness.adapters.pg_tasks import PgTaskRepository
from modules.harness.domain.four_eyes import ActionStatus, FourEyesAction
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

    assert await store.finish(acme, task.id, first, ok=False, failures_to_lower=2, answer_s=30) is False                    # tek hata: inmez
    assert await store.blocked(acme, task.id, uuid.uuid4(), a, 5, 50, 24) is None           # başarısız tekrar sayılmaz
    third = await store.record(acme, task.id, uuid.uuid4(), "jira", "transition", a, "kc-1", "jira-asistani")
    assert await store.finish(acme, task.id, third, ok=False, failures_to_lower=2, answer_s=30) is True                     # ikinci hata: kademe 2
    async with tenant_session(sessions, acme) as s:
        lowered = await PgTaskRepository(s, acme).get(task.id)
        audit = (await s.execute(text("SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r"),
                                 {"t": acme, "r": str(task.id)})).scalars().all()
        stored = (await s.execute(text("SELECT args_hash FROM task_auto_writes WHERE task_id = :i"),
                                  {"i": task.id})).scalars().all()
    assert lowered.level == 2 and lowered.lowered_reason
    assert audit.count("task.auto_write") == 3 and "task.level_lowered" in audit
    assert all(len(h) == 64 for h in stored)                                              # argüman yok, özet
    assert await store.finish(acme, task.id, third, ok=False, failures_to_lower=2, answer_s=30) is False                    # zaten inmiş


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
    await store.finish(acme, task.id, first, ok=False, failures_to_lower=5, answer_s=30)
    await store.record(acme, task.id, run, "jira", "t", "b" * 64, "kc-hafta", "x")
    async with tenant_session(sessions, acme) as s:
        repo = PgTaskRepository(s, acme)
        assert await repo.weekly("kc-hafta", 30) == [("kc-hafta", 2, 1, 1)]        # sonuçsuz yeni satır: sürüyor
        assert (await repo.autonomy_history(task.id, 7, 30))[2:] == (2, 1)
    await _age(sessions, acme, run)
    async with tenant_session(sessions, acme) as s:                                  # araç süresi geçti: cevap gelmedi
        repo = PgTaskRepository(s, acme)
        assert await repo.weekly("kc-hafta", 30) == [("kc-hafta", 2, 2, 1)]
        assert (await repo.autonomy_history(task.id, 7, 30))[2:] == (2, 2)


async def _age(sessions, tenant, run, seconds=60):
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("UPDATE task_auto_writes SET created_at = created_at - make_interval(secs => :n) "
                             "WHERE tenant_id = :t AND run_id = :r"), {"t": tenant, "r": run, "n": seconds})


async def _clean(sessions, tenant, task):
    """Kurumun sayımları başka testte: görevin koşuları ve (görevle birlikte) yazmaları gider."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("DELETE FROM runs WHERE tenant_id = :t AND task_id = :i"), {"t": tenant, "i": task})
        await s.execute(text("DELETE FROM agent_tasks WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": task})


async def _now(sessions, tenant):
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text("SELECT now()"))).scalar_one()


async def test_unanswered_writes_lower_the_task_but_running_ones_do_not(app_engine, tenants):
    """Fren (CY2 G4): cevap gelmeyen yazma kendisi hemen, sonuçsuz kalmış eskisi süresi dolunca sayılır; süren paralel
    yazma sayılmaz."""
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = PgTaskAutonomy(sessions, PgAuditLog, None)

    async def task_with(old_seconds):
        async with tenant_session(sessions, acme) as s:
            task = await PgTaskRepository(s, acme).create(
                TaskDraft("Fren", uuid.uuid4(), "x", "0 8 * * *", "none", 2), "kc-fren")
            await PgTaskRepository(s, acme).set_level(task.id, 3)
        old, run = uuid.uuid4(), uuid.uuid4()
        await store.record(acme, task.id, old, "jira", "t", "a" * 64, "kc-fren", "x")
        await _age(sessions, acme, old, old_seconds)
        lost = await store.record(acme, task.id, run, "jira", "t", "b" * 64, "kc-fren", "x")
        return await store.finish(acme, task.id, lost, ok=None, failures_to_lower=2, answer_s=30)

    assert await task_with(5) is False
    assert await task_with(60) is True


async def test_unanswered_write_is_found_by_run_and_tool_or_by_the_same_operation(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        task = (await PgTaskRepository(s, acme).create(
            TaskDraft("Cevapsız", uuid.uuid4(), "x", "0 8 * * *", "none", 2), "kc-c")).id
    store, run, a, b = PgTaskAutonomy(sessions, PgAuditLog, None), uuid.uuid4(), "a" * 64, "b" * 64
    before = await _now(sessions, acme)
    first = await store.record(acme, task, run, "jira", "t", a, "kc-c", "x")
    after = await _now(sessions, acme)

    async def lost(digest=b, since=after, tenant=acme, run_id=run, tool="t"):
        return await store.unknown(tenant, task, run_id, "jira", tool, digest, 24, since)

    assert await lost()                                                  # kurtarılan koşu: aynı araç, başka argüman
    assert not await lost(since=before)                                  # bu yürütmenin süren paralel yazması
    assert await lost(a, since=before, run_id=uuid.uuid4())              # başka koşuda aynı işlem
    assert not (await lost(run_id=uuid.uuid4()) or await lost(tool="u") or await lost(tenant=globex))
    assert await store.recorded(acme, task, run, a, after) == "no_reply"
    assert await store.recorded(acme, task, run, a, before) is None and await store.recorded(
        acme, task, run, b, after) is None and await store.recorded(globex, task, run, a, after) is None
    for ok, outcome in ((True, "done"), (False, "error")):
        await store.finish(acme, task, first, ok=ok, failures_to_lower=9, answer_s=30)
        assert await store.recorded(acme, task, run, a, after) == outcome and not await lost()
    await _clean(sessions, acme, task)


async def test_second_approver_sees_the_unanswered_write_of_the_task(app_engine, tenants):
    """İkinci onay isteğinin uyarısı (CY2 Y3): görevin cevapsız yazması; süresi dolmuş ya da sonuçlanmış satır değil."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    run, thread, args = uuid.uuid4(), uuid.uuid4(), {"issue": "SCRUM-1"}      # görev koşusunun thread'i ayrıdır
    async with tenant_session(sessions, acme) as s:
        task = (await PgTaskRepository(s, acme).create(
            TaskDraft("İkinci", uuid.uuid4(), "x", "0 8 * * *", "none", 2), "kc-i")).id
        await s.execute(text("INSERT INTO runs (id, tenant_id, status, channel, model, task_id, thread_id) "
                             "VALUES (:i, :t, 'interrupted', 'task', 'assistant:x', :task, :th)"),
                        {"i": run, "t": acme, "task": task, "th": thread})
    action = FourEyesAction(uuid.uuid4(), "kc-i", "x", "jira", "t", args, ActionStatus.PENDING, datetime.now(UTC),
                            str(thread), True, (), None, None, None)

    async def warned(tenant=acme, **changes):
        async with tenant_session(sessions, tenant) as s:
            return await PgActionApprovals(s, tenant).unknown_before(replace(action, **changes), 24)

    store, other = PgTaskAutonomy(sessions, PgAuditLog, None), {"issue": "SCRUM-2"}
    assert not await warned()
    mine = await store.record(acme, task, run, "jira", "t", write_digest("jira", "t", other), "kc-i", "x")
    assert await warned() and not await warned(tool="u") and not await warned(globex)
    assert not await warned(thread_id=str(uuid.uuid4()))
    await store.finish(acme, task, mine, ok=True, failures_to_lower=9, answer_s=30)
    assert not await warned()
    before = await store.record(acme, task, uuid.uuid4(), "jira", "t", write_digest("jira", "t", args), "kc-i", "x")
    assert await warned()                                                   # önceki koşuda aynı işlem
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE task_auto_writes SET created_at = now() - interval '2 days' WHERE id = :i"),
                        {"i": before})
    assert not await warned()
    await _clean(sessions, acme, task)
