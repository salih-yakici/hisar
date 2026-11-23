"""DBOS altyapısı (H17 adım 2, ANAYASA §2 altyapı tabloları, §8): iş verisiyle aynı transaction'da kuyruğa girer,
iş akışının veritabanı işi kiracı bağlamında koşar, DBOS'ta yalnızca kimlik saklanır."""
import asyncio
import json
import logging
import uuid

import pytest
from dbos import DBOS, DBOSConfiguredInstance
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core import durable as jobs
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, datasource
from hisar_core.jobs import Job, Queue
from tests.workflow_instances import fresh

APP = "hisar-deneme"
QUEUE = "deneme"
WORKFLOW, WORKFLOW_CLASS = "deneme.belge_say", "deneme.sayim"


@datasource.transaction
async def _count_documents(tenant_id: str) -> int:
    s = datasource.session()
    return (await s.execute(text("SELECT count(*) FROM documents"))).scalar_one()


@DBOS.dbos_class(class_name=WORKFLOW_CLASS)
class CountJobs(DBOSConfiguredInstance):
    def __init__(self) -> None:
        super().__init__(jobs.INSTANCE_NAME)

    @DBOS.workflow(name=WORKFLOW)
    async def count_documents(self, tenant_id: str) -> int:
        logging.getLogger("hisar.deneme").info("deneme.sayim")
        return await _count_documents(tenant_id)


@pytest.fixture(scope="module")
async def dbos(urls, app_engine):
    await jobs.launch(APP, app_engine, [Queue(QUEUE, worker_concurrency=2)], instances=[fresh(CountJobs)])
    client = jobs.make_client(urls["app"], instances={WORKFLOW: WORKFLOW_CLASS})
    yield client
    client.destroy()
    await jobs.shutdown()


def _job(tenant, job_id: str) -> Job:
    return Job(app=APP, queue=QUEUE, workflow=WORKFLOW, job_id=job_id, args=(tenant,))


async def _status(owner_engine, job_id: str):
    async with owner_engine.connect() as conn:
        return (await conn.execute(text(
            "SELECT s.status, s.serialization, i.inputs FROM dbos.workflow_status s "
            "LEFT JOIN dbos.workflow_input i USING (workflow_uuid) WHERE s.workflow_uuid = :id"),
            {"id": job_id})).first()


async def _documents_seen(app_sessions, tenant) -> int:
    async with tenant_session(app_sessions, tenant) as s:
        return (await s.execute(text("SELECT count(*) FROM documents"))).scalar_one()


async def test_job_commits_with_data_and_runs_in_its_tenant(dbos, app_sessions, owner_engine, tenants, caplog):
    caplog.handler.addFilter(jobs._workflow_id_filter)       # launch kök handler'lara takar; caplog sonradan gelir
    caplog.set_level(logging.INFO, "hisar.deneme")
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    ids = {acme: f"deneme:{uuid.uuid4()}", globex: f"deneme:{uuid.uuid4()}"}
    for tenant, job_id in ids.items():
        async with tenant_session(app_sessions, tenant) as s:
            await DbosJobs(s, dbos).enqueue(_job(tenant, job_id))
    # Kiracı bağlamı RLS'i kurar: her iş yalnızca kendi kiracısının dokümanlarını görür
    for tenant, job_id in ids.items():
        assert (await (await DBOS.retrieve_workflow_async(job_id)).get_result()
                == await _documents_seen(app_sessions, tenant))
    job_id = ids[acme]
    logged = [r.job_id for r in caplog.records if r.getMessage() == "deneme.sayim"]
    assert sorted(logged) == sorted(ids.values())                                   # log: job_id
    status, serialization, inputs = await _status(owner_engine, job_id)
    assert status == "SUCCESS"
    assert serialization == "portable_json"
    assert json.loads(inputs) == {"positionalArgs": [str(acme)], "namedArgs": {}}   # yalnızca kimlik (§2)
    # Transaction adımı kaydedildi (datasource checkpoint'i iş bitince DBOS'ça silinir, adım kaydı kalır)
    async with owner_engine.connect() as conn:
        outputs = (await conn.execute(text("SELECT function_name, output FROM dbos.operation_outputs "
                                           "WHERE workflow_uuid = :id"), {"id": job_id})).all()
    assert outputs == [("_count_documents", str(await _documents_seen(app_sessions, acme)))]


async def test_rolled_back_transaction_leaves_no_job(dbos, app_sessions, owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    job_id = f"deneme:{uuid.uuid4()}"
    with pytest.raises(RuntimeError, match="geri al"):
        async with tenant_session(app_sessions, acme) as s:
            await DbosJobs(s, dbos).enqueue(_job(acme, job_id))
            raise RuntimeError("geri al")
    assert await _status(owner_engine, job_id) is None


async def test_same_job_id_is_queued_once(dbos, app_sessions, owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    job_id = f"deneme:{uuid.uuid4()}"
    for _ in range(2):
        async with tenant_session(app_sessions, acme) as s:
            await DbosJobs(s, dbos).enqueue(_job(acme, job_id))
    await (await DBOS.retrieve_workflow_async(job_id)).get_result()
    async with owner_engine.connect() as conn:
        rows = (await conn.execute(text("SELECT count(*) FROM dbos.workflow_status WHERE workflow_uuid = :id"),
                                   {"id": job_id})).scalar_one()
    assert rows == 1


async def test_transaction_without_tenant_is_refused(app_engine):
    sessions = async_sessionmaker(app_engine, sync_session_class=jobs._TenantSession)
    with pytest.raises(RuntimeError, match="kiracı bağlamı yok"):
        async with sessions() as s, s.begin():
            await s.execute(text("SELECT 1"))


async def test_finished_workflows_older_than_retention_are_deleted(dbos, app_sessions, owner_engine, tenants):
    """`dbos_retention_days` (H17): biten ve süresi dolan iş kaydı silinir, yenisi kalır."""
    acme = tenants["acme"]["tenant"]
    old, fresh = f"deneme:{uuid.uuid4()}", f"deneme:{uuid.uuid4()}"
    for job_id in (old, fresh):
        async with tenant_session(app_sessions, acme) as s:
            await DbosJobs(s, dbos).enqueue(_job(acme, job_id))
        await (await DBOS.retrieve_workflow_async(job_id)).get_result()
    async with owner_engine.begin() as conn:
        await conn.execute(text("UPDATE dbos.workflow_status SET completed_at = completed_at - 8 * 86400000 "
                                "WHERE workflow_uuid = :id"), {"id": old})
    assert await jobs.DbosRetention(dbos, 7).run() >= 1
    assert await _status(owner_engine, old) is None and await _status(owner_engine, fresh) is not None


async def test_jobs_collector_reports_depth_wait_and_failures(dbos, app_sessions, tenants):
    """Prometheus göstergeleri (H17): bekleyen iş, yaşı ve başarısız işler; kiracı etiketi yok."""
    acme = tenants["acme"]["tenant"]
    async with tenant_session(app_sessions, acme) as s:            # dinlenmeyen kuyruk: iş bekler
        await DbosJobs(s, dbos).enqueue(Job(app=APP, queue="beklemede", workflow=WORKFLOW,
                                            job_id=f"deneme:{uuid.uuid4()}", args=(acme,)))
    families = {f.name: f for f in await asyncio.to_thread(
        lambda: list(jobs.JobsCollector(dbos, ["beklemede", QUEUE]).collect()))}
    queued = {s.labels["queue"]: s.value for s in families["hisar_jobs_queued"].samples}
    assert queued["beklemede"] == 1 and queued[QUEUE] == 0
    assert {s.labels["queue"] for s in families["hisar_jobs_wait_p95_seconds"].samples} == {"beklemede", QUEUE}
    assert all("tenant" not in s.labels for f in families.values() for s in f.samples)
