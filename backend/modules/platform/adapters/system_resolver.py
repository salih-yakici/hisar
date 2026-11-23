"""HostResolver: işletim sisteminin çözücüsü (iş parçacığında). MCP adresi için erken kontrol (ADR-021)."""
import asyncio
import socket


class SystemResolver:
    async def resolve(self, host: str) -> list[str]:
        try:
            lookup = asyncio.to_thread(socket.getaddrinfo, host, 443, proto=socket.IPPROTO_TCP)
            infos = await asyncio.wait_for(lookup, 5)
        except (TimeoutError, OSError):
            return []
        return sorted({str(info[4][0]) for info in infos})
