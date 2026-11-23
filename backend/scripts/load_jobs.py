"""Kuyruk yük denemesi (H17 K3): N kiracı × M sentetik iş, DBOS'un kiracı başına bölümlü kuyruğunda.

  python -m scripts.load_jobs                     10 kiracı × 1000 iş (DATABASE_URL, infra/.env)
  python -m scripts.load_jobs --tenants 3 --jobs 50

Ölçülen kuyruk mekaniği, gömme hızı değil: iş tek kısa adım (gömme yerine bekleme). Kiracılar sırayla ve topluca
kuyruğa girer (önce 1. kiracının bütün işleri, sonra 2. ...); bölümleme adilse son kiracı ilkinin bitmesini
beklemez. Ayrı uygulama adı ve kuyrukla koşar (gerçek kuyruklara dokunmaz), sonunda kendi iş kayıtlarını siler.
Çıktı: kuyruğa koyma hızı, işleme hızı, bekleme p50 / p95 / en çok ve kiracı başına bekleme ortancası.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
import uuid
from typing import Any

from dbos import DBOS, DBOSConfiguredInstance
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core import durable
from hisar_core.db import make_engine
from hisar_core.jobs import Job, Queue

APP, QUEUE, WORKFLOW, PREFIX = "hisar-yuk", "yuk", "yuk.bos_is", "yuk:"
WORKFLOW_CLASS = "yuk.synthetic"                    # DBOS sınıf adı (ADR-096)
BATCH = 1000                                        # tek transaction'da kuyruğa giren iş


@DBOS.dbos_class(class_name=WORKFLOW_CLASS)
class SyntheticJobs(DBOSConfiguredInstance):
    def __init__(self) -> None:
        super().__init__(durable.INSTANCE_NAME)

    @DBOS.step(name="_work")
    async def _work(self, ms: int) -> int:
        await asyncio.sleep(ms / 1000)
        return ms

    @DBOS.workflow(name=WORKFLOW)
    async def synthetic(self, tenant_id: str, ms: int) -> int:
        return await self._work(ms)


def _pct(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return round(ordered[int(q * (len(ordered) - 1))], 2) if ordered else 0.0


async def run(tenants: int, jobs: int, work_ms: int, workers: int, per_tenant: int) -> dict[str, Any]:
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    client = durable.make_client(engine.url.render_as_string(hide_password=False),
                                 instances={WORKFLOW: WORKFLOW_CLASS})
    await durable.launch(APP, engine, [Queue(QUEUE, worker_concurrency=workers, partition_concurrency=per_tenant)],
                         instances=[SyntheticJobs()])
    try:
        tenant_ids = [str(uuid.uuid4()) for _ in range(tenants)]
        specs = [Job(APP, QUEUE, WORKFLOW, f"{PREFIX}{t}:{i}", (t, work_ms), partition=t)
                 for t in tenant_ids for i in range(jobs)]
        started = time.monotonic()
        for i in range(0, len(specs), BATCH):
            async with sessions() as s, s.begin():
                jobs_port = durable.DbosJobs(s, client)
                for job in specs[i:i + BATCH]:
                    await jobs_port.enqueue(job)
        enqueue_s = time.monotonic() - started
        while True:
            left = await client.list_workflows_async(workflow_id_prefix=PREFIX, status=["ENQUEUED", "PENDING"],
                                                     limit=1, load_input=False, load_output=False)
            if not left:
                break
            await asyncio.sleep(1)
        total_s = time.monotonic() - started
        rows = await client.list_workflows_async(workflow_id_prefix=PREFIX, load_input=False, load_output=False)
        waits: dict[str, list[float]] = {t: [] for t in tenant_ids}
        for w in rows:
            waits[w.workflow_id.split(":")[1]].append(((w.dequeued_at or 0) - (w.created_at or 0)) / 1000)
        flat = [x for v in waits.values() for x in v]
        report = {
            "tenants": tenants, "jobs_per_tenant": jobs, "work_ms": work_ms, "workers": workers,
            "per_tenant_concurrency": per_tenant, "completed": len(rows),
            "failed": sum(1 for w in rows if w.status != "SUCCESS"),
            "enqueue_per_s": round(len(specs) / enqueue_s, 1), "processed_per_s": round(len(rows) / total_s, 1),
            "wait_s": {"p50": _pct(flat, 0.5), "p95": _pct(flat, 0.95), "max": _pct(flat, 1.0)},
            # Sırayla kuyruğa giren kiracıların bekleme ortancası: adil bölümlemede birbirine yakın
            "tenant_wait_p50_s": [round(statistics.median(waits[t]), 2) for t in tenant_ids],
        }
        await client.delete_workflows_async([w.workflow_id for w in rows])
        return report
    finally:
        await durable.shutdown()
        client.destroy()
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--tenants", type=int, default=10)
    parser.add_argument("--jobs", type=int, default=1000)
    parser.add_argument("--work-ms", type=int, default=20)
    parser.add_argument("--workers", type=int, default=20)
    parser.add_argument("--per-tenant", type=int, default=2)
    a = parser.parse_args()
    print(json.dumps(asyncio.run(run(a.tenants, a.jobs, a.work_ms, a.workers, a.per_tenant)), indent=2))
