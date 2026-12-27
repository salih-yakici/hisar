"""Haftalık otonom görev özeti (OT O4, ADR-076; şeffaflık): her kurumda görev sahibine son 7 günde görevlerinin onaysız
yaptığı işlem, başarısız ve kademe inişi sayısı. Zamanlanmış iş (portal-api, pazartesi 06:00 UTC = 09:00 İstanbul);
bildirim işi yalnızca sayıları taşır (içerik yok, §2), e-postada portala bağlantı. Aynı hafta iki kez gitmez (iş kimliği
hafta)."""
from __future__ import annotations

import logging
from datetime import UTC, datetime

from hisar_core.limits import Limit
from modules.harness.ports import TaskScope
from modules.platform.contract import Notice, TenantDirectory, notify_job

log = logging.getLogger("hisar.tasks")


class TaskDigest:
    def __init__(self, directory: TenantDirectory, scope: TaskScope) -> None:
        self._dir, self._scope = directory, scope

    async def run(self) -> int:
        week = datetime.now(UTC).strftime("%G-W%V")
        sent = 0
        for tenant_id in await self._dir.tenant_ids():
            async with self._scope(tenant_id) as uow:
                answer_s = (await uow.effective_limits())[Limit.TOOL_CALL_TIMEOUT_S]
                for subject, writes, failed, lowered in await uow.tasks.weekly(None, answer_s):
                    if not (writes or lowered):
                        continue
                    owner = await uow.users.get_by_subject(subject)
                    if owner is None:
                        continue
                    await uow.jobs.enqueue(notify_job(tenant_id, Notice.TASK_DIGEST,
                                                      f"{week}:{writes}:{failed}:{lowered}", owner.id))
                    sent += 1
        log.info("task.digest", extra={"count": sent})
        return sent
