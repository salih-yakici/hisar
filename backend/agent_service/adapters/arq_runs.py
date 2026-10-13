"""RunQueue'nun Arq uygulaması (ADR-048): Redis'te `arq:runs` (çalıştırma) kuyruğu. H20'ye kadar (H17 K1); webhook
teslimi DBOS'ta. İş kimliği tekildir: aynı kimlikli iş kuyruktaysa ikinci kopya oluşmaz."""
from __future__ import annotations

from arq.connections import ArqRedis

from hisar_core.errors import AppError

RUNS_QUEUE, RUN_FUNCTION = "arq:runs", "execute_run"


class ArqRunQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._r = redis

    async def enqueue_run(self, job_id: str, payload: dict) -> None:
        try:
            await self._r.enqueue_job(RUN_FUNCTION, payload, _job_id=job_id, _queue_name=RUNS_QUEUE)
        except OSError as exc:
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None
