"""DBOS altyapısı (H17 adım 2, ANAYASA §2 altyapı tabloları, §8): iş verisiyle aynı transaction'da kuyruğa girer,
iş akışının veritabanı işi kiracı bağlamında koşar, DBOS'ta yalnızca kimlik saklanır."""
import json
import logging
import uuid

import pytest
from dbos import DBOS
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core import durable as jobs
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, datasource
from hisar_core.jobs import Job, Queue

APP = "hisar-deneme"
QUEUE = "deneme"


@datasource.transaction
async def _count_documents(tenant_id: str) -> int:
    s = datasource.session()
    return (await s.execute(text("SELECT count(*) FROM documents"))).scalar_one()


@DBOS.workflow(name="deneme.belge_say")
async def count_documents(tenant_id: str) -> int:
    logging.getLogger("hisar.deneme").info("deneme.sayim")
    return await _count_documents(tenant_id)


@pytest.fixture(scope="module")
async def dbos(urls, app_engine):
    await jobs.launch(APP, app_engine, [Queue(QUEUE, worker_concurrency=2)])
    client = jobs.make_client(urls["app"])
    yield client
    client.destroy()
    await jobs.shutdown()


def _job(tenant, job_id: str) -> Job:
    return Job(app=APP, queue=QUEUE, workflow="deneme.belge_say", job_id=job_id, args=(tenant,))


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
