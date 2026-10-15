"""Kiracı eşzamanlılık kapısı (ADR-048/050) gerçek Redis'te, ajan kullanıcısının ACL'iyle: sınır, çıkış, süresi dolan
kiranın kendiliğinden düşmesi (sızan slot kalıcı olmaz)."""
import asyncio
import uuid

import pytest
from redis.asyncio import Redis
from redis.exceptions import ConnectionError

from apps.agent_service.adapters import redis_gate
from apps.agent_service.config import get_agent_settings

pytestmark = pytest.mark.live


@pytest.fixture
async def agent_redis():
    url = get_agent_settings().agent_redis_url
    if not url:
        pytest.skip("AGENT_REDIS_URL yok")
    r = Redis.from_url(url)
    try:
        await r.ping()
    except ConnectionError:
        pytest.skip("Redis çalışmıyor (make up)")
    yield r
    await r.aclose()


async def test_gate_limits_releases_and_expires_leaked_lease(agent_redis, monkeypatch):
    gate, tenant = redis_gate.RedisGate(agent_redis), uuid.uuid4()
    assert await gate.try_enter(tenant, 2) and await gate.try_enter(tenant, 2)
    assert not await gate.try_enter(tenant, 2)
    await gate.leave(tenant)
    assert await gate.try_enter(tenant, 2)
    await gate.leave(tenant)
    await gate.leave(tenant)
    assert not await agent_redis.exists(f"gate:l:{tenant}")                 # boşalınca anahtar silinir

    monkeypatch.setattr(redis_gate, "LEASE_S", 1)
    assert await gate.try_enter(tenant, 1)                                 # çıkışı hiç çağrılmayacak (sızıntı)
    assert not await gate.try_enter(tenant, 1)
    await asyncio.sleep(1.2)
    assert await gate.try_enter(tenant, 1)                                 # süresi dolan kira düştü
    await gate.leave(tenant)
