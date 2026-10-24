"""BrowserMcp'nin uygulaması (TA, ADR-078): resmî `mcp` SDK'sının Streamable HTTP istemcisi, sandbox-service'in
geçidi üzerinden tarayıcılı pod'a. Oturum bir kez başlatılır; sonraki çağrılar aynı `mcp-session-id` ile yeni
bağlantıdan gelir (`terminate_on_close=False`: bağlantı kapanınca sunucudaki oturum ve sayfa kalır). Oturum, pod
kapanınca biter. İçerik loglanmaz."""
from __future__ import annotations

import asyncio
import logging

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import LATEST_PROTOCOL_VERSION, TextContent

from hisar_core.errors import AppError

log = logging.getLogger("hisar.agent")
_UNAVAILABLE = ("browser_unavailable", 502, "Tarayıcıya ulaşılamadı; biraz sonra tekrar dene")
TIMEOUT_S = 90                                  # gezinme 30 sn + sayfa ağacı; geçidin okuma süresinin altında


class HttpBrowserMcp:
    """Oturum kimliğini sandbox-service'in geçidi saklar ve her isteğe ekler (claim üst verisi): koşu onayda durup
    sürdüğünde (yeni süreç, yeni bağlantı) aynı sayfaya dönülür."""

    async def start(self, url: str, headers: dict[str, str]) -> None:
        try:
            async with (streamablehttp_client(url, headers=headers, timeout=TIMEOUT_S,
                                              terminate_on_close=False) as (read, write, session_id),
                        ClientSession(read, write) as session):
                await session.initialize()
                sid = session_id()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 — taşıma / protokol hatası: tarayıcıya ulaşılamadı
            log.warning("agent.browser_unreachable", extra={"error": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc
        if not sid:
            raise AppError(*_UNAVAILABLE)

    async def call(self, url: str, headers: dict[str, str], tool: str, arguments: dict) -> tuple[str, bool]:
        try:
            async with (streamablehttp_client(url, headers={**headers, "mcp-protocol-version": LATEST_PROTOCOL_VERSION},
                                              timeout=TIMEOUT_S, terminate_on_close=False) as (read, write, _),
                        ClientSession(read, write) as session):        # başlatılmış oturum: initialize yok
                result = await session.call_tool(tool, arguments)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("agent.browser_unreachable", extra={"error": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc
        text = "\n".join(c.text for c in result.content if isinstance(c, TextContent))
        return text, bool(result.isError)
