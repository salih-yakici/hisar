"""Kuyruk boşaltma (ADR-096; `update.sh` "Kuyruk boşaltma", `apps/ops_api/commands/jobs.py`).

Kuyruktaki satırın çözümlenmesini değiştiren dağıtımdan (sınıf / örnek adı, kuyruk ya da iş akışı adı) önce bekleyen ve
süren işler eski kodla biter. Zamanlamalar duraklatılır (yeni iş doğmasın), kalan iş DBOS'un public istemcisiyle okunur.
Sürdürme açık bir adımdır: duraklatılmış zamanlama yeniden açılışta duraklı kalır (`apply_schedules` durumu korur).
"""
from __future__ import annotations

import asyncio
from collections.abc import Sequence

from dbos import DBOSClient, WorkflowStatus

JOBS_DRAIN_TIMEOUT_S = 1800         # kuyruk boşaltmada en çok bekleme (K7, ADR-096): aşılırsa güncelleme durur
JOBS_DRAIN_POLL_S = 5.0              # boşaltmada kalan işler bu aralıkla okunur
_OPEN = ["ENQUEUED", "PENDING", "DELAYED"]


class DbosDrain:
    """Zamanlamaları duraklatır / sürdürür, kuyruk boşalana kadar bekler."""

    def __init__(self, client: DBOSClient, poll_s: float = JOBS_DRAIN_POLL_S) -> None:
        self._client, self._poll_s = client, poll_s

    async def pause_schedules(self) -> list[str]:
        """Etkin zamanlamaları duraklatır; duraklatılanların adları (zaten duraklı olan sürdürülmeyecek)."""
        names = [s["schedule_name"] for s in await self._client.list_schedules_async(status="ACTIVE")]
        for name in names:
            await asyncio.to_thread(self._client.pause_schedule, name)
        return names

    async def resume_schedules(self, names: Sequence[str]) -> list[str]:
        """Adı verilen zamanlamaları sürdürür; sürdürmeden sonra hâlâ duraklı olanların adları (boş = hepsi etkin).
        Bu arada silinmiş zamanlama yok sayılır."""
        for name in names:
            await asyncio.to_thread(self._client.resume_schedule, name)
        paused = {s["schedule_name"] for s in await self._client.list_schedules_async(status="PAUSED")}
        return [n for n in names if n in paused]

    async def open_jobs(self) -> list[WorkflowStatus]:
        """Bekleyen, süren ve gecikmeli işler (girdi ve çıktı okunmaz, §2)."""
        return await self._client.list_workflows_async(status=_OPEN, load_input=False, load_output=False)

    async def wait(self, timeout_s: float = JOBS_DRAIN_TIMEOUT_S) -> list[WorkflowStatus]:
        """Kuyruk boşalana ya da süre dolana kadar bekler; kalan işler (boş = kuyruk boş)."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        while True:
            rows = await self.open_jobs()
            if not rows or loop.time() >= deadline:
                return rows
            await asyncio.sleep(self._poll_s)
