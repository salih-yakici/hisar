"""Bağlantı sağlığı (ARC): "Şimdi denetle" ve MCP bağlantılarının zamanlanmış yoklaması. Yalnızca onaylı ve kurulu
bağlantı denenir; araç çağrılmaz, katalog ve açık araçlar değişmez. REST uçlarını köprü dener ve yazar
(`services/bridge.py`), burada koşullar aynen aranır.

Loga yalnızca durum, neden kodu ve süre yazılır (ANAYASA §7.7)."""
from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.ratelimit import PER_HOUR, PER_MINUTE, RateBucket
from modules.connections.contract import (
    MCP_USER_AUTH_REQUIRED,
    ConnectionCheck,
    ConnectionKind,
    Health,
    HealthStatus,
    McpConnection,
)
from modules.connections.domain import health as rules
from modules.connections.domain.api_tools import Operation
from modules.connections.ports import ApiBridge, ConnectionsScope, GatewayProbe, McpGateway, RateLimiter
from modules.connections.services.tool_opening import found
from modules.platform.contract import TenantDirectory

log = logging.getLogger("hisar.mcp")

CHECK_BUCKET = RateBucket("connection-check", PER_HOUR, "connection_checks_per_hour")          # kurum başına
# Bağlantı başına aynı anda tek denetim: pencere en uzun denetimden (köprüde 25 sn, geçitte 30 sn) uzun
CHECKS_PER_MINUTE = 1
SINGLE_CHECK_BUCKET = RateBucket("connection-check-single", PER_MINUTE, "checks_per_minute")
ROUND_SLACK = timedelta(minutes=2)    # tur aralığından (5 dk) kısa: aynı tur iki kez sayılmaz
POLL_PARALLEL = 8                    # bütün kurumlarda aynı anda en çok bu kadar yoklama


class ConnectionHealthService:
    def __init__(self, scope: ConnectionsScope, gateway: McpGateway, limiter: RateLimiter,
                 bridge: ApiBridge | None) -> None:
        """`bridge`: köprüsüz kurulumda None (REST denetimi kapalı, MCP denetimi çalışır)."""
        self._scope, self._gateway, self._limiter, self._bridge = scope, gateway, limiter, bridge

    async def check(self, actor: Principal, connection_id: UUID) -> ConnectionCheck:
        actor.require(Perm.CONNECTIONS_MANAGE)
        tenant_id = actor.tenant_id
        async with self._scope(tenant_id) as uow:
            connection = found(await uow.mcp.get(connection_id))
            limits = await uow.effective_limits()
            linked = connection.tenant_credentials() or connection_id in await uow.mcp.links_of(actor.subject)
            ops = (await uow.api_connections.operations(connection_id)
                   if connection.kind == ConnectionKind.API else [])
        if not rules.active(connection):
            raise AppError("mcp_not_approved", 409, "Yalnızca onaylı ve kurulu bağlantı denetlenir")
        if not linked:
            raise AppError(*MCP_USER_AUTH_REQUIRED)
        if not await self._limiter.hit(SINGLE_CHECK_BUCKET.key(tenant_id, connection_id), CHECKS_PER_MINUTE,
                                       SINGLE_CHECK_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Bu bağlantı az önce denetlendi; bir dakika sonra yeniden dene")
        if not await self._limiter.hit(CHECK_BUCKET.key(tenant_id), limits[Limit.CONNECTION_CHECKS_PER_HOUR],
                                       CHECK_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Kurumun saatlik denetim sınırı doldu; daha sonra dene")
        if connection.kind == ConnectionKind.API:
            return await self._check_api(tenant_id, connection, [o for o in ops if rules.checkable(o)])
        return await self._check_mcp(actor, connection, limits[Limit.CONNECTION_CHECK_TIMEOUT_S],
                                     limits[Limit.CONNECTION_SLOW_MS])

    async def _check_api(self, tenant_id: UUID, connection: McpConnection,
                         checkable: list[Operation]) -> ConnectionCheck:
        skipped: dict[str, str] = {}
        unfinished = 0
        if checkable:                                        # yalnızca yazan uçlar varsa köprüye gidilmez
            if self._bridge is None:
                raise AppError("api_bridge_disabled", 503, "REST API bağlantısı bu kurulumda kapalı")
            done = await self._bridge.check(tenant_id, connection.id)
            skipped, unfinished = done.skipped, done.unfinished
        async with self._scope(tenant_id) as uow:
            current = found(await uow.mcp.get(connection.id))
            seen = await uow.api_connections.operations_health(connection.id)
        return ConnectionCheck(rules.with_operations(current, seen.values()), seen, skipped, unfinished)

    async def _check_mcp(self, actor: Principal, connection: McpConnection, timeout_s: int,
                         slow_ms: int) -> ConnectionCheck:
        personal = not connection.tenant_credentials()
        try:
            if personal:                                     # yalnızca basan yöneticinin kendi hesabı
                probe = await self._gateway.probe_as(connection.server_name, connection.server_id or "",
                                                     actor.subject, timeout_s)
            else:
                probe = await self._gateway.probe(connection.server_name, timeout_s)
        except AppError as exc:
            if exc.code == MCP_USER_AUTH_REQUIRED[0]:
                raise
            return ConnectionCheck(connection, measured=False)
        health = _judged(probe, slow_ms)
        if health is None:
            return ConnectionCheck(connection, measured=False)
        if personal and health.status == HealthStatus.AUTH_FAILED:        # kişinin sorunu: kaydedilmez
            raise AppError(*MCP_USER_AUTH_REQUIRED)
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.set_health(connection.id, health)
            updated = found(await uow.mcp.get(connection.id))
        return ConnectionCheck(updated)


class HealthPoller:
    """Zamanlanmış iş `connections.check_health`: kurumun `connection_health_interval_min` aralığı dolan MCP
    bağlantıları. Kişisel kip (kurum kimliği yok) ve REST yoklanmaz. Üst üste binen tur zararsız: yalnızca okur ve son
    görülen durumu yazar."""

    def __init__(self, directory: TenantDirectory, scope: ConnectionsScope, gateway: McpGateway) -> None:
        self._directory, self._scope, self._gateway = directory, scope, gateway

    async def run(self) -> int:
        """Durumu yazılan bağlantı sayısı. Bir kurumun ya da bağlantının hatası ötekileri durdurmaz."""
        slots = asyncio.Semaphore(POLL_PARALLEL)
        done = await asyncio.gather(*(self._tenant(t, slots) for t in await self._directory.tenant_ids()))
        if any(done):
            log.info("mcp.health_polled", extra={"connections": sum(done)})
        return sum(done)

    async def _tenant(self, tenant_id: UUID, slots: asyncio.Semaphore) -> int:
        try:
            async with slots, self._scope(tenant_id) as uow:
                limits = await uow.effective_limits()
                every = limits[Limit.CONNECTION_HEALTH_INTERVAL_MIN]
                now = datetime.now(UTC)
                due = [c for c in await uow.mcp.list() if is_due(c, every, now)] if every > 0 else []
        except Exception:
            log.warning("mcp.health_poll_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
            return 0
        done = await asyncio.gather(*(self._poll(tenant_id, c, slots, limits[Limit.CONNECTION_CHECK_TIMEOUT_S],
                                                 limits[Limit.CONNECTION_SLOW_MS]) for c in due))
        return sum(done)

    async def _poll(self, tenant_id: UUID, connection: McpConnection, slots: asyncio.Semaphore, timeout_s: int,
                    slow_ms: int) -> bool:
        async with slots:
            try:
                health = _judged(await self._gateway.probe(connection.server_name, timeout_s), slow_ms)
                if health is None:
                    return False
                async with self._scope(tenant_id) as uow:
                    await uow.mcp.set_health(connection.id, health)
            except AppError as exc:                          # geçit sonuç bildirmedi: durum değişmez
                log.info("mcp.health_unmeasured", extra={"error": exc.code})
                return False
            except Exception:
                log.warning("mcp.health_poll_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
                return False
        log.info("mcp.health", extra={"status": health.status, "error": health.reason, "ms": health.latency_ms})
        return True


def _judged(probe: GatewayProbe, slow_ms: int) -> Health | None:
    return rules.of_gateway(probe.outcome, probe.latency_ms, slow_ms)


def is_due(connection: McpConnection, every_min: int, now: datetime) -> bool:
    """Bu turda yoklanır mı. Kayıt zamanı turun başı değil yanıtın geldiği andır; pay olmazsa aralık bir tur uzar."""
    if connection.kind != ConnectionKind.MCP or not rules.active(connection) or not connection.tenant_credentials():
        return False
    checked = connection.health.checked_at
    return checked is None or now - checked >= timedelta(minutes=every_min) - ROUND_SLACK
