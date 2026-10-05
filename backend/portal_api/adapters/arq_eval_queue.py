"""EvalQueue'nun Arq uygulaması. Kuyruk ve iş adı işçiyle sözleşmedir (portal_api.eval_worker)."""
from __future__ import annotations

from uuid import UUID

from arq.connections import ArqRedis

from hisar_core.errors import AppError

EVAL_QUEUE = "arq:eval"               # indeksleme kuyruğundan ayrı: uzun koşu indekslemeyi bekletmesin
EVAL_FUNCTION = "run_assistant_eval"


class ArqEvalQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._r = redis

    async def enqueue(self, tenant_id: UUID, run_id: UUID) -> None:
        try:
            await self._r.enqueue_job(EVAL_FUNCTION, str(tenant_id), str(run_id), _job_id=f"eval:{run_id}",
                                      _queue_name=EVAL_QUEUE)
        except OSError as exc:
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None
