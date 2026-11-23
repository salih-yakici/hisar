"""Köprü (ADR-051): kurumun REST işlemlerini MCP araçları olarak listeler ve çağırır.

İçerik loglanmaz (ANAYASA §7.7): yalnızca işlem adı, durum kodu, süre. Bağlantı ya da işlem yoksa (silindi, kiracı
uyuşmadı) araç yok sayılır — RLS + açık tenant_id ile başka kurumun bağlantısı hiçbir zaman okunmaz (ANAYASA §7.1).
"""
from __future__ import annotations

import logging
import time
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.connections.contract import TOOL_OUTPUT_LIMIT, OperationKind
from modules.connections.domain import api_tools
from modules.connections.ports import ApiCaller, ApiStore
from modules.platform.contract import TenantLimits

log = logging.getLogger("hisar.api_bridge")
OUTPUT_LIMIT = TOOL_OUTPUT_LIMIT       # modele giden metin; connections sözleşmesi (HS)


class BridgeService:
    def __init__(self, store: ApiStore, caller: ApiCaller, limits: TenantLimits) -> None:
        self._store, self._caller, self._limits = store, caller, limits

    async def tools(self, tenant_id: UUID, connection_id: UUID) -> list[dict[str, Any]]:
        return [api_tools.mcp_tool(op) for op in await self._store.operations(tenant_id, connection_id)]

    async def call(self, tenant_id: UUID, connection_id: UUID, name: str,
                   arguments: dict[str, Any]) -> tuple[str, bool]:
        """(metin, hata mı). Bağlı sistemin hatası modele metin olarak gider; bizim hatamız AppError."""
        target = await self._store.target(tenant_id, connection_id)
        op = next((o for o in await self._store.operations(tenant_id, connection_id) if o.name == name), None)
        if target is None or op is None:
            raise AppError("not_found", 404, "Bağlantıda böyle bir işlem yok")
        if op.kind == OperationKind.DESTRUCTIVE:                     # ADR-040: yıkıcı işlem hiçbir yoldan çalışmaz
            raise AppError("mcp_destructive_tool_blocked", 422, "Yıkıcı işlem çalıştırılamaz")
        try:
            request = api_tools.build_request(op, arguments, target.base_url)
        except AppError as exc:
            return f"[hata] {exc.message}", True
        timeout = await self._limits.get(tenant_id, Limit.API_CALL_TIMEOUT_S)
        max_bytes = await self._limits.get(tenant_id, Limit.API_RESPONSE_MAX_BYTES)
        started = time.monotonic()
        try:
            response = await self._caller.send(request, target, float(timeout), max_bytes)
        except AppError as exc:
            log.info("api_bridge.call", extra={"operation": op.name, "ok": False, "error": exc.code})
            return f"[hata] Sisteme ulaşılamadı ({exc.message})", True
        text, error = api_tools.render_response(response.status, response.content_type, response.body,
                                                OUTPUT_LIMIT)
        log.info("api_bridge.call", extra={"operation": op.name, "status": response.status, "ok": not error,
                                           "ms": int((time.monotonic() - started) * 1000)})
        return text, error

    async def fetch_spec(self, url: str, max_bytes: int) -> str:
        """Portal adına spec indirme: çıkış vekilinden (SSRF koruması orada), boyut sınırlı."""
        data = await self._caller.fetch(url, max_bytes)
        return data.decode("utf-8", "replace")
