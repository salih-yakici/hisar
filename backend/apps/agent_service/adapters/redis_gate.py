"""Gate'in Redis uygulaması (ADR-048, ADR-050): agent-service ve runs-worker kopyaları arasında ortak kiracı kapısı.

Kapı `gate:l:<kiracı>` sıralı kümesi: her giriş bir **kira** (üye = rastgele kimlik, skor = giriş zamanı). Giriş atomik
(Lua): süresi (`LEASE_S`) dolmuş kiralar silinir, kalan sayı sınırdaysa reddedilir, değilse kira eklenir. Çıkış en
eski kirayı siler (sayı doğru kalır). Bir kopya çökerse ya da akış hiç başlatılmadığı için çıkış çağrılmazsa sızan
kira en geç `LEASE_S` sonra kendiliğinden düşer — eski sayaç her girişte süresini yenilediği için sızıntı trafik
sürdükçe hiç düşmüyordu (2026-10-12 e2e: kiracı 3/3'te takıldı, her istek `agent_busy`).
"""
from __future__ import annotations

import secrets
import time
from uuid import UUID

from redis.asyncio import Redis

LEASE_S = 1800          # en uzun asistan koşusundan uzun (araç zaman aşımı × tur + alt asistan)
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

    async def try_enter(self, tenant_id: UUID, limit: int) -> bool:
        return bool(await self._enter(keys=[_key(tenant_id)],
                                      args=[limit, time.time(), LEASE_S, secrets.token_hex(8)]))

    async def leave(self, tenant_id: UUID) -> None:
        await self._leave(keys=[_key(tenant_id)])


def _key(tenant_id: UUID) -> str:
    return f"gate:l:{tenant_id}"           # eski sayaç (`gate:<kiracı>`, dize) ile tür çakışmasın
