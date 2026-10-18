"""Sabit pencereli hız sınırı (Redis): ilk istekte süre başlar. Kesinlik değil kötüye kullanımı kesmek için. Süreç
kendi ACL kullanıcısını ve önekini verir (portal `rl:*`, rag-service `rag:rl:*`)."""
from __future__ import annotations

from redis.asyncio import Redis


class RedisRateLimiter:
    def __init__(self, redis: Redis, prefix: str = "") -> None:
        self._redis, self._p = redis, prefix

    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        key = f"{self._p}rl:{bucket}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, window_s, nx=True)
            count, _ = await pipe.execute()
        return count <= limit

    async def used(self, bucket: str) -> int:
        """Penceredeki sayaç (artırmadan): yalnızca başarılı işlemin sayıldığı sınırlar için (`hit` işlemden sonra)."""
        value = await self._redis.get(f"{self._p}rl:{bucket}")
        return int(value or 0)
