"""İşçi ana döngüsü (DZ4 adım 8, `hisar_core.durable.run_worker`): DBOS açılır, sinyale kadar bekler; kapanışta
sıra DBOS → çağıranın kaynakları → motor."""
from __future__ import annotations

import os
import signal

from hisar_core import durable


class _Engine:
    def __init__(self, calls: list[str]) -> None:
        self._calls = calls

    async def dispose(self) -> None:
        self._calls.append("dispose")


async def test_worker_runs_until_sigterm_then_closes_in_order(monkeypatch):
    calls: list[str] = []

    async def launch(app, engine, queues, schedules, instances):
        calls.append(f"launch:{app}:{len(queues)}:{len(schedules)}:{len(instances)}")
        os.kill(os.getpid(), signal.SIGTERM)           # döngünün sinyal işleyicisi yakalar; süreç düşmez

    async def shutdown():
        calls.append("shutdown")

    async def cleanup():
        calls.append("cleanup")

    monkeypatch.setattr(durable, "launch", launch)
    monkeypatch.setattr(durable, "shutdown", shutdown)
    await durable.run_worker("test-app", _Engine(calls), metrics_port=None, instances=[object()], cleanup=cleanup)
    assert calls == ["launch:test-app:0:0:1", "shutdown", "cleanup", "dispose"]   # örnekler launch'a (ADR-096)
