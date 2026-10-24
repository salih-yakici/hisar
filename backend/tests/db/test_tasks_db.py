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
        for status, out in (("error", None), ("success", '{"text": "3 açık kart", "steps": [{"tool": "x"}, '
                                                    '{"tool": "mcp:Jira/transition", "auto": true}]}')):
            await s.execute(text("""INSERT INTO runs (tenant_id, status, channel, model, task_id, output)
                                    VALUES (:t, :st, 'task', 'assistant:x', :task, CAST(:o AS jsonb))"""),
                            {"t": acme, "st": status, "task": task.id, "o": out})
        assert sorted(await repo.recent_statuses(task.id, 3)) == ["error", "success"]
        assert await repo.runs_today() == 2
        history = await repo.history(task.id, 10)
        done = next(r for r in history if r.status == "completed")
        assert done.answer == "3 açık kart" and done.steps == 2
        assert done.auto == ("mcp:Jira/transition",)                      # OT O3: "kendisi yaptı"
        assert {r.status for r in history} == {"completed", "failed"}
        await repo.set_enabled(task.id, False, "Durdu")
        assert (await repo.get(task.id)).paused_reason == "Durdu"
    async with tenant_session(sessions, globex) as s:
        other = PgTaskRepository(s, globex)
        assert await other.get(task.id) is None and await other.history(task.id, 10) == []      # RLS


async def test_result_email_flag_answer_reader_and_notice(app_engine, owner_engine, tenants, urls):
    """TB3: `email_result` kaydedilir; cevap okuyucu yalnızca o görevin başarılı koşusunu döner; tamamlanan koşu
    sıradan bildirim yerine sonuç işini kuyruğa koyar (iş yalnızca kimlik taşır)."""
    import uuid
    from datetime import UTC, datetime

    from hisar_core.durable import make_client
    from modules.harness.adapters.task_notices_db import DbTaskNotices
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
    client = make_client(urls["app"])
    now = datetime.now(UTC)
    await DbTaskNotices(sessions, client).finished(
        Run(ok, acme, "k", "a", "assistant:x", "completed", {}, None, None, None, now, now, True, None, task.id))
    client.destroy()
    async with owner_engine.connect() as conn:
        ids = (await conn.execute(text("SELECT workflow_uuid FROM dbos.workflow_status WHERE workflow_uuid LIKE :p"),
                                  {"p": f"notify:task_%:{task.id}:%"})).scalars().all()
    assert ids == [f"notify:task_result:{task.id}:{ok}:kc-son:"]
