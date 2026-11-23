"""harness sözleşme sahtesi: `FakeTaskScheduler` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeTaskScheduler:
    """DBOS zamanlayıcısı yerine: görev → (cron, durum); tetiklenenler."""

    def __init__(self) -> None:
        self.schedules: dict = {}
        self.triggered: list = []
        self.broken = False

    async def create(self, tenant_id, task_id, cron, timezone):
        if self.broken:
            raise AppError("task_schedule_invalid", 422, "x")
        self.schedules[task_id] = {"tenant": tenant_id, "cron": cron, "status": "ACTIVE", "timezone": timezone}

    async def replace(self, tenant_id, task_id, cron, enabled, timezone):
        self.schedules[task_id] = {"tenant": tenant_id, "cron": cron, "status": "ACTIVE" if enabled else "PAUSED",
                                   "timezone": timezone}

    async def pause(self, task_id):
        self.schedules[task_id]["status"] = "PAUSED"

    async def resume(self, task_id):
        self.schedules[task_id]["status"] = "ACTIVE"

    async def delete(self, task_id):
        self.schedules.pop(task_id, None)

    async def trigger(self, task_id):
        self.triggered.append(task_id)
