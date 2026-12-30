"""K8 (KAY): görev koşusunun ayrıntısı gerçek kuyruk, webhook ve Postgres'te yalnız `run_details`'te; DBOS tablolarında,
webhook gövdesinde ve `runs` satırında yok. İm, aracın modele kısaltılarak giden hata metninin sonunda: ayrıntıdan başka
yerde görülmesi sızıntıdır."""
import asyncio
import uuid
from dataclasses import replace

from dbos import DBOS
from sqlalchemy import text

from hisar_core import durable
from hisar_core.db import tenant_session
from hisar_core.jobs import Queue
from hisar_core.processes import RUNS_APP, WEBHOOK_APP
from modules.harness.adapters.pg_run_details import PgRunDetails
from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.adapters.pg_runs import PgRunStore
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.contract import RUNS_QUEUE, WEBHOOK_QUEUE
from modules.harness.services.code_session import drain
from modules.harness.services.run_service import RunService
from modules.harness.services.webhook_service import WebhookDeliverer, WebhookNotifier
from modules.harness.workflows.runs import RunWorkflows
from modules.harness.workflows.webhook import WebhookWorkflows
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_users import PgUserRepository
from tests.db.test_run_detail_store_db import person  # noqa: F401 — fikstür
from tests.db.test_run_details_db import sessions  # noqa: F401 — fikstür
from tests.db.test_workflows import DEFAULTS, client, running  # noqa: F401 — `client` fikstür
from tests.modules.harness import test_mcp_write as mcp
from tests.modules.harness.run_detail_kit import Masker, recording
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_runs import CRYPTO, Limits
from tests.workflow_instances import fresh

MARK = "ayrintiimi4711"


class Failing(mcp.Client):
    async def call(self, caller, name, arguments, per_user=False):
        return "u" * 400 + f" {MARK}", True


class Sender:
    def __init__(self, run):
        self.bodies, self.run, self.delivered = [], run, asyncio.Event()

    async def post(self, url, body, headers):
        self.bodies.append(str(body))
        if self.run in self.bodies[-1]:
            self.delivered.set()
        return True, None

    async def aclose(self):
        pass


async def dbos_rows(owner_engine, needle):
    """İmin geçtiği DBOS tabloları (şemanın bütün tabloları, satırın bütünü)."""
    async with owner_engine.connect() as conn:
        tables = (await conn.execute(text("SELECT table_name FROM information_schema.tables "
                                          "WHERE table_schema = 'dbos' AND table_type = 'BASE TABLE'"))).scalars().all()
        return [t for t in tables if (await conn.execute(
            text(f'SELECT count(*) FROM dbos."{t}" x WHERE x::text LIKE :n'), {"n": f"%{needle}%"})).scalar()]


async def test_detail_is_only_in_its_table(app_engine, owner_engine, client, sessions, tenants, person):  # noqa: F811
    acme = tenants["acme"]["tenant"]
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE tenant_webhooks SET status = 'active', failures = 0 WHERE tenant_id = :t"),
                        {"t": acme})
    caller = replace(mcp.PORTAL, tenant_id=acme, user=person, purpose="task", task_id=str(uuid.uuid4()))
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}, "c1"), answer("Olmadı."))
    runner = mcp.runner(model, client=Failing())
    recording(runner, Masker(), PgRunDetails(sessions, PgUserRepository))
    runner._run_log = PgRunLog(sessions)
    hooks = PgWebhooks(sessions, PgAuditLog, client)

    async def authenticate(key):
        return caller
    service = RunService(PgRunStore(sessions, client, PgIdempotency), runner.handle, Limits(), None, CRYPTO,
                         WebhookNotifier(hooks).run_changed, authenticate)
    await durable.launch(RUNS_APP, app_engine, [Queue(RUNS_QUEUE, worker_concurrency=1, partition_concurrency=1)],
                         instances=[fresh(RunWorkflows, lambda: service)])
    try:
        run = uuid.UUID((await service.start(caller, {"model": mcp.ask()["model"], "input": "Bak",
                                                      "background": True})).run["id"])
        (job,) = [w.workflow_id for w in await DBOS.list_workflows_async() if str(run) in str(w.input)]
        async with asyncio.timeout(30):
            assert await (await DBOS.retrieve_workflow_async(job)).get_result() == "completed"
        await drain()
    finally:
        await durable.shutdown()
    sender = Sender(str(run))
    deliverer = WebhookDeliverer(PgWebhooks(sessions, PgAuditLog), sender, PgTenantLimits(sessions, DEFAULTS))
    async with running(WEBHOOK_APP, app_engine, WEBHOOK_QUEUE, fresh(WebhookWorkflows, deliverer, client)):
        await asyncio.wait_for(sender.delivered.wait(), 30)
    async with tenant_session(sessions, acme) as s:
        details, row = (await s.execute(text(
            "SELECT d.steps::text, r::text FROM runs r JOIN run_details d ON d.run_id = r.id WHERE r.id = :r"),
            {"r": run})).one()
        queued = (await s.execute(text("SELECT string_agg(payload::text, ' ') FROM webhook_deliveries"))).scalar()
    assert MARK in details                                                        # ayrıntı gerçekten yazıldı
    for place in (row, queued, *sender.bodies):
        assert MARK not in place and "hisar_detail" not in place
    assert str(run) in queued and await dbos_rows(owner_engine, str(run))         # taranan yerler bu koşununki
    assert await dbos_rows(owner_engine, MARK) == [] and await dbos_rows(owner_engine, "hisar_detail") == []
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("DELETE FROM runs WHERE id = :r"), {"r": run})
