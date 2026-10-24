"""Tarayıcılı oturumun MCP geçidi (TA, ADR-078): agent-service küme dışında, pod adresine ulaşamaz; sandbox-service
isteği pod'daki Playwright MCP'ye (Streamable HTTP) aktarır, yanıtı akış olarak geri verir. Yalnızca MCP başlıkları
geçer; içerik loglanmaz."""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from hisar_core.errors import AppError

REQUEST_HEADERS = ("content-type", "accept", "mcp-session-id", "mcp-protocol-version", "last-event-id")
RESPONSE_HEADERS = ("content-type", "mcp-session-id", "cache-control")


class HttpMcpRelay:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def forward(self, method: str, url: str, headers: dict[str, str],
                      body: bytes) -> tuple[int, dict[str, str], AsyncIterator[bytes]]:
        request = self._client.build_request(method, url, content=body or None,
                                             headers={k: v for k, v in headers.items() if k in REQUEST_HEADERS})
        try:
            response = await self._client.send(request, stream=True)
        except httpx.HTTPError:
            raise AppError("browser_unavailable", 502, "Tarayıcıya ulaşılamadı; biraz sonra tekrar dene") from None
        out = {k: v for k, v in response.headers.items() if k.lower() in RESPONSE_HEADERS}

        async def stream() -> AsyncIterator[bytes]:
            try:
                async for chunk in response.aiter_bytes():     # kodlama çözülür (content-encoding geçmez)
                    yield chunk
            except httpx.HTTPError:
                return                                 # pod kapandı: akış biter, istemci hatayı görür
            finally:
                await response.aclose()
        return response.status_code, out, stream()
