"""TaskScheduler'ın DBOS uygulaması (OT O1, ADR-073): DBOS'un kendi dinamik zamanlayıcısı (§6, yığının yeteneği) —
cron, saat dilimi (kurumun, DZ3 A5), kalıcı ve tek tetiklemeli; görev başına `task-<kimlik>`. Bağlam yalnızca
kimlikler (§2). İstemci API'si eşzamanlı (pause / resume / trigger); olay döngüsünü tutmasın diye iş parçacığında."""
from __future__ import annotations

import asyncio
from uuid import UUID

from dbos import DBOSClient
from dbos._error import DBOSException

from hisar_core.errors import AppError
from modules.harness.contract import TASK_APP, TASK_QUEUE, TASK_WORKFLOW
from modules.harness.domain.tasks import schedule_name


class DbosTaskScheduler:
    def __init__(self, client: DBOSClient) -> None:
        self._c = client

    async def create(self, tenant_id: UUID, task_id: UUID, cron: str, timezone: str) -> None:
        try:
            await self._c.create_schedule_async(
                schedule_name=schedule_name(task_id), workflow_name=TASK_WORKFLOW, schedule=cron,
                context={"tenant_id": str(tenant_id), "task_id": str(task_id)}, cron_timezone=timezone,
                queue_name=TASK_QUEUE, application_name=TASK_APP)
        except DBOSException as exc:
            if "Invalid cron" in str(exc):
                raise AppError("task_schedule_invalid", 422, "Zamanlama ifadesi geçersiz") from None
            raise

    async def replace(self, tenant_id: UUID, task_id: UUID, cron: str, enabled: bool, timezone: str) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
        await self.delete(task_id)
        await self.create(tenant_id, task_id, cron, timezone)
        if not enabled:
            await self.pause(task_id)

    async def pause(self, task_id: UUID) -> None:
        await asyncio.to_thread(self._c.pause_schedule, schedule_name(task_id))

    async def resume(self, task_id: UUID) -> None:
        await asyncio.to_thread(self._c.resume_schedule, schedule_name(task_id))

    async def delete(self, task_id: UUID) -> None:
        await self._c.delete_schedule_async(schedule_name(task_id))

    async def trigger(self, task_id: UUID) -> None:
        await asyncio.to_thread(self._c.trigger_schedule, schedule_name(task_id))
