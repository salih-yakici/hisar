"""McpTools'un LiteLLM uygulaması: MCP protokol ucu (`/<sunucu>/mcp`), müşterinin anahtarıyla (ADR-009, ADR-021).

MCP oturumu ve taşıma `langchain-mcp-adapters`'ın (`create_session`, Streamable HTTP; resmî `mcp` SDK'sı): başlatma,
oturum kimliği ve SSE çerçevenindir (H20 adım 6). LiteLLM takım izni (object_permission) yalnızca kurumun açtığı
araçları listeler ve çağırtır; sunucuya giden bağlantı mcp-egress vekilinden geçer. Bu adaptörde master key yoktur.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any, TypeGuard

import httpx
from langchain_mcp_adapters.sessions import StreamableHttpConnection, create_session
from mcp.shared.exceptions import McpError
from mcp.types import CONNECTION_CLOSED, TextContent

from hisar_core.errors import AppError
from modules.connections.contract import (
    MCP_NO_REPLY,
    MCP_OUTCOME_META,
    MCP_UNREACHABLE,
    MCP_USER_AUTH_REQUIRED,
    TOOL_OUTPUT_LIMIT,
)
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.four_eyes import NoReplyError

log = logging.getLogger("hisar.agent")
OUTPUT_LIMIT = TOOL_OUTPUT_LIMIT              # connections sözleşmesi (HS)
TIMEOUT_S = 40


def _is_group(exc: BaseException) -> TypeGuard[BaseExceptionGroup[BaseException]]:
    """`isinstance` istisna grubunun öğe türünü bilinmez bırakır; öğeler her zaman `BaseException`."""
    return isinstance(exc, BaseExceptionGroup)


def _leaves(exc: BaseException) -> list[BaseException]:
    """İstisna ağacının yaprakları (anyio görev grubu iç içe sarar)."""
    return [leaf for e in exc.exceptions for leaf in _leaves(e)] if _is_group(exc) else [exc]


def _kinds(exc: BaseException) -> list[str]:
    """Yaprakların türü, MCP hata kodu ve HTTP durumu; içerik yok."""
    out: list[str] = []
    for leaf in _leaves(exc):
        code = getattr(getattr(leaf, "error", None), "code", None)
        status = getattr(getattr(leaf, "response", None), "status_code", None)
        out.append(type(leaf).__name__ + (f":{code}" if code is not None else "") + (
            f":http{status}" if status else ""))
    return out


# İstek hiç gitmedi (bağlanamadı, havuzda yer yok, vekil reddetti) ya da geçit hata durumu döndü
_NOT_DONE = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ProxyError, httpx.HTTPStatusError)


def _refused(exc: BaseException) -> bool:
    """Araç çağrısının işlemi yapmadığı belli mi (CY2). SDK başarılı çağrıdan sonra araçları bir kez listeler: o isteğin
    hatası çağrının cevabı değildir."""
    return any(b'"tools/call"' in leaf.request.content if isinstance(leaf, _NOT_DONE)
               else isinstance(leaf, McpError) and leaf.error.code != CONNECTION_CLOSED for leaf in _leaves(exc))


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

    async def call(self, caller: CallerKey, name: str, arguments: dict[str, Any], *,
                   per_user: bool = False) -> tuple[str, bool]:
        """`name`: `<sunucu>-<araç>`. Çağrı o sunucunun ucundan (`/<sunucu>/mcp`, ADR-048): bir bağlantının sorunu
        diğerlerini etkilemez; takım izni yine LiteLLM'de denetlenir. Taşıma / oturum hatası `mcp_unreachable`; çağrı
        gittikten sonra bağ koparsa ya da köprü "cevap gelmedi" derse aynı kodla `NoReplyError` (CY2).

        Araçlar çağrıdan önce listelenir: kullanıcı kimlikli sunucuda (ADR-072) geçit aracı oturumda listelenmeden
        tanımaz (ölçüldü); listeyi sonraya bırakmak SDK'nın çıktı doğrulaması için aynı isteği başarılı çağrının ardına
        koyar, oradaki hata çağrının sonucuyla karışır (CY2). Kullanıcının belirteci yoksa geçit oturumu 401 ile
        açmaz → `mcp_user_auth_required`."""
        sent = False
        try:
            async with self._session(caller, name.split("-", 1)[0]) as session:
                await session.list_tools()
                sent = True
                result = await session.call_tool(name, arguments)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if per_user and any(k.endswith(":http401") for k in _kinds(exc)):
                log.info("agent.mcp_user_auth_required")
                raise AppError(*MCP_USER_AUTH_REQUIRED) from exc
            log.warning("agent.mcp_unreachable", extra={"errors": _kinds(exc)})     # türler ve kodlar; metin yok
            raise NoReplyError if sent and not _refused(exc) else AppError(*MCP_UNREACHABLE) from exc
        text = "\n".join(c.text for c in result.content if isinstance(c, TextContent))[:OUTPUT_LIMIT]
        if result.isError and (result.meta or {}).get(MCP_OUTCOME_META) == MCP_NO_REPLY:
            raise NoReplyError(text)
        return text, bool(result.isError)
