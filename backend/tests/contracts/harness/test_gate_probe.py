"""harness `GateProbe` (ANAYASA §9 sözleşme testi; ADR-087 operatör kokpiti). Aynı testler süreç içi kapının yük
okumasına (`FakeGateProbe` + `ConcurrencyGate`, sahte) ve gerçek Redis'e (`RedisGateProbe` + `RedisGate`,
`tests/fixtures/redis.py`; CI'da).

Kullanıcı tarafı — ops-api kapasite görünümü (`OpsCapacityService`) şuna dayanır:
- verilen her kurum için bir `GateLoad` döner, kapıya hiç girmemiş kurum 0 / 0; boş liste boş sözlük;
- `active` kapıdaki süren kira sayısı, `waiting` sıradaki bekleyen; çıkan kira ve sıradan vazgeçen düşer;
- kurumlar ayrıdır (bir kurumun yükü ötekine yazılmaz).
Kiranın süre aşımıyla düşmesi kapının sözleşmesinde (`test_gate.py`, enjekte saatle); `RedisGateProbe` duvar saatini
kullandığı için burada süre ilerletilmez.
"""
import uuid

import pytest

from modules.harness.adapters.redis_gate import RedisGate, RedisGateProbe
from modules.harness.contract import GateLoad, GateProbe
from modules.harness.services.agent_runner import ConcurrencyGate
from tests.contracts.harness.fakes import FakeGateProbe


@pytest.fixture(params=["sahte", "redis"])
def gate(request):
    """→ (kapı, yük okuyucu): aynı kapı durumunu okuyan iki uygulama."""
    if request.param == "sahte":
        g = ConcurrencyGate()
        return g, FakeGateProbe(g)
    redis = request.getfixturevalue("redis")
    return RedisGate(redis), RedisGateProbe(redis)


async def test_load_counts_live_leases_and_waiters_per_tenant(gate):
    g, probe = gate
    p: GateProbe = probe
    busy, idle = uuid.uuid4(), uuid.uuid4()
    first = await g.enter(busy, 2)
    assert first and await g.enter(busy, 2)
    assert await g.join(busy, 2, "bekleyen-1") == 1
    assert await g.join(busy, 2, "bekleyen-2") == 2
    assert await p.load([busy, idle]) == {busy: GateLoad(2, 2), idle: GateLoad(0, 0)}

    await g.leave(busy, first)                              # çıkan kira ve sıradan vazgeçen düşer
    await g.cancel(busy, "bekleyen-1")
    assert await p.load([busy]) == {busy: GateLoad(1, 1)}
    assert await p.load([idle]) == {idle: GateLoad(0, 0)}   # kurumlar ayrı
    assert await p.load([]) == {}
