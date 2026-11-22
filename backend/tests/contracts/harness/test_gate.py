"""harness `Gate` portu (ANAYASA §9 sözleşme testi, §5 kira + yaşam sinyali; DZ3 A2). Aynı testler süreç içi
uygulamaya (`ConcurrencyGate`, sahte) ve gerçek Redis'e (`RedisGate`, compose'taki özetli imaj, testcontainers).

Sağlayıcı tarafı: giriş kimlikli kira döner; tazelenen kira durur, yaşam sinyali kesilen kira `LEASE_S` sonra düşer ve
yeri açılır; çıkış yalnızca kendi kirasını siler (başka girişin kirası etkilenmez, ikinci çıkış zararsız); sıradan
giren kişinin kira kimliği bileti; çıkış iptal edilmiş kapsamda da tamamlanır (istemci koptu, ADR-050). Saat enjekte
edilir: süre beklemeden ilerletilir.
"""
import asyncio
import re
import time
import uuid

import anyio
import pytest
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisDown
from testcontainers.core.container import DockerContainer

from hisar_core.config import INFRA_DIR
from modules.harness.adapters.redis_gate import RedisGate
from modules.harness.domain.gate import HEARTBEAT_S, LEASE_S
from modules.harness.services.agent_runner import ConcurrencyGate

IMAGE = re.search(r"image:\s*(redis:\S+)", (INFRA_DIR / "compose.yml").read_text()).group(1)


class Clock:
    def __init__(self) -> None:
        self.now = time.time()

    def __call__(self) -> float:
        return self.now


@pytest.fixture(scope="module")
def redis_url():
    with DockerContainer(IMAGE).with_exposed_ports(6379) as container:
        yield f"redis://{container.get_container_host_ip()}:{container.get_exposed_port(6379)}/0"


@pytest.fixture(params=["sahte", "redis"])
async def gate(request):
    clock = Clock()
    if request.param == "sahte":
        yield ConcurrencyGate(clock), clock
        return
    redis = Redis.from_url(request.getfixturevalue("redis_url"))
    for _ in range(100):                                    # konteyner ayağa kalkana kadar
        try:
            await redis.ping()
            break
        except RedisDown:
            await asyncio.sleep(0.1)
    yield RedisGate(redis, clock), clock
    await redis.aclose()


async def test_heartbeat_keeps_lease_and_silent_lease_drops_after_its_term(gate):
    gate, clock = gate
    tenant = uuid.uuid4()
    lease = await gate.enter(tenant, 1)
    assert lease and await gate.enter(tenant, 1) is None
    for _ in range(8):                                      # yaşam sinyali sürdükçe kira kira süresini aşar
        clock.now += HEARTBEAT_S
        assert await gate.renew(tenant, lease)
    assert await gate.enter(tenant, 1) is None
    clock.now += LEASE_S + 1                                # sinyal kesildi (süreç çöktü, bırakma çalışmadı)
    other = await gate.enter(tenant, 1)
    assert other and other != lease                         # süresi dolan kira düştü, yer açıldı
    assert not await gate.renew(tenant, lease)              # düşen kira geri gelmez
    await gate.leave(tenant, other)


async def test_leave_removes_only_its_own_lease(gate):
    gate, _ = gate
    tenant = uuid.uuid4()
    first, second = await gate.enter(tenant, 2), await gate.enter(tenant, 2)
    assert first and second and await gate.enter(tenant, 2) is None
    await gate.leave(tenant, first)
    await gate.leave(tenant, first)                         # ikinci çıkış başkasının kirasını silmez
    assert await gate.renew(tenant, second)
    third = await gate.enter(tenant, 2)
    assert third and await gate.enter(tenant, 2) is None    # ikinci hâlâ yer tutuyor
    await gate.leave(tenant, second)
    await gate.leave(tenant, third)
    assert await gate.enter(tenant, 2)


async def test_queue_entry_holds_the_ticket_as_lease(gate):
    gate, clock = gate
    tenant = uuid.uuid4()
    held = await gate.enter(tenant, 1)
    assert await gate.join(tenant, 1, "bilet-a") == 1       # dolu: sırada
    await gate.leave(tenant, held)
    assert await gate.join(tenant, 1, "bilet-a") == 0       # girdi: kira kimliği bilet
    clock.now += HEARTBEAT_S
    assert await gate.renew(tenant, "bilet-a")
    await gate.leave(tenant, "bilet-a")
    assert await gate.enter(tenant, 1)


async def test_leave_completes_inside_a_cancelled_scope(gate):
    """Starlette istemci kopunca isteği anyio ile iptal eder; `finally` içindeki çıkış yine tamamlanmalı."""
    gate, _ = gate
    tenant = uuid.uuid4()
    lease = await gate.enter(tenant, 1)

    async def request():
        try:
            await anyio.sleep(10)
        finally:
            await gate.leave(tenant, lease)
    async with anyio.create_task_group() as tg:
        tg.start_soon(request)
        await anyio.sleep(0.01)
        tg.cancel_scope.cancel()
    other = await gate.enter(tenant, 1)
    assert other                                            # kira bırakıldı
    await gate.leave(tenant, other)
