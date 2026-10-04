"""HostResolver: işletim sisteminin çözücüsü (iş parçacığında). MCP adresi için erken kontrol (ADR-021)."""
import asyncio
import socket


class SystemResolver:
    async def resolve(self, host: str) -> list[str]:
        try:
            infos = await asyncio.wait_for(asyncio.to_thread(socket.getaddrinfo, host, 443, proto=socket.IPPROTO_TCP), 5)
        except (OSError, asyncio.TimeoutError):
            return []
        return sorted({info[4][0] for info in infos})
