"""OT O1 gerçek SQL: görev kaydı, görevin koşuları (`runs.task_id`, kanal task) — geçmiş, son durumlar, bugünkü
koşu sayısı; kiracı ayrımı (RLS)."""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.pg_tasks import PgTaskRepository
from modules.harness.domain.tasks import TaskDraft


async def test_task_history_and_counts(app_engine, tenants):
    import uuid
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgTaskRepository(s, acme)
        task = await repo.create(TaskDraft("Özet", uuid.uuid4(), "Özetle", "0 8 * * *", "always"), "kc-1")
        for i, (status, out) in enumerate((("error", None), ("success", '{"text": "3 açık kart", "steps": [{"tool": "x"}, '
                                                    '{"tool": "mcp:Jira/transition", "auto": true}]}'))):
            # işlem içinde now() sabit: koşular görevin oluşturulmasından sonra
            await s.execute(text("""INSERT INTO runs (tenant_id, status, channel, model, task_id, output, created_at)
                                    VALUES (:t, :st, 'task', 'assistant:x', :task, CAST(:o AS jsonb),
                                            now() + make_interval(secs => :i + 1))"""),
                            {"t": acme, "st": status, "task": task.id, "o": out, "i": i})
        assert sorted(await repo.recent_statuses(task.id, 3)) == ["error", "success"]      # açılıştan beri
        assert await repo.runs_today("Europe/Istanbul") == 2
        history = await repo.history(task.id, 10)
        done = next(r for r in history if r.status == "completed")
        assert done.answer == "3 açık kart" and done.steps == 2
        assert done.auto == ("mcp:Jira/transition",)                      # OT O3: "kendisi yaptı"
        assert {r.status for r in history} == {"completed", "failed"}
        assert task.last_run_status is None
        last = (await s.execute(text("SELECT id FROM runs WHERE tenant_id = :t AND task_id = :task AND status = 'error'"),
                                {"t": acme, "task": task.id})).scalar_one()
        await repo.record_fire(task.id, last)
        assert (await repo.get(task.id)).last_run_status == "failed"           # listede son koşunun durumu
        assert (await repo.get(task.id)).last_error_code is None
        assert (await repo.get(task.id)).failure_streak == 0                    # hatadan sonra başarılı koşu var
        for _ in range(2):
            await s.execute(text("""INSERT INTO runs (tenant_id, status, channel, model, task_id, error_code,
                                    created_at) VALUES (:t, 'error', 'task', 'assistant:x', :task, 'quota_exceeded',
                                    now() + interval '1 minute')"""), {"t": acme, "task": task.id})
        assert (await repo.get(task.id)).failure_streak == 2
        assert await repo.recent_statuses(task.id, 3) == ["error", "error", "success"]
        await s.execute(text("UPDATE agent_tasks SET updated_at = now() + interval '2 minutes' WHERE id = :i"),
                        {"i": task.id})                         # "Başlat" (set_enabled) bu koşulardan sonra: seri sıfır
        assert (await repo.get(task.id)).failure_streak == 0 and await repo.recent_statuses(task.id, 3) == []
        assert [x.last_run_status for x in await repo.all() if x.id == task.id] == ["failed"]
        await repo.set_enabled(task.id, enabled=False, reason="Durdu")
        assert (await repo.get(task.id)).paused_reason == "Durdu"
    async with tenant_session(sessions, globex) as s:
        other = PgTaskRepository(s, globex)
        assert await other.get(task.id) is None and await other.history(task.id, 10) == []      # RLS


async def test_result_email_flag_answer_reader_and_notice(app_engine, owner_engine, tenants, urls):
    """TB3: `email_result` kaydedilir; cevap okuyucu yalnızca o görevin başarılı koşusunu döner; tamamlanan koşu
    sıradan bildirim yerine sonuç işini kuyruğa koyar (iş yalnızca kimlik taşır)."""
    import uuid
    from datetime import UTC, datetime

    from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
    from hisar_core.durable import make_client
    from modules.harness.adapters.pg_task_notices import PgTaskNotices
    from modules.harness.domain.run import Run

    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgTaskRepository(s, acme)
        task = await repo.create(TaskDraft("Sonuç", uuid.uuid4(), "Özetle", "0 8 * * *", "none", 0, True), "kc-son")
        assert task.email_result and (await repo.get(task.id)).email_result
        ok, bad = uuid.uuid4(), uuid.uuid4()
        for rid, status, out in ((ok, "success", '{"text": "Özet hazır"}'), (bad, "error", '{"text": "yarım"}')):
            await s.execute(text("""INSERT INTO runs (tenant_id, id, status, channel, model, task_id, output)
                                    VALUES (:t, :i, :st, 'task', 'assistant:x', :task, CAST(:o AS jsonb))"""),
                            {"t": acme, "i": rid, "st": status, "task": task.id, "o": out})
        assert await repo.run_answer(task.id, ok) == "Özet hazır"
        assert await repo.run_answer(task.id, bad) is None and await repo.run_answer(uuid.uuid4(), ok) is None
    client = make_client(urls["app"], instances=WORKFLOW_CLASSES)
    now = datetime.now(UTC)
    await PgTaskNotices(sessions, client).finished(
        Run(ok, acme, "k", "a", "assistant:x", "completed", {}, None, None, None, now, now, True, None, task.id))
    client.destroy()
    async with owner_engine.connect() as conn:
        ids = (await conn.execute(text("SELECT workflow_uuid FROM dbos.workflow_status WHERE workflow_uuid LIKE :p"),
                                  {"p": f"notify:task_%:{task.id}:%"})).scalars().all()
    assert ids == [f"notify:task_result:{task.id}:{ok}:kc-son:"]


async def test_task_threads_reset_and_delete(app_engine, tenants):
    """AM2: görevin eski ortak thread'i (thread = görev) asistan değişince gider; koşuların kendi thread'leri (koşu
    dökümü) kalır, görev silinince onlar da gider. Başka görevin ve başka kurumun thread'ine dokunulmaz."""
    import uuid
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    other_run_thread = uuid.uuid4()
    async with tenant_session(sessions, acme) as s:
        repo = PgTaskRepository(s, acme)
        task = await repo.create(TaskDraft("Özet", uuid.uuid4(), "Özetle", "0 8 * * *", "always"), "kc-1")
        run_thread = uuid.uuid5(task.id, "koşu-1")
        for th, owner in ((run_thread, task.id), (other_run_thread, uuid.uuid4())):
            await s.execute(text("""INSERT INTO runs (tenant_id, status, channel, model, task_id, thread_id)
                                    VALUES (:t, 'success', 'task', 'assistant:x', :task, :th)"""),
                            {"t": acme, "task": owner, "th": th})
        for th in (task.id, run_thread, other_run_thread):
            await s.execute(text("""INSERT INTO checkpoints (tenant_id, thread_id, checkpoint_id, checkpoint)
                                    VALUES (:t, :th, '1', '{}')"""), {"t": acme, "th": str(th)})
    async with tenant_session(sessions, globex) as s:
        # birincil anahtarda kiracı yok (paketin şeması): başka kurumun satırı ayrı checkpoint kimliğiyle
        await s.execute(text("""INSERT INTO checkpoints (tenant_id, thread_id, checkpoint_id, checkpoint)
                                VALUES (:t, :th, '2', '{}')"""), {"t": globex, "th": str(run_thread)})

    async def left(tenant) -> set[str]:
        async with tenant_session(sessions, tenant) as s:
            return set((await s.execute(text("SELECT thread_id FROM checkpoints WHERE tenant_id = :t"),
                                        {"t": tenant})).scalars())
    async with tenant_session(sessions, acme) as s:
        await PgTaskRepository(s, acme).reset_thread(task.id)
    assert {str(run_thread), str(other_run_thread)} <= await left(acme) and str(task.id) not in await left(acme)
    async with tenant_session(sessions, acme) as s:
        await PgTaskRepository(s, acme).delete(task.id)
    assert str(run_thread) not in await left(acme) and str(other_run_thread) in await left(acme)
    assert str(run_thread) in await left(globex)


async def test_task_schedules_move_to_the_current_queue_and_keep_their_state(urls):
    """K6 (ADR-096): kuyruk adı "tasks" → `harness.tasks`; kayıtlı görev zamanlaması portal-api açılışında yeni
    kuyruğa taşınır, duraklı kalan duraklı kalır (apply_schedules durumu korur). Yeniden uygulanabilir."""
    import uuid

    from hisar_core.durable import make_client
    from modules.harness.adapters.dbos_task_scheduler import DbosTaskScheduler
    from modules.harness.contract import TASK_APP, TASK_QUEUE, TASK_WORKFLOW
    from modules.harness.domain.tasks import schedule_name

    client = make_client(urls["app"])
    tasks = {uuid.uuid4(): "ACTIVE", uuid.uuid4(): "PAUSED"}
    names = [schedule_name(t) for t in tasks]
    try:
        for task_id, status in tasks.items():              # eski kuyrukta (bugünkü kayıt biçimi)
            await client.create_schedule_async(schedule_name=schedule_name(task_id), workflow_name=TASK_WORKFLOW,
                                               schedule="0 8 * * *", context={"task_id": str(task_id)},
                                               cron_timezone="Europe/Istanbul", queue_name="tasks",
                                               application_name=TASK_APP)
            if status == "PAUSED":
                client.pause_schedule(schedule_name(task_id))
        scheduler = DbosTaskScheduler(client)
        assert await scheduler.repoint_queue() >= len(tasks)
        rows = {s["schedule_name"]: s for s in await client.list_schedules_async(schedule_name_prefix=names)}
        assert {n: (rows[n]["queue_name"], rows[n]["status"]) for n in names} == {
            schedule_name(t): (TASK_QUEUE, status) for t, status in tasks.items()}
        assert rows[names[0]]["cron_timezone"] == "Europe/Istanbul" and rows[names[0]]["schedule"] == "0 8 * * *"
        assert await scheduler.repoint_queue() == 0
    finally:
        for name in names:
            client.delete_schedule(name)
        client.destroy()


async def test_trigger_recovered_after_a_crash_opens_one_run(app_engine, owner_engine, tenants, urls):
    """CY2 K1, gerçek DBOS: koşu açıldı, adım kaydedilmeden süreç düştü. Kurtarılan iş akışı aynı kimlikle gelir;
    koşu servisi (yeni görev anahtarıyla) ilk koşuyu döner."""
    import uuid
    from dataclasses import replace

    from dbos import DBOS

    from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
    from hisar_core import durable
    from hisar_core.durable import DbosJobs
    from hisar_core.jobs import Queue
    from modules.harness.adapters.pg_runs import PgRunStore
    from modules.harness.contract import TASK_APP, TASK_QUEUE
    from modules.harness.services.run_service import RunService
    from modules.harness.services.tasks import task_job
    from modules.harness.workflows.tasks import TaskWorkflows
    from modules.platform.adapters.pg_idempotency import PgIdempotency
    from tests.modules.harness.test_runs import CRYPTO, PORTAL, Limits
    from tests.workflow_instances import fresh

    acme, task_id = tenants["acme"]["tenant"], uuid.uuid4()
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    service = RunService(PgRunStore(sessions, client, PgIdempotency), None, Limits(), None, CRYPTO, None, None, object())
    opened = []

    class Fire:
        async def fire(self, tenant_id, task, level, event_id, trigger):
            caller = replace(PORTAL, tenant_id=tenant_id, purpose="task", task_id=str(task), key=f"sk-{len(opened)}")
            out = await service.start(caller, {"model": "assistant:x", "input": "Özetle", "background": True}, trigger)
            opened.append((trigger, out.run["id"]))
            return "started"

    job = task_job(acme, task_id)
    async with tenant_session(sessions, acme) as s:
        await DbosJobs(s, client).enqueue(job)
    for _ in range(2):
        await durable.launch(TASK_APP, app_engine, [Queue(TASK_QUEUE, worker_concurrency=1)],
                             instances=[fresh(TaskWorkflows, Fire())])
        try:
            assert await (await DBOS.retrieve_workflow_async(job.job_id)).get_result() == "started"
        finally:
            await durable.shutdown()
        async with owner_engine.begin() as conn:                       # adımın kaydı hiç yazılmamış gibi
            await conn.execute(text("DELETE FROM dbos.operation_outputs WHERE workflow_uuid = :i"), {"i": job.job_id})
            await conn.execute(text("UPDATE dbos.workflow_status SET status = 'PENDING', output = NULL "
                                    "WHERE workflow_uuid = :i"), {"i": job.job_id})
    async with owner_engine.begin() as conn:
        await conn.execute(text("UPDATE dbos.workflow_status SET status = 'SUCCESS' WHERE workflow_uuid = :i"),
                           {"i": job.job_id})
    client.destroy()
    assert len(opened) == 2 and len(set(opened)) == 1 and opened[0][0] == job.job_id
    async with tenant_session(sessions, acme) as s:
        assert (await s.execute(text("SELECT count(*) FROM runs WHERE tenant_id = :t AND task_id = :i"),
                                {"t": acme, "i": task_id})).scalar_one() == 1
