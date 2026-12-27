"""Köprü (ADR-051): kurumun REST işlemlerini MCP araçları olarak listeler ve çağırır.

İçerik loglanmaz (ANAYASA §7.7): yalnızca işlem adı, durum kodu, süre. Bağlantı ya da işlem yoksa (silindi, kiracı
uyuşmadı) araç yok sayılır — RLS + açık tenant_id ile başka kurumun bağlantısı hiçbir zaman okunmaz (ANAYASA §7.1).
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.connections.contract import TOOL_OUTPUT_LIMIT, Health, HealthSource, HealthStatus, OperationKind
from modules.connections.domain import api_tools
from modules.connections.domain import health as rules
from modules.connections.domain.api_tools import Operation, Request
from modules.connections.domain.health import HealthReason
from modules.connections.ports import ApiCall, ApiCaller, ApiCheck, ApiStore, ApiTarget, NoReplyError
from modules.platform.contract import TenantLimits

log = logging.getLogger("hisar.api_bridge")
OUTPUT_LIMIT = TOOL_OUTPUT_LIMIT       # modele giden metin; connections sözleşmesi (HS)
USE_HEALTH_EVERY_S = 60                # gerçek kullanımda aynı durum bundan sık yazılmaz
# Denetim: toplam süre portalın köprü istemcisinin süresinden (`internal_http_timeout_s`) kısa olmalı
CHECK_BUDGET_S = 25.0
CHECK_CALL_MAX_S = 20.0                # tek ucun süresi kısıtta daha uzunsa buraya iner
CHECK_PARALLEL = 4
CHECK_BODY_BYTES = 1024                # yanıtın gövdesi kullanılmaz


class BridgeService:
    def __init__(self, store: ApiStore, caller: ApiCaller, limits: TenantLimits) -> None:
        self._store, self._caller, self._limits = store, caller, limits

    async def tools(self, tenant_id: UUID, connection_id: UUID) -> list[dict[str, Any]]:
        return [api_tools.mcp_tool(op) for op in await self._store.operations(tenant_id, connection_id)]

    async def call(self, tenant_id: UUID, connection_id: UUID, name: str,
                   arguments: dict[str, Any]) -> tuple[str, bool, bool]:
        """(metin, hata mı, istek gitti ama cevap gelmedi mi). Bağlı sistemin hatası modele
        metin olarak gider; bizim hatamız AppError.

        Son söz köprünündür (ADR-051 eki): bağlantı onaylı ve uç bu an açık listede değilse istek gitmez — asistan
        koşarken kapatılan ya da silinen uç çalışmaz. Sonuç, ucun durumunu günceller."""
        found = _callable(await self._store.call(tenant_id, connection_id, name))
        if not found.target.active:
            raise AppError("mcp_not_approved", 409, "Bağlantı onaylı değil")
        if not found.opened:
            raise AppError("not_found", 404, "Bu işlem asistanlara açık değil")
        limits = await self._limits.effective(tenant_id)
        text, error, no_reply, health = await self._run(found, arguments, limits)
        if health is not None:
            try:
                await self._store.record_health(tenant_id, connection_id, found.operation, health,
                                                every_s=USE_HEALTH_EVERY_S)
            except Exception:                                # durum yazılamadı: aracın sonucu bozulmaz
                log.warning("api_bridge.health_not_recorded", extra={"status": health.status, "error": health.reason},
                            exc_info=True)
        return text, error, no_reply

    async def try_read(self, tenant_id: UUID, connection_id: UUID, name: str,
                       arguments: dict[str, Any]) -> tuple[str, bool]:
        """Yöneticinin denemesi: yalnızca okuma ucu; açılmadan ve onaydan önce de çalışır."""
        found = _callable(await self._store.call(tenant_id, connection_id, name))
        if found.operation.kind != OperationKind.READ:
            raise AppError("api_call_invalid", 422, "Yalnızca okuma işlemleri denenebilir")
        text, error, _, _ = await self._run(found, arguments, await self._limits.effective(tenant_id))
        return text, error

    async def _run(self, found: ApiCall, arguments: dict[str, Any],
                   limits: Mapping[Limit, int]) -> tuple[str, bool, bool, Health | None]:
        """(metin, hata mı, cevap gelmedi mi, sistemin görülen durumu); durum, istek gitmediyse ya da yanıt
        söylemiyorsa None."""
        op = found.operation
        try:
            request = api_tools.build_request(op, arguments, found.target.base_url)
        except AppError as exc:
            return f"[hata] {exc.message}", True, False, None
        started = time.monotonic()
        try:
            response = await self._caller.send(request, found.target, float(limits[Limit.API_CALL_TIMEOUT_S]),
                                               limits[Limit.API_RESPONSE_MAX_BYTES])
        except AppError as exc:
            log.info("api_bridge.call", extra={"operation": op.name, "ok": False, "error": exc.code})
            return (f"[hata] Sisteme ulaşılamadı ({exc.message})", True, isinstance(exc, NoReplyError),
                    rules.of_failure(exc.code, _ms(started), HealthSource.USE))
        ms = _ms(started)
        text, error = api_tools.render_response(response.status, response.content_type, response.body,
                                                OUTPUT_LIMIT)
        log.info("api_bridge.call", extra={"operation": op.name, "status": response.status, "ok": not error,
                                           "ms": ms})
        return (text, error, False,
                rules.of_response(response.status, ms, limits[Limit.CONNECTION_SLOW_MS], HealthSource.USE))

    async def check(self, tenant_id: UUID, connection_id: UUID) -> ApiCheck:
        """"Şimdi denetle": okuyan GET uçları kayıtlı örnekleriyle denenir, durumları yazılır. Toplam süre
        `CHECK_BUDGET_S`'i aşmaz: tam süresi verilemeyecek uç başlatılmaz, eski durumunda kalır."""
        target = await self._store.target(tenant_id, connection_id)
        if target is None:
            raise AppError("not_found", 404, "Bağlantı bulunamadı")
        if not target.active:
            raise AppError("mcp_not_approved", 409, "Bağlantı onaylı değil")
        ready: list[tuple[Operation, Request]] = []
        skipped: dict[str, str] = {}
        for op in await self._store.operations(tenant_id, connection_id):
            if not rules.checkable(op):
                continue
            if rules.missing_example(op):
                skipped[op.name] = HealthReason.EXAMPLE_MISSING
                continue
            try:
                ready.append((op, api_tools.build_request(op, rules.samples(op), target.base_url)))
            except AppError:
                skipped[op.name] = HealthReason.EXAMPLE_INVALID
        limits = await self._limits.effective(tenant_id)
        call_s = min(float(limits[Limit.CONNECTION_CHECK_TIMEOUT_S]), CHECK_CALL_MAX_S)
        last_start = time.monotonic() + CHECK_BUDGET_S - call_s
        slots, unfinished = asyncio.Semaphore(CHECK_PARALLEL), 0

        async def one(op: Operation, request: Request) -> None:
            nonlocal unfinished
            async with slots:
                if time.monotonic() > last_start:
                    unfinished += 1
                    return
                try:
                    health = await self._measure(request, target, call_s, limits[Limit.CONNECTION_SLOW_MS])
                    await self._store.record_health(tenant_id, connection_id, op, health, every_s=0)
                except Exception:                            # bir ucun beklenmeyen hatası ötekileri iptal etmesin
                    log.warning("api_bridge.check_failed", extra={"operation": op.name}, exc_info=True)
                    unfinished += 1
                    return
            log.info("api_bridge.check", extra={"status": health.status, "error": health.reason,
                                                "ms": health.latency_ms})

        async with asyncio.TaskGroup() as tasks:
            for op, request in ready:
                tasks.create_task(one(op, request))
        return ApiCheck(skipped, unfinished)

    async def _measure(self, request: Request, target: ApiTarget, call_s: float, slow_ms: int) -> Health:
        started = time.monotonic()
        try:
            async with asyncio.timeout(call_s):              # toplam süre: httpx'inki okuma başınadır
                response = await self._caller.send(request, target, call_s, CHECK_BODY_BYTES)
        except TimeoutError:
            return Health(HealthStatus.UNREACHABLE, HealthReason.TIMEOUT, _ms(started), source=HealthSource.CHECK)
        except AppError as exc:
            return (rules.of_failure(exc.code, _ms(started), HealthSource.CHECK)
                    or Health(HealthStatus.UNKNOWN, HealthReason.CONNECT_FAILED, source=HealthSource.CHECK))
        ms = _ms(started)
        return (rules.of_response(response.status, ms, slow_ms, HealthSource.CHECK)
                or Health(HealthStatus.UNKNOWN, HealthReason.EXAMPLE_REJECTED, ms, source=HealthSource.CHECK))

    async def fetch_spec(self, url: str, max_bytes: int) -> str:
        """Portal adına spec indirme: çıkış vekilinden (SSRF koruması orada), boyut sınırlı."""
        data = await self._caller.fetch(url, max_bytes)
        return data.decode("utf-8", "replace")


def _callable(found: ApiCall | None) -> ApiCall:
    if found is None:
        raise AppError("not_found", 404, "Bağlantıda böyle bir işlem yok")
    if found.operation.kind == OperationKind.DESTRUCTIVE:            # ADR-040: yıkıcı işlem hiçbir yoldan çalışmaz
        raise AppError("mcp_destructive_tool_blocked", 422, "Yıkıcı işlem çalıştırılamaz")
    return found


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
