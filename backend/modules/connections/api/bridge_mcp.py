"""MCP Streamable HTTP sunucusu (ADR-051; M3 K1 a: resmî `mcp` SDK'sı — elle JSON-RPC kalktı). LiteLLM bağlantı başına
`/t/<kiracı>/c/<bağlantı>/mcp` ucuna gelir; belirteç bağlantıya özgü, kiracı ve bağlantı yoldan, sorgular RLS + açık
tenant_id ile süzülür. Durumsuz, JSON yanıt (oturum tutulmaz; SSE yok).

Tek sunucu bütün bağlantılara hizmet eder: istek bağlamı (kiracı, bağlantı) çağrı süresince bağlam değişkeninde.
SDK'nın girdi doğrulaması kapalı — araç tanımı önbelleği sunucu genelidir, farklı bağlantıların aynı adlı araçları
karışırdı; istek zaten işlemin kendi şemasından kurulur (`domain/api_tools.build_request`).
"""
from __future__ import annotations

from collections.abc import Iterable
from contextvars import ContextVar
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.routing import Route
from starlette.types import Receive, Scope, Send

from hisar_core.errors import AppError
from modules.connections.api.bridge_deps import check_connection_token
from modules.connections.contract import MCP_NO_REPLY, MCP_OUTCOME_META
from modules.connections.services.bridge import BridgeService

_TARGET: ContextVar[tuple[UUID, UUID, BridgeService]] = ContextVar("bridge_target")


def _server() -> Server:
    server = Server("hisar-api-bridge", version="1")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        tenant_id, connection_id, svc = _TARGET.get()
        return [types.Tool(**tool) for tool in await svc.tools(tenant_id, connection_id)]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict[str, Any]) -> types.CallToolResult:
        tenant_id, connection_id, svc = _TARGET.get()
        try:
            text, error, no_reply = await svc.call(tenant_id, connection_id, name, arguments or {})
        except AppError as exc:                   # bizim kuralımız (yıkıcı işlem, bilinmeyen araç): Türkçe mesaj
            text, error, no_reply = exc.message, True, False
        return types.CallToolResult(content=[types.TextContent(type="text", text=text)], isError=error,
                                    _meta={MCP_OUTCOME_META: MCP_NO_REPLY} if no_reply else None)

    return server


def session_manager(hosts: Iterable[str]) -> StreamableHTTPSessionManager:
    """Süreç başına bir kez (lifespan'de `run()`): durumsuz, JSON yanıt; Host başlığı yalnızca köprünün iç adı."""
    return StreamableHTTPSessionManager(
        _server(), json_response=True, stateless=True,
        security_settings=TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=list(hosts)))


class _Endpoint:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        try:
            tenant_id = UUID(request.path_params["tenant_id"])
            connection_id = UUID(request.path_params["connection_id"])
        except ValueError:
            raise AppError("not_found", 404, "Bağlantı bulunamadı") from None
        check_connection_token(request, tenant_id, connection_id)
        token = _TARGET.set((tenant_id, connection_id, request.app.state.bridge))
        try:
            await request.app.state.mcp.handle_request(scope, receive, send)
        finally:
            _TARGET.reset(token)


router = APIRouter()
router.routes.append(Route("/t/{tenant_id}/c/{connection_id}/mcp", endpoint=_Endpoint(),
                           methods=["GET", "POST", "DELETE"]))
