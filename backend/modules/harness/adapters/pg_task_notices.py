"""Görev koşusu bitti (OT O1): görevin bildirim tercihine göre sahibine e-posta işi (platform `notify`, portal-api'de).
runs-worker'da; iş yalnızca kimlik taşır (görev, koşu, sonuç, sahibinin kalıcı kimliği). Bildirim hatası koşuyu
etkilemez."""
from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core import metrics
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, JobsClient
from modules.harness.domain.run import Run
from modules.platform.contract import Notice, notify_job

log = logging.getLogger("hisar.tasks")
BUDGET_CODES = ("budget_exceeded", "quota_exceeded")


class PgTaskNotices:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], jobs: JobsClient) -> None:
        self._sessions, self._jobs = sessions, jobs

    async def finished(self, run: Run) -> None:
        outcome = {"completed": "completed", "requires_action": "awaiting"}.get(run.status, "failed")
        if outcome == "failed" and run.error_code in BUDGET_CODES:       # OT O4: LiteLLM anahtar bütçesi doldu
            outcome = "budget"
            metrics.observe_task_budget_exceeded()
        metrics.observe_task_run(outcome)
        try:
            async with tenant_session(self._sessions, run.tenant_id) as s:
                row = (await s.execute(text("""
                    SELECT notify, owner_subject, email_result FROM agent_tasks WHERE tenant_id = :t AND id = :i"""),
                    {"t": run.tenant_id, "i": run.task_id})).first()
                jobs = DbosJobs(s, self._jobs)
                if row is not None and outcome == "completed" and row.email_result:
                    # TB3: cevap e-postası tamamlanma bildiriminin yerine; metin gönderimde okunur ve maskelenir
                    await jobs.enqueue(notify_job(run.tenant_id, Notice.TASK_RESULT,
                                                  f"{run.task_id}:{run.id}:{row.owner_subject}"))
                    return
                # Onay bekleyen işlem ve bütçe aşımı her zaman bildirilir (sahibinin bir şey yapması gerekir)
                if row is None or (outcome not in ("awaiting", "budget") and (
                        row.notify == "none" or (row.notify == "failure" and outcome == "completed"))):
                    return
                ref = f"{run.task_id}:{run.id}:{outcome}:{row.owner_subject}"
                if outcome == "awaiting" and run.required_action:    # her onay ayrı iş; aynısı gelirse kuyruk yok sayar
                    ref += f":{run.required_action['action']['id']}"
                await jobs.enqueue(notify_job(run.tenant_id, Notice.TASK_RUN, ref))
        except Exception:
            log.warning("task.notify_enqueue_failed", exc_info=True)
