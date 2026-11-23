"""DBOS kurtarma, sürüm geçişi ve iş akışı örnekleri (H17 adım 4; ADR-096), gerçek Postgres'te.

- Kurtarma: iş eşlemeyle (sınıf ve örnek adıyla) kuyruğa girer; işçi işin ortasında ölür (DBOS kapanır, yarım adımın
  görevi düşer); aynı executor kimliğiyle yeniden açılan işçi işi `config_name` üzerinden o süreçte kurulan örnekte
  kaldığı yerden bitirir, tamamlanmış adım tekrar koşmaz.
- Sürüm geçişi: iş akışı `DBOS.patch_async` ile değişir; yarım kalan eski iş eski dalda, yeni iş yeni dalda biter.
- Eski biçimde (sınıf / örnek adı olmadan) kuyruğa girmiş satır yeni kodda kurtarılamaz: boşaltarak dağıtımın
  gerekçesi. `jobs drain` bu satırı "boş değil" diye raporlar, süre dolunca sıfırdan farklı çıkar.
"""
import asyncio
import uuid

import pytest
from dbos import DBOS, DBOSConfiguredInstance

from apps.ops_api.commands import jobs as jobs_command
from hisar_core import durable
from hisar_core.db import tenant_session
from hisar_core.drain import DbosDrain
from hisar_core.durable import DbosJobs
from hisar_core.jobs import Job, Queue
from tests.workflow_instances import fresh, registered

APP, QUEUE, WORKFLOW, WORKFLOW_CLASS = "hisar-kurtarma", "kurtarma", "deneme.surum", "deneme.kurtarma"
OLD_QUEUE = "kurtarma.eski"                   # dinlenmeyen kuyruk: eski biçimli satır bekler
calls = {"a": 0, "old": 0, "new": 0}
state = {"patched": False, "crash": True}
_stuck: list[asyncio.Task] = []


@DBOS.dbos_class(class_name=WORKFLOW_CLASS)
class VersionedJobs(DBOSConfiguredInstance):
    """Örneğin kendi durumu var (`label`): kurtarılan iş hangi örnekte koştuğunu sonucunda gösterir."""

    def __init__(self, label: str) -> None:
        self.label = label
        super().__init__(durable.INSTANCE_NAME)

    @DBOS.step(name="_a")
    async def _a(self) -> int:
        calls["a"] += 1
        return calls["a"]

    @DBOS.step(name="_old")
    async def _old(self) -> str:
        calls["old"] += 1
        return "eski"

    @DBOS.step(name="_new")
    async def _new(self) -> str:
        calls["new"] += 1
        return "yeni"

    @DBOS.step(name="_wait")
    async def _wait(self) -> None:
        if state["crash"]:                                   # ilk çalışmada işçi burada "ölür"
            _stuck.append(asyncio.current_task())
            await asyncio.Event().wait()

    @DBOS.workflow(name=WORKFLOW)
    async def versioned(self, tenant_id: str) -> str:
        await self._a()
        if state["patched"] and await DBOS.patch_async("yeni-yol"):
            branch = await self._new()
        else:
            branch = await self._old()
        await self._wait()
        return f"{branch}@{self.label}"


def _client(urls):
    return durable.make_client(urls["app"], instances={WORKFLOW: WORKFLOW_CLASS})


async def _enqueue(app_sessions, client, tenant) -> str:
    job_id = f"surum:{uuid.uuid4()}"
    async with tenant_session(app_sessions, tenant) as s:
        await DbosJobs(s, client).enqueue(Job(app=APP, queue=QUEUE, workflow=WORKFLOW, job_id=job_id, args=(tenant,)))
    return job_id


async def _until(predicate, timeout_s: float = 20) -> None:
    for _ in range(int(timeout_s * 10)):
        if predicate():
            return
        await asyncio.sleep(0.1)
    raise AssertionError("beklenen durum oluşmadı")


async def test_worker_dies_midway_then_recovers_on_its_instance_and_old_run_keeps_old_branch(
        app_engine, app_sessions, urls, tenants):
    acme = tenants["acme"]["tenant"]
    client = _client(urls)
    try:
        first = fresh(VersionedJobs, "ilk-süreç")
        assert registered(VersionedJobs) is first                # örnek launch'tan önce kayıtlı
        await durable.launch(APP, app_engine, [Queue(QUEUE)], instances=[first])
        job_id = await _enqueue(app_sessions, client, acme)
        status = await (await client.retrieve_workflow_async(job_id)).get_status()
        assert (status.class_name, status.config_name) == (WORKFLOW_CLASS, durable.INSTANCE_NAME)
        await _until(lambda: calls["old"] == 1 and _stuck)       # eski dal adımı kaydedildi, son adımda "öldü"
        await durable.shutdown()                                 # işçi düştü
        for task in _stuck:
            task.cancel()
        assert (await (await client.retrieve_workflow_async(job_id)).get_status()).status in ("PENDING", "ENQUEUED")

        state.update(patched=True, crash=False)                  # yeni sürüm dağıtıldı, süreç yeniden açıldı
        second = fresh(VersionedJobs, "yeni-süreç")
        await durable.launch(APP, app_engine, [Queue(QUEUE)], instances=[second])   # aynı executor kimliği
        assert await (await DBOS.retrieve_workflow_async(job_id)).get_result() == "eski@yeni-süreç"
        assert (calls["a"], calls["old"], calls["new"]) == (1, 1, 0)   # kayıtlı adımlar tekrar koşmadı

        fresh_job = await _enqueue(app_sessions, client, acme)
        assert await (await DBOS.retrieve_workflow_async(fresh_job)).get_result() == "yeni@yeni-süreç"
        assert calls["new"] == 1
    finally:
        await durable.shutdown()
        client.destroy()


async def test_unmapped_workflow_is_refused_before_it_is_queued(app_sessions, urls, tenants):
    acme = tenants["acme"]["tenant"]
    client = _client(urls)
    try:
        async with tenant_session(app_sessions, acme) as s:
            with pytest.raises(LookupError, match="deneme.eslemesiz"):
                await DbosJobs(s, client).enqueue(Job(app=APP, queue=QUEUE, workflow="deneme.eslemesiz",
                                                      job_id=f"eslemesiz:{uuid.uuid4()}", args=(acme,)))
    finally:
        client.destroy()


async def test_row_queued_in_the_old_format_is_reported_by_drain_and_cannot_be_recovered(
        app_engine, app_sessions, urls, tenants, capsys):
    """Eski kod satırı sınıfsız ve örneksiz koyuyordu (`config_name` NULL): DBOS örneği eklemez, yeni kodda iş
    akışı çalışamaz. Boşaltma bu satırı kalan iş sayar, süre dolunca 1 döner (update.sh güncellemeyi durdurur)."""
    acme = tenants["acme"]["tenant"]
    client = _client(urls)
    job_id = f"eskibicim:{uuid.uuid4()}"
    try:
        client.enqueue({"workflow_name": WORKFLOW, "queue_name": OLD_QUEUE, "workflow_id": job_id,
                        "application_name": APP}, str(acme))
        assert await jobs_command.drain(DbosDrain(client, poll_s=0.1), timeout_s=0.3) == 1
        err = capsys.readouterr().err
        assert f"{WORKFLOW}  kuyruk={OLD_QUEUE}  ENQUEUED  {job_id[:jobs_command.ID_PREFIX]}" in err

        state.update(crash=False)
        await durable.launch(APP, app_engine, [Queue(OLD_QUEUE)], instances=[fresh(VersionedJobs, "yeni-kod")])
        await _until(lambda: _status(client, job_id) not in ("ENQUEUED", "PENDING"))
        assert _status(client, job_id) != "SUCCESS"
    finally:
        await durable.shutdown()
        client.delete_workflows([job_id])
        client.destroy()


def _status(client, job_id: str) -> str:
    rows = client.list_workflows(workflow_ids=[job_id], load_input=False, load_output=False)
    return rows[0].status if rows else "-"
