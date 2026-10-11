"""McpTools portunun değerlendirme karşılığı (ADR-047): bellekte, bağlı sisteme hiç çağrı yapmaz (G/Ç yok;
istek başına çalıştırıcı kurar). Araç şemaları katalogdan ya da kayıttan (çalıştırıcı bağlar); çağrı kayıtlı
yanıttan."""
from __future__ import annotations

from agent_service.domain.caller import CallerKey
from agent_service.domain.recorded import Recorded
from agent_service.ports import McpServer


class RecordedMcpTools:
    def __init__(self, recorded: Recorded, servers: list[McpServer]) -> None:
        self._recorded = recorded
        self._by_name = {s.server_name: s for s in servers}

    async def call(self, caller: CallerKey, name: str, arguments: dict) -> tuple[str, bool]:
        server = next((s for n, s in self._by_name.items() if name.startswith(f"{n}-")), None)
        if server is None:
            return "Kayıtlı yanıt yok: bilinmeyen araç.", True
        return self._recorded.answer(server.name, name[len(server.server_name) + 1:], arguments)
