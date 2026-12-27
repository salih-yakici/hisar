"""connections `ConnectionHealth` ve zamanlanmış yoklama (ANAYASA §9 sözleşme testi; ARC adım 4): aynı gerçek servisler
sahte kapsama ve Postgres'e (RLS) karşı.

Kullanıcı tarafı — portalın "Şimdi denetle" düğmesi ve bağlantı listesi şuna dayanır:
- onaysız bağlantı 409, izinsiz 403, başka kurum 404, sınır 429, Redis hatası: hiçbirinde dış çağrı yok (G-T10);
- geçit sonuç bildirmediyse `measured=False`, kayıt değişmez (D9);
- kişisel hesaplı bağlantı yalnız basanın hesabıyla denetlenir, kimlik hatası kaydedilmez;
- listede REST bağlantısının durumu uçlarının en kötüsü, uç sayısıyla.
Yoklama: bir bağlantının ya da kurumun hatası ötekini durdurmaz (G-T11); kişisel kip, REST, onaysız ve süresi gelmeyen
yoklanmaz; aralık 0 = kapalı.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.connections.contract import ConnectionHealth, Health, HealthStatus
from modules.connections.domain.api_tools import manual_operation
from modules.connections.ports import ApiCheck
from modules.connections.services.api_connections_service import ApiConnectionsService
from modules.connections.services.connection_health import ConnectionHealthService, HealthPoller, is_due
from modules.connections.services.mcp_service import McpService
from tests.contracts.connections.fakes import FakeApiBridge, FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import BOX, code, made
from tests.contracts.platform.fakes import FakeRateLimiter

DESC = "Personel numarasına göre kalan yıllık izin gününü getirir."
READ, SLOW, WRITE = (manual_operation({"method": m, "path": f"/{n}", "name": n, "description": DESC})
                     for m, n in (("get", "oku"), ("get", "yavas"), ("post", "yaz")))
SLOW_H = Health(HealthStatus.SLOW, None, 4000)


class DownLimiter:
    async def hit(self, bucket, limit, window_s):
        raise ConnectionError("redis yok")


class Directory:
    def __init__(self, *ids):
        self._ids = ids

    async def tenant_ids(self):
        return list(self._ids)


def limited(side, **values):
    """Kapsam: kısıtlar testin değerleriyle (kurum satırı yazılmaz)."""
    @asynccontextmanager
    async def scope(tenant):
        async with side.scope(tenant) as uow:
            real = uow.effective_limits

            async def effective():
                return {**await real(), **{Limit(k): v for k, v in values.items()}}
            uow.effective_limits = effective
            yield uow
    return scope


def service(side, limiter=None, scope=None):
    gw, bridge = FakeMcpGateway(), FakeApiBridge()
    svc: ConnectionHealth = ConnectionHealthService(scope or side.scope, gw, limiter or FakeRateLimiter(), bridge)
    return svc, gw, bridge


async def stored(side, tenant, connection_id):
    async with side.scope(tenant) as uow:
        return (await uow.mcp.get(connection_id)).health


async def rest(side, m, *ops, **kw):
    c = await m.new(kind="api", **kw)
    async with side.scope(side.acme) as uow:
        await uow.api_connections.create(c.id, "none", None, None, "manual", None, None, list(ops))
    return c


async def refused(svc, actor, connection_id):
    with pytest.raises(AppError) as e:
        await svc.check(actor, connection_id)
    return code(e)


async def test_refusals_never_call_out(scope):
    svc, gw, bridge = service(scope)
    owner = scope.actor()
    async with made(scope) as m:
        pending, opening = await m.new(approved=False), await m.new(provisioned=False)
        api_pending = await rest(scope, m, READ, approved=False)
        ok, api = await m.new(), await rest(scope, m, READ)
        for c in (pending, opening, api_pending):
            assert await refused(svc, owner, c.id) == ("mcp_not_approved", 409)
        for c in (ok, api):
            assert await refused(svc, scope.actor(role=Role.MEMBER, subject="kc-uye"), c.id) == ("forbidden", 403)
            assert await refused(svc, scope.actor(scope.globex), c.id) == ("not_found", 404)
            down, gw2, bridge2 = service(scope, DownLimiter())
            with pytest.raises(ConnectionError):
                await down.check(owner, c.id)
            assert gw2.probes == bridge2.checks == []
    assert gw.probes == bridge.checks == []


async def test_rate_limits_count_before_the_call(scope):
    svc, gw, _ = service(scope, scope=limited(scope, connection_checks_per_hour=2))
    owner = scope.actor()
    async with made(scope) as m:
        a, b, c = [await m.new() for _ in range(3)]
        await svc.check(owner, a.id)
        assert await refused(svc, owner, a.id) == ("rate_limited", 429)           # bağlantı başına tek denetim
        await svc.check(owner, b.id)
        assert await refused(svc, owner, c.id) == ("rate_limited", 429)           # kurumun saatlik sınırı
        assert len(gw.probes) == 2


async def test_mcp_check_records_only_what_the_gateway_reports(scope):
    owner = scope.actor()
    async with made(scope) as m:
        c = await m.new(identity_mode="mixed")
        for outcome, expected in ((("timeout", 5), "unreachable"), (("ok", 5000), "slow"), (("ok", 5), "ok")):
            svc, gw, _ = service(scope)
            gw.outcomes[c.server_name] = outcome
            done = await svc.check(owner, c.id)
            assert (done.measured, done.connection.health.status, done.operations) == (True, expected, {})
            assert (await stored(scope, scope.acme, c.id)).status == expected
            assert gw.probes == [(c.server_name, None)]                        # karma kipte kurum hesabı
        for outcome in (("internal", 5), AppError("mcp_unreachable", 502, "x")):
            svc, gw, _ = service(scope)
            gw.outcomes[c.server_name] = outcome
            assert (await svc.check(owner, c.id)).measured is False
            assert (await stored(scope, scope.acme, c.id)).status == "ok"


async def test_personal_account_check(scope):
    svc, gw, _ = service(scope)
    owner = scope.actor()
    async with made(scope) as m:
        c = await m.new(identity_mode="user")
        assert await refused(svc, owner, c.id) == ("mcp_user_auth_required", 409)
        assert gw.probes == []
        async with scope.scope(scope.acme) as uow:
            await uow.mcp.link_user(c.id, owner.subject)
        gw.user_tokens = {(c.server_id, owner.subject): object()}
        gw.outcomes[c.server_name] = ("auth_required", 5)
        assert await refused(svc, owner, c.id) == ("mcp_user_auth_required", 409)
        assert await stored(scope, scope.acme, c.id) == Health()                 # kişinin sorunu kaydedilmez
        svc2, _, _ = service(scope)
        svc2._gateway = gw
        gw.outcomes[c.server_name] = ("ok", 5)
        assert (await svc2.check(owner, c.id)).connection.health.status == "ok"
        assert {who for _, who in gw.probes} == {owner.subject}


async def test_rest_check_and_derived_list(scope):
    svc, gw, bridge = service(scope)
    owner = scope.actor()
    mcp = McpService(scope.scope, gw, FakeResolver(), {})
    async with made(scope) as m:
        c, writes, empty = await rest(scope, m, READ, SLOW, WRITE), await rest(scope, m, WRITE), await rest(scope, m)
        for only_writing in (writes, empty):                                     # portal da koşulu arar: köprüye gitmez
            assert (await svc.check(owner, only_writing.id)).connection.health == Health()
        assert bridge.checks == []
        async with scope.scope(scope.acme) as uow:
            await uow.api_connections.record_health(c.id, READ, Health(HealthStatus.OK, None, 5), every_s=0)
            await uow.api_connections.record_health(c.id, SLOW, SLOW_H, every_s=0)
        bridge.report = ApiCheck({"yavas": "example_missing"}, 1)
        done = await svc.check(owner, c.id)
        assert bridge.checks == [(scope.acme, c.id)] and gw.probes == []
        assert {n: h.status for n, h in done.operations.items()} == {"oku": "ok", "yavas": "slow", "yaz": "unknown"}
        assert (done.skipped, done.unfinished, done.measured) == ({"yavas": "example_missing"}, 1, True)
        assert (done.connection.health.status, done.connection.operation_count) == ("slow", 3)
        listed = {x.id: x for x in await mcp.list(owner)}
        assert (listed[c.id].health.status, listed[c.id].operation_count) == ("slow", 3)
        assert (listed[empty.id].health, listed[empty.id].operation_count) == (Health(), 0)
        assert c.id not in {x.id for x in await mcp.list(scope.actor(scope.globex))}


async def test_new_credentials_forget_only_the_auth_failure(scope):
    """Kimlik yenilenince eski kimliğin hatası kalmaz; öteki durumlar ve komşu kayıtlar değişmez."""
    owner, gw = scope.actor(), FakeMcpGateway()
    mcp = McpService(scope.scope, gw, FakeResolver(), {})
    api = ApiConnectionsService(scope.scope, FakeApiBridge(), FakeResolver(), BOX, None, None)
    failed = Health(HealthStatus.AUTH_FAILED, "rejected", 5)
    async with made(scope) as m:
        c, other, slow, rested = await m.new(), await m.new(), await m.new(), await rest(scope, m, READ, SLOW, WRITE)
        async with scope.scope(scope.acme) as uow:
            for x, h in ((c, failed), (other, failed), (slow, SLOW_H)):
                await uow.mcp.set_health(x.id, h)
            await uow.api_connections.record_health(rested.id, READ, failed, every_s=0)
            await uow.api_connections.record_health(rested.id, SLOW, SLOW_H, every_s=0)
        for x in (c, slow):
            gw.servers[str(x.id)] = {}
        assert (await mcp.update_credentials(owner, c.id, "bearer", "yeni")).health == Health()
        await mcp.update_credentials(owner, slow.id, "bearer", "yeni")
        assert await stored(scope, scope.acme, c.id) == Health()                 # zamanı da boş: ilk turda yoklanır
        assert (await stored(scope, scope.acme, other.id)).status == "auth_failed"
        assert (await stored(scope, scope.acme, slow.id)).status == "slow"
        await api.update_credentials(owner, rested.id, "bearer", None, "yeni")
        async with scope.scope(scope.acme) as uow:
            health = await uow.api_connections.operations_health(rested.id)
        assert health["oku"] == Health() and health["yavas"].status == "slow"


async def test_poll_two_tenants_and_who_is_skipped(scope):
    gw = FakeMcpGateway()
    async with made(scope) as m:
        bad, good = await m.new(), await m.new(scope.globex)
        broken = await m.new()
        skipped = [await m.new(identity_mode="user"), await m.new(approved=False), await rest(scope, m, READ)]
        gw.outcomes |= {bad.server_name: AppError("mcp_unreachable", 502, "x"), broken.server_name: RuntimeError("x"),
                        good.server_name: ("upstream_error", 5)}
        poller = HealthPoller(Directory(scope.acme, scope.globex), scope.scope, gw)
        assert await poller.run() >= 1
        polled = [name for name, _ in gw.probes]
        assert {bad.server_name, broken.server_name, good.server_name} <= set(polled)
        assert not {c.server_name for c in skipped} & set(polled)
        assert (await stored(scope, scope.globex, good.id)).status == "unreachable"
        assert await stored(scope, scope.acme, bad.id) == Health()
        gw.probes.clear()
        await poller.run()                                                       # süresi gelmedi / ölçülemeyen yeniden
        names = {name for name, _ in gw.probes}
        assert good.server_name not in names and bad.server_name in names


async def test_interval_counts_from_the_round_not_from_the_answer(scope):
    """Kayıt yoklama bitince yazılır: tur + birkaç saniye. 10 dakikalık aralık 10. dakikadaki turda dolar, 15.'de değil."""
    async with made(scope) as m:
        c = await m.new()
    tour = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
    for late in (1, 60):
        seen = replace(c, health=Health(HealthStatus.OK, checked_at=tour + timedelta(seconds=late)))
        assert [is_due(seen, 10, tour + timedelta(minutes=n)) for n in (5, 10)] == [False, True]
        assert is_due(seen, 5, tour + timedelta(minutes=5)) and not is_due(seen, 15, tour + timedelta(minutes=10))


async def test_poll_survives_a_failing_tenant_and_zero_is_off(scope):
    gw = FakeMcpGateway()

    @asynccontextmanager
    async def half(tenant):
        if tenant == scope.acme:
            raise RuntimeError("veritabanı yok")
        async with scope.scope(tenant) as uow:
            yield uow
    async with made(scope) as m:
        c = await m.new(scope.globex)
        await HealthPoller(Directory(scope.acme, scope.globex), half, gw).run()
        assert (await stored(scope, scope.globex, c.id)).status == "ok"
        d, off = await m.new(scope.globex), FakeMcpGateway()
        closed = limited(scope, connection_health_interval_min=0)
        assert await HealthPoller(Directory(scope.globex), closed, off).run() == 0
        assert off.probes == [] and await stored(scope, scope.globex, d.id) == Health()
