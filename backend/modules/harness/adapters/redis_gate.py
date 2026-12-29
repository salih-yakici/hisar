"""Gate'in Redis uygulaması (ADR-048, ADR-050): agent-service ve runs-worker kopyaları arasında ortak kiracı kapısı.

Kapı `gate:l:<kiracı>` sıralı kümesi: her giriş bir **kira** (üye = kira kimliği, skor = son tazeleme). Giriş atomik
(Lua): süresi (`LEASE_S`) dolmuş kiralar silinir, kalan sayı sınırdaysa reddedilir, değilse kira eklenir. Tutan koşu
kirayı `HEARTBEAT_S` aralıkla tazeler (DZ3 A2); çıkış yalnızca kendi kirasını siler. Bir kopya çökerse ya da çıkış hiç
çalışmazsa tazelenmeyen kira en geç `LEASE_S` sonra kendiliğinden düşer. Sayım kurum başına tek `ZCOUNT`: sıralı küme
(alan başına süre aşımlı karma `HEXPIRE` yerine) bu yüzden.

Sıra (ADR-087): `gate:w:<kiracı>` bekleyenler (skor = sıraya giriş, ilk gelen ilk girer), `gate:b:<kiracı>` yaşam
sinyali (skor = son `join`). Bekleyen her `join`'de sinyalini tazeler; sinyali `BEAT_S`'den eski bekleyen (istemci
koptu, süreç çöktü) sıradan düşer, arkasındakileri tutmaz. Giriş, kişinin sıradaki yeri boş yer sayısından küçükse;
girenin kira kimliği bileti.
"""
from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from typing import Any, cast
from uuid import UUID

import anyio
from redis.asyncio import Redis
from redis.commands.core import AsyncScript

from modules.harness.contract import GateLoad
from modules.harness.domain.gate import LEASE_S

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
  redis.call('ZADD', KEYS[1], now, ARGV[4])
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
_RENEW = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', tonumber(ARGV[2]) - tonumber(ARGV[3]))
if not redis.call('ZRANK', KEYS[1], ARGV[1]) then return 0 end
redis.call('ZADD', KEYS[1], 'XX', ARGV[2], ARGV[1])
redis.call('EXPIRE', KEYS[1], ARGV[3])
return 1
"""
_LEAVE = """
redis.call('ZREM', KEYS[1], ARGV[1])
if redis.call('ZCARD', KEYS[1]) == 0 then redis.call('DEL', KEYS[1]) end
return 1
"""


class RedisGate:
    def __init__(self, redis: Redis, clock: Callable[[], float] = time.time, space: str = "gate") -> None:
        """`clock`: kira skorlarının saati (duvar saati; kopyalar arasında ortak). `space`: anahtar ad alanı; koşu
        kapısından ayrı kapılar (kod çalıştırma, CAK) `gate:` altında kendi adıyla (Redis yetkisi `~gate:*`)."""
        self._r, self._clock, self._space = redis, clock, space
        self._enter = redis.register_script(_ENTER)
        self._renew = redis.register_script(_RENEW)
        self._leave = redis.register_script(_LEAVE)
        self._join = redis.register_script(_JOIN)
        self._cancel = redis.register_script(_CANCEL)

    def _name(self, kind: str, tenant_id: UUID) -> str:
        return f"{self._space}:{kind}:{tenant_id}"

    async def enter(self, tenant_id: UUID, limit: int) -> str | None:
        lease = secrets.token_hex(8)
        entered = await _run(self._enter, [self._name("l", tenant_id)], [limit, self._clock(), LEASE_S, lease])
        return lease if entered else None

    async def join(self, tenant_id: UUID, limit: int, ticket: str) -> int:
        return int(await _run(self._join, [self._name(kind, tenant_id) for kind in "lwb"],
                              [limit, self._clock(), LEASE_S, ticket, BEAT_S]))

    async def cancel(self, tenant_id: UUID, ticket: str) -> None:
        await self._cancel(keys=[self._name("w", tenant_id), self._name("b", tenant_id)], args=[ticket])

    async def renew(self, tenant_id: UUID, lease: str) -> bool:
        return bool(await _run(self._renew, [self._name("l", tenant_id)], [lease, self._clock(), LEASE_S]))

    async def leave(self, tenant_id: UUID, lease: str) -> None:
        """İptal edilmiş kapsamda da tamamlanır (`CancelScope(shield=True)`, ADR-050): istemci koptuğunda Starlette
        isteği anyio ile iptal eder, korumasız Redis çağrısı yarıda kalırdı."""
        with anyio.CancelScope(shield=True):
            await self._leave(keys=[self._name("l", tenant_id)], args=[lease])


async def _run(script: AsyncScript, keys: list[str], args: list[str | int | float]) -> Any:
    """Lua betiğinin sonucu: betiğin döndürdüğü sayı (redis-py dönüşü yazmıyor; dış kütüphane tip sınırı)."""
    return cast(Any, await script(keys=keys, args=args))


def _key(tenant_id: UUID) -> str:
    return f"gate:l:{tenant_id}"           # eski sayaç (`gate:<kiracı>`, dize) ile tür çakışmasın


def _beat(tenant_id: UUID) -> str:
    return f"gate:b:{tenant_id}"


class RedisGateProbe:
    """Kapı yükü salt okuma (operatör kokpiti, ADR-087): süresi dolmamış kira ve sinyali taze bekleyen sayısı.
    ACL: `%R~gate:*` + `zcount` yeter (yazma yok)."""

    def __init__(self, redis: Redis) -> None:
        self._r = redis

    async def load(self, tenant_ids: list[UUID]) -> dict[UUID, GateLoad]:
        now, out = time.time(), dict[UUID, GateLoad]()
        for tenant in tenant_ids:
            active = await self._r.zcount(_key(tenant), now - LEASE_S, "+inf")
            waiting = await self._r.zcount(_beat(tenant), now - BEAT_S, "+inf")
            out[tenant] = GateLoad(int(active), int(waiting))
        return out

