"""Kuyruk boşaltma (ADR-096, `jobs drain`): zamanlamalar duraklatılır, kuyruk boşalınca 0; süre dolunca kalan işler
girdisiz listelenir (gecikmeli işte başlama zamanı), zamanlamalar sürdürülür, çıkış 1. Sahte DBOS istemcisiyle."""
import json
from types import SimpleNamespace

from apps.ops_api.commands import jobs
from hisar_core.drain import DbosDrain


class FakeClient:
    def __init__(self, open_jobs: list[list[SimpleNamespace]]) -> None:
        self.schedules = {"knowledge.sweep_objects": "ACTIVE", "task-1": "ACTIVE", "task-2": "PAUSED"}
        self._open, self.reads = open_jobs, []

    async def list_schedules_async(self, *, status: str) -> list[dict]:
        return [{"schedule_name": n} for n, s in self.schedules.items() if s == status]

    def pause_schedule(self, name: str) -> None:
        self.schedules[name] = "PAUSED"

    def resume_schedule(self, name: str) -> None:
        if name in self.schedules:
            self.schedules[name] = "ACTIVE"

    async def list_workflows_async(self, **kw) -> list[SimpleNamespace]:
        self.reads.append(kw)
        return self._open.pop(0) if len(self._open) > 1 else self._open[0]


def _job(status: str, delay_until_epoch_ms: int | None = None) -> SimpleNamespace:
    return SimpleNamespace(name="voice.batch", queue_name="voice.batch", status=status,
                           workflow_id="voice-batch:0123456789abcdef", delay_until_epoch_ms=delay_until_epoch_ms)


async def test_drain_pauses_active_schedules_and_returns_zero_when_queue_empties(capsys):
    client = FakeClient([[_job("PENDING")], []])
    rc = await jobs.drain(DbosDrain(client, poll_s=0), timeout_s=5)
    out, err = capsys.readouterr()
    assert rc == 0 and "kuyruk boş" in err
    # Duraklatılanlar stdout'ta tek JSON satırı (update.sh durum kaydına); zaten duraklı olan listede yok
    assert json.loads(out) == {"paused_schedules": ["knowledge.sweep_objects", "task-1"]}
    assert client.schedules == {"knowledge.sweep_objects": "PAUSED", "task-1": "PAUSED", "task-2": "PAUSED"}
    assert client.reads[0] == {"status": ["ENQUEUED", "PENDING", "DELAYED"], "load_input": False,
                               "load_output": False}


async def test_drain_timeout_lists_jobs_without_input_and_resumes_schedules(capsys):
    delayed = _job("DELAYED", delay_until_epoch_ms=1_795_000_000_000)        # gece penceresini bekleyen toplu iş
    client = FakeClient([[delayed, _job("ENQUEUED")]])
    rc = await jobs.drain(DbosDrain(client, poll_s=0), timeout_s=0)
    err = capsys.readouterr().err
    assert rc == 1 and "2 iş kaldı" in err
    assert "voice.batch  kuyruk=voice.batch  DELAYED  voice-batch:" in err and "başlama=2026-11-18 11:06 UTC" in err
    assert "ENQUEUED" in err and "0123456789abcdef" not in err                 # kimlik öneki
    assert client.schedules == {"knowledge.sweep_objects": "ACTIVE", "task-1": "ACTIVE", "task-2": "PAUSED"}


async def test_resume_reports_schedules_still_paused(capsys):
    client = FakeClient([[]])
    client.schedules["task-1"] = "PAUSED"
    assert await jobs.resume(DbosDrain(client), ["task-1", "silinmis"]) == 0     # silinmiş zamanlama yok sayılır
    client.resume_schedule = lambda name: None                                   # sürdürme tutmadı
    client.schedules["task-1"] = "PAUSED"
    assert await jobs.resume(DbosDrain(client), ["task-1"]) == 1
    assert "hâlâ duraklı: task-1" in capsys.readouterr().err
