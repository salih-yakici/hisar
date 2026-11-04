"""Gate'in Redis uygulaması (ADR-048, ADR-050): agent-service ve runs-worker kopyaları arasında ortak kiracı kapısı.

Kapı `gate:l:<kiracı>` sıralı kümesi: her giriş bir **kira** (üye = rastgele kimlik, skor = giriş zamanı). Giriş atomik
(Lua): süresi (`LEASE_S`) dolmuş kiralar silinir, kalan sayı sınırdaysa reddedilir, değilse kira eklenir. Çıkış en
eski kirayı siler (sayı doğru kalır). Bir kopya çökerse ya da akış hiç başlatılmadığı için çıkış çağrılmazsa sızan
kira en geç `LEASE_S` sonra kendiliğinden düşer — eski sayaç her girişte süresini yenilediği için sızıntı trafik
sürdükçe hiç düşmüyordu (2026-10-12 e2e: kiracı 3/3'te takıldı, her istek `agent_busy`).

Sıra (ADR-087): `gate:w:<kiracı>` bekleyenler (skor = sıraya giriş, ilk gelen ilk girer), `gate:b:<kiracı>` yaşam
sinyali (skor = son `join`). Bekleyen her `join`'de sinyalini tazeler; sinyali `BEAT_S`'den eski bekleyen (istemci
koptu, süreç çöktü) sıradan düşer, arkasındakileri tutmaz. Giriş, kişinin sıradaki yeri boş yer sayısından küçükse.
"""
from __future__ import annotations

import secrets
import time
from uuid import UUID

from redis.asyncio import Redis

from modules.harness.contract import GateLoad

LEASE_S = 1800          # en uzun asistan koşusundan uzun (araç zaman aşımı × tur + alt asistan)
BEAT_S = 10             # bekleyenin yaşam sinyali: bu kadar `join` gelmezse sıradan düşer
_JOIN = """
local now, limit = tonumber(ARGV[2]), tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - tonumber(ARGV[3]))
for _, stale in ipairs(redis.call('ZRANGEBYSCORE', KEYS[3], '-inf', now - tonumber(ARGV[5]))) do
  redis.call('ZREM', KEYS[2], stale)
  redis.call('ZREM', KEYS[3], stale)
end
redis.call('ZADD', KEYS[2], 'NX', now, ARGV[4])
redis.call('ZADD', KEYS[3], now, ARGV[4])
local free = limit - redis.call('ZCARD', KEYS[1])
local rank = redis.call('ZRANK', KEYS[2], ARGV[4])
if rank < free then
  redis.call('ZREM', KEYS[2], ARGV[4])
  redis.call('ZREM', KEYS[3], ARGV[4])
  redis.call('ZADD', KEYS[1], now, ARGV[6])
  redis.call('EXPIRE', KEYS[1], ARGV[3])
  return 0
end
redis.call('EXPIRE', KEYS[2], ARGV[3])
redis.call('EXPIRE', KEYS[3], ARGV[3])
return rank - math.max(free, 0) + 1
"""
_CANCEL = """
redis.call('ZREM', KEYS[1], ARGV[1])
redis.call('ZREM', KEYS[2], ARGV[1])
return 1
"""
_ENTER = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', tonumber(ARGV[2]) - tonumber(ARGV[3]))
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[2], ARGV[4])
redis.call('EXPIRE', KEYS[1], ARGV[3])
return 1
"""
_LEAVE = """
redis.call('ZPOPMIN', KEYS[1])
if redis.call('ZCARD', KEYS[1]) == 0 then redis.call('DEL', KEYS[1]) end
return 1
"""


class RedisGate:
    def __init__(self, redis: Redis) -> None:
        self._r = redis
        self._enter = redis.register_script(_ENTER)
        self._leave = redis.register_script(_LEAVE)
        self._join = redis.register_script(_JOIN)
        self._cancel = redis.register_script(_CANCEL)

    async def try_enter(self, tenant_id: UUID, limit: int) -> bool:
        return bool(await self._enter(keys=[_key(tenant_id)],
                                      args=[limit, time.time(), LEASE_S, secrets.token_hex(8)]))

    async def join(self, tenant_id: UUID, limit: int, ticket: str) -> int:
        return int(await self._join(keys=[_key(tenant_id), _wait(tenant_id), _beat(tenant_id)],
                                    args=[limit, time.time(), LEASE_S, ticket, BEAT_S, secrets.token_hex(8)]))

    async def cancel(self, tenant_id: UUID, ticket: str) -> None:
        await self._cancel(keys=[_wait(tenant_id), _beat(tenant_id)], args=[ticket])

    async def leave(self, tenant_id: UUID) -> None:
        await self._leave(keys=[_key(tenant_id)])


def _key(tenant_id: UUID) -> str:
    return f"gate:l:{tenant_id}"           # eski sayaç (`gate:<kiracı>`, dize) ile tür çakışmasın


def _wait(tenant_id: UUID) -> str:
    return f"gate:w:{tenant_id}"


def _beat(tenant_id: UUID) -> str:
    return f"gate:b:{tenant_id}"


class RedisGateProbe:
    """Kapı yükü salt okuma (operatör kokpiti, ADR-087): süresi dolmamış kira ve sinyali taze bekleyen sayısı.
    ACL: `%R~gate:*` + `zcount` yeter (yazma yok)."""

    def __init__(self, redis: Redis) -> None:
        self._r = redis

    async def load(self, tenant_ids: list[UUID]) -> dict[UUID, GateLoad]:
        now, out = time.time(), {}
        for tenant in tenant_ids:
            active = await self._r.zcount(_key(tenant), now - LEASE_S, "+inf")
            waiting = await self._r.zcount(_beat(tenant), now - BEAT_S, "+inf")
            out[tenant] = GateLoad(int(active), int(waiting))
        return out

