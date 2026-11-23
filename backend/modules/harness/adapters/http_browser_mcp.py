"""BrowserMcp'nin uygulaması (TA, ADR-078): resmî `mcp` SDK'sının Streamable HTTP istemcisi, sandbox-service'in
geçidi üzerinden tarayıcılı pod'a. Oturum bir kez başlatılır; sonraki çağrılar aynı `mcp-session-id` ile yeni
bağlantıdan gelir (`terminate_on_close=False`: bağlantı kapanınca sunucudaki oturum ve sayfa kalır). Oturum, pod
kapanınca biter. İçerik loglanmaz."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import MCP_DEFAULT_SSE_READ_TIMEOUT, create_mcp_http_client
from mcp.types import LATEST_PROTOCOL_VERSION, TextContent

from hisar_core.errors import AppError

log = logging.getLogger("hisar.agent")
_UNAVAILABLE = ("browser_unavailable", 502, "Tarayıcıya ulaşılamadı; biraz sonra tekrar dene")
TIMEOUT_S = 90                                  # gezinme 30 sn + sayfa ağacı; geçidin okuma süresinin altında


def _client(headers: dict[str, str]) -> httpx.AsyncClient:
    """SDK'nın HTTP istemcisi (akış okuması uzun süreli), bizim bağlantı süremizle; kapanışı çağıranda."""
    return create_mcp_http_client(headers=headers, timeout=httpx.Timeout(TIMEOUT_S, read=MCP_DEFAULT_SSE_READ_TIMEOUT))


class HttpBrowserMcp:
    """Oturum kimliğini sandbox-service'in geçidi saklar ve her isteğe ekler (claim üst verisi): koşu onayda durup
    sürdüğünde (yeni süreç, yeni bağlantı) aynı sayfaya dönülür."""

    async def start(self, url: str, headers: dict[str, str]) -> None:
        try:
            async with (_client(headers) as http,
                        streamable_http_client(url, http_client=http, terminate_on_close=False) as (read, write,
                                                                                                   session_id),
                        ClientSession(read, write) as session):
                await session.initialize()
                sid = session_id()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("agent.browser_unreachable", extra={"error": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc
        if not sid:
            raise AppError(*_UNAVAILABLE)

    async def call(self, url: str, headers: dict[str, str], tool: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        try:
            async with (_client({**headers, "mcp-protocol-version": LATEST_PROTOCOL_VERSION}) as http,
                        streamable_http_client(url, http_client=http, terminate_on_close=False) as (read, write, _),
                        ClientSession(read, write) as session):        # başlatılmış oturum: initialize yok
                result = await session.call_tool(tool, arguments)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("agent.browser_unreachable", extra={"error": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc
        text = "\n".join(c.text for c in result.content if isinstance(c, TextContent))
        return text, bool(result.isError)
