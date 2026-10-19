"""McpTools'un LiteLLM uygulaması: MCP protokol ucu (`/<sunucu>/mcp`), müşterinin anahtarıyla (ADR-009, ADR-021).

MCP oturumu ve taşıma `langchain-mcp-adapters`'ın (`create_session`, Streamable HTTP; resmî `mcp` SDK'sı): başlatma,
oturum kimliği ve SSE çerçevenindir (H20 adım 6). LiteLLM takım izni (object_permission) yalnızca kurumun açtığı
araçları listeler ve çağırtır; sunucuya giden bağlantı mcp-egress vekilinden geçer. Bu adaptörde master key yoktur.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from langchain_mcp_adapters.sessions import StreamableHttpConnection, create_session
from mcp.types import TextContent

from hisar_core.errors import AppError
from modules.connections.contract import TOOL_OUTPUT_LIMIT
from modules.harness.domain.caller import CallerKey

log = logging.getLogger("hisar.agent")
_UNREACHABLE = ("mcp_unreachable", 502, "Bağlı sisteme ulaşılamadı")
_USER_AUTH = ("mcp_user_auth_required", 409, "Bu bağlantı için önce kendi hesabını bağla")
OUTPUT_LIMIT = TOOL_OUTPUT_LIMIT              # connections sözleşmesi (HS)
TIMEOUT_S = 40


def _kinds(exc: BaseException) -> list[str]:
    """İstisna ağacının yaprak türleri (anyio görev grubu iç içe sarar), MCP hata kodu ve HTTP durumu; içerik yok."""
    if isinstance(exc, BaseExceptionGroup):
        return [k for e in exc.exceptions for k in _kinds(e)]
    kind = type(exc).__name__
    code = getattr(getattr(exc, "error", None), "code", None)
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return [kind + (f":{code}" if code is not None else "") + (f":http{status}" if status else "")]


class LiteLLMMcpClient:
    def __init__(self, base_url: str, client_factory: Any = None) -> None:
        """`client_factory`: httpx istemcisi kuran işlev (testte sahte taşıma); yoksa adaptörün varsayılanı."""
        self._base, self._factory = base_url.rstrip("/"), client_factory

    @asynccontextmanager
    async def _session(self, caller: CallerKey, server: str):
        connection: StreamableHttpConnection = {
            "transport": "streamable_http", "url": f"{self._base}/{server}/mcp", "timeout": TIMEOUT_S,
            "headers": {"Authorization": f"Bearer {caller.key}"}}
        if self._factory is not None:
            connection["httpx_client_factory"] = self._factory
        async with create_session(connection) as session:
            await session.initialize()              # adaptörün oturumu başlatılmamış verir (MultiServerMCPClient gibi)
            yield session

    async def call(self, caller: CallerKey, name: str, arguments: dict, per_user: bool = False) -> tuple[str, bool]:
        """`name`: `<sunucu>-<araç>`. Çağrı o sunucunun ucundan (`/<sunucu>/mcp`, ADR-048): bir bağlantının sorunu
        diğerlerini etkilemez; takım izni yine LiteLLM'de denetlenir. Taşıma / oturum hatası `mcp_unreachable`.

        Kullanıcı kimlikli sunucu (ADR-072): geçit aracı kullanıcının oturumunda listelenmeden tanımaz (ölçüldü) →
        önce listelenir; kullanıcının belirteci yoksa geçit oturumu 401 ile açmaz → `mcp_user_auth_required`."""
        try:
            async with self._session(caller, name.split("-", 1)[0]) as session:
                if per_user:
                    await session.list_tools()
                result = await session.call_tool(name, arguments)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 — taşıma, oturum, protokol hatası: bağlı sisteme ulaşılamadı
            if per_user and any(k.endswith(":http401") for k in _kinds(exc)):
                log.info("agent.mcp_user_auth_required")
                raise AppError(*_USER_AUTH) from exc
            log.warning("agent.mcp_unreachable", extra={"errors": _kinds(exc)})     # türler ve kodlar; metin yok
            raise AppError(*_UNREACHABLE) from exc
        text = "\n".join(c.text for c in result.content if isinstance(c, TextContent))
        return text[:OUTPUT_LIMIT], bool(result.isError)
