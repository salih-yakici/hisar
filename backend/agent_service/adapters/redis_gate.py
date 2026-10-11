"""Gate'in Redis uygulaması (ADR-048): agent-service ve runs-worker kopyaları arasında ortak kiracı sayacı.

Sayaç `gate:<kiracı>`; giriş atomik (Lua: sınırdaysa reddet, değilse artır). Kopya çökerse sayaç sızmasın diye
anahtar her girişte `TTL_S` ile yenilenir; en uzun çalıştırmadan uzun tutulur.
"""
from __future__ import annotations

from uuid import UUID

from redis.asyncio import Redis

TTL_S = 3600
_ENTER = """
local n = tonumber(redis.call('GET', KEYS[1]) or '0')
if n >= tonumber(ARGV[1]) then return 0 end
redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], ARGV[2])
return 1
"""
_LEAVE = """
local n = tonumber(redis.call('GET', KEYS[1]) or '0')
if n <= 1 then redis.call('DEL', KEYS[1]) else redis.call('DECR', KEYS[1]) end
return 1
"""


class RedisGate:
    def __init__(self, redis: Redis) -> None:
        self._r = redis
        self._enter = redis.register_script(_ENTER)
        self._leave = redis.register_script(_LEAVE)

    async def try_enter(self, tenant_id: UUID, limit: int) -> bool:
        return bool(await self._enter(keys=[f"gate:{tenant_id}"], args=[limit, TTL_S]))

    async def leave(self, tenant_id: UUID) -> None:
        await self._leave(keys=[f"gate:{tenant_id}"])
