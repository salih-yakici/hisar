"""DBOS kurtarma ve sürüm geçişi (H17 adım 4), gerçek Postgres'te.

- Kurtarma: işçi işin ortasında ölür (DBOS kapanır, yarım adımın görevi düşer); aynı executor kimliğiyle yeniden
  açılan işçi işi kaldığı yerden bitirir, tamamlanmış adım tekrar koşmaz.
- Sürüm geçişi: iş akışı `DBOS.patch_async` ile değişir; yarım kalan eski iş eski dalda, yeni iş yeni dalda biter.
"""
import asyncio
import uuid

from dbos import DBOS

from hisar_core import durable
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.jobs import Job, Queue

APP, QUEUE = "hisar-kurtarma", "kurtarma"
calls = {"a": 0, "old": 0, "new": 0}
state = {"patched": False, "crash": True}
_stuck: list[asyncio.Task] = []


@DBOS.step()
async def _a() -> int:
    calls["a"] += 1
    return calls["a"]


@DBOS.step()
async def _old() -> str:
    calls["old"] += 1
    return "eski"


@DBOS.step()
async def _new() -> str:
    calls["new"] += 1
    return "yeni"


@DBOS.step()
async def _wait() -> None:
    if state["crash"]:                                   # ilk çalışmada işçi burada "ölür"
        _stuck.append(asyncio.current_task())
        await asyncio.Event().wait()


@DBOS.workflow(name="deneme.surum")
async def versioned(tenant_id: str) -> str:
    await _a()
    if state["patched"] and await DBOS.patch_async("yeni-yol"):
        branch = await _new()
    else:
        branch = await _old()
    await _wait()
    return branch


async def _enqueue(app_sessions, client, tenant) -> str:
    job_id = f"surum:{uuid.uuid4()}"
    async with tenant_session(app_sessions, tenant) as s:
        await DbosJobs(s, client).enqueue(Job(app=APP, queue=QUEUE, workflow="deneme.surum", job_id=job_id,
                                              args=(tenant,)))
    return job_id


async def _until(predicate, timeout_s: float = 20) -> None:
    for _ in range(int(timeout_s * 10)):
        if predicate():
            return
        await asyncio.sleep(0.1)
    raise AssertionError("beklenen durum oluşmadı")


async def test_worker_dies_midway_then_recovers_and_old_run_keeps_old_branch(app_engine, app_sessions, urls,
                                                                             tenants):
    acme = tenants["acme"]["tenant"]
    client = durable.make_client(urls["app"])
    try:
        await durable.launch(APP, app_engine, [Queue(QUEUE)])
        job_id = await _enqueue(app_sessions, client, acme)
        await _until(lambda: calls["old"] == 1 and _stuck)       # eski dal adımı kaydedildi, son adımda "öldü"
        await durable.shutdown()                                 # işçi düştü
        for task in _stuck:
            task.cancel()
        assert (await (await client.retrieve_workflow_async(job_id)).get_status()).status in ("PENDING", "ENQUEUED")

        state.update(patched=True, crash=False)                  # yeni sürüm dağıtıldı
        await durable.launch(APP, app_engine, [Queue(QUEUE)])    # aynı executor kimliği (DBOS__VMID)
        assert await (await DBOS.retrieve_workflow_async(job_id)).get_result() == "eski"
        assert (calls["a"], calls["old"], calls["new"]) == (1, 1, 0)   # kayıtlı adımlar tekrar koşmadı

        fresh = await _enqueue(app_sessions, client, acme)
        assert await (await DBOS.retrieve_workflow_async(fresh)).get_result() == "yeni"
        assert calls["new"] == 1
    finally:
        await durable.shutdown()
        client.destroy()
