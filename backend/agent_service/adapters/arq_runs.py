"""RunQueue'nun Arq uygulaması (ADR-048): Redis'te `arq:runs` (çalıştırma) ve `arq:webhooks` (teslim) kuyrukları.
İş kimliği tekildir: aynı kimlikli iş kuyruktaysa ikinci kopya oluşmaz."""
from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from arq.connections import ArqRedis

from hisar_core.errors import AppError

RUNS_QUEUE, RUN_FUNCTION = "arq:runs", "execute_run"
WEBHOOK_QUEUE, WEBHOOK_FUNCTION = "arq:webhooks", "deliver_webhook"


class ArqRunQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._r = redis

    async def enqueue_run(self, job_id: str, payload: dict) -> None:
        try:
            await self._r.enqueue_job(RUN_FUNCTION, payload, _job_id=job_id, _queue_name=RUNS_QUEUE)
        except OSError as exc:
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None

    async def enqueue_webhook(self, tenant_id: UUID, delivery_id: UUID, defer_s: int = 0) -> None:
        try:
            await self._r.enqueue_job(WEBHOOK_FUNCTION, str(tenant_id), str(delivery_id),
                                      _job_id=f"wh:{delivery_id}:{defer_s}", _queue_name=WEBHOOK_QUEUE,
                                      _defer_by=timedelta(seconds=defer_s) if defer_s else None)
        except OSError as exc:
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None
