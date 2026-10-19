"""Görev koşusu bitti (OT O1): görevin bildirim tercihine göre sahibine e-posta işi (platform `notify`, portal-api'de).
runs-worker'da; iş yalnızca kimlik taşır (görev, koşu, sonuç, sahibinin kalıcı kimliği). Bildirim hatası koşuyu
etkilemez."""
from __future__ import annotations

import logging

from dbos import DBOSClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core import metrics
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from modules.harness.domain.run import Run
from modules.platform.contract import Notice, notify_job

log = logging.getLogger("hisar.tasks")


class DbTaskNotices:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], jobs: DBOSClient) -> None:
        self._sessions, self._jobs = sessions, jobs

    async def finished(self, run: Run) -> None:
        outcome = {"completed": "completed", "requires_action": "awaiting"}.get(run.status, "failed")
        metrics.observe_task_run(outcome)
        try:
            async with tenant_session(self._sessions, run.tenant_id) as s:
                row = (await s.execute(text("""
                    SELECT notify, owner_subject FROM agent_tasks WHERE tenant_id = :t AND id = :i"""),
                    {"t": run.tenant_id, "i": run.task_id})).first()
                # Onay bekleyen işlem (kademe 2) her zaman bildirilir: sahibi karar vermezse işlem düşer
                if row is None or (outcome != "awaiting" and (
                        row.notify == "none" or (row.notify == "failure" and outcome == "completed"))):
                    return
                await DbosJobs(s, self._jobs).enqueue(notify_job(
                    run.tenant_id, Notice.TASK_RUN, f"{run.task_id}:{run.id}:{outcome}:{row.owner_subject}"))
        except Exception:  # noqa: BLE001 — bildirim koşuyu bozmaz; ayrıntı logda
            log.warning("task.notify_enqueue_failed", exc_info=True)
