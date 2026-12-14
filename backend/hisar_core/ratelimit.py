"""Sabit pencereli hız sınırı (Redis): ilk istekte süre başlar. Kesinlik değil kötüye kullanımı kesmek için. Süreç
kendi ACL kullanıcısını ve önekini verir (portal `rl:*`, rag-service `rag:rl:*`).

Kova adı tipi `RateBucket` burada (DZ4 adım 6, K4); kovalar sahibinin sözleşmesinde ya da kendi modülünde. Çekirdekte
kova kataloğu yok (B6)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:                       # tip ve pencereler servis katmanında da okunur: çalışma anında G/Ç içe alınmaz
    from redis.asyncio import Redis

PER_MINUTE, PER_HOUR, PER_DAY = 60, 3600, 86400


@dataclass(frozen=True)
class RateBucket:
    """Hız sınırı kovası: önek (tireli, tek biçim) ve sabit pencere. Adet kısıttan ya da ayardan gelir; `limit`
    onun adıdır ve adının soneki pencereyle eşleşir (`*_per_minute` → `PER_MINUTE`; tests/test_rate_buckets.py)."""
    prefix: str
    window_s: int
    limit: str

    def key(self, *subject: object) -> str:
        """`<önek>:<özne>[:<özne>…]` — limiter'a giden kova adı."""
        return ":".join((self.prefix, *(str(s) for s in subject)))


class RedisRateLimiter:
    def __init__(self, redis: Redis, prefix: str = "") -> None:
        self._redis, self._p = redis, prefix

    async def hit(self, bucket: str, limit: int, window_s: int, cost: int = 1) -> bool:
        """`cost`: tek çağrıda sayılan iş (ör. toplu denetimde metin sayısı; `INCRBY`, yalnızca cost > 1'de — ACL'inde
        `incrby` olmayan kullanıcılar için `INCR` aynen)."""
        key = f"{self._p}rl:{bucket}"
        async with self._redis.pipeline(transaction=True) as pipe:
            if cost == 1:
                pipe.incr(key)
            else:
                pipe.incrby(key, cost)
            pipe.expire(key, window_s, nx=True)
            count, _ = await pipe.execute()
        return count <= limit

    async def used(self, bucket: str) -> int:
        """Penceredeki sayaç (artırmadan): yalnızca başarılı işlemin sayıldığı sınırlar için (`hit` işlemden sonra)."""
        value = await self._redis.get(f"{self._p}rl:{bucket}")
        return int(value or 0)
