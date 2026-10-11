"""WebhookQueue'nun Arq uygulaması: teslim agent-service'in webhook işçisinde (`arq:webhooks`, ADR-048).
İş adı ve kuyruk agent_service.adapters.arq_runs ile aynı (sözleşme; servisler birbirini import etmez)."""
from __future__ import annotations

from uuid import UUID

from arq.connections import ArqRedis

from hisar_core.errors import AppError

WEBHOOK_QUEUE, WEBHOOK_FUNCTION = "arq:webhooks", "deliver_webhook"


class ArqWebhookQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._r = redis

    async def enqueue(self, tenant_id: UUID, delivery_id: UUID) -> None:
        try:
            await self._r.enqueue_job(WEBHOOK_FUNCTION, str(tenant_id), str(delivery_id),
                                      _job_id=f"wh:{delivery_id}:0", _queue_name=WEBHOOK_QUEUE)
        except OSError as exc:
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None
