"""`JudgeHealth`'in Redis uygulaması (KS K3): platform geneli son yargıç hatası `guard:judge:last_error`
(`{"at", "reason"}`, `HEALTH_TTL_S` ömür). Metin, kurum ve model yok; yalnızca alarm nedenleri yazılır."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime

from redis.asyncio import Redis

from hisar_core.json_values import as_object
from modules.guard.contract import JudgeError

KEY = "guard:judge:last_error"
ALARM_REASONS = frozenset({"unavailable", "timeout"})
HEALTH_TTL_S = 7 * 86400


class RedisJudgeHealth:
    def __init__(self, redis: Redis, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._redis, self._clock = redis, clock

    async def failed(self, reason: str) -> None:
        if reason in ALARM_REASONS:
            await self._redis.set(KEY, json.dumps({"at": self._clock().isoformat(), "reason": reason}),
                                  ex=HEALTH_TTL_S)

    async def last(self) -> JudgeError | None:
        raw = await self._redis.get(KEY)
        if raw is None:
            return None
        try:
            d = as_object(json.loads(raw))
            return JudgeError(datetime.fromisoformat(str(d.get("at"))), str(d.get("reason", "")))
        except ValueError:
            return None

