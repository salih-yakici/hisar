"""McpTools portunun değerlendirme karşılığı (ADR-047): bellekte, bağlı sisteme hiç çağrı yapmaz (G/Ç yok;
istek başına çalıştırıcı kurar).

Araç listesi kayıtlı şemalardan; kaydı olmayan bağlantı için canlı liste (yalnızca şema). Çağrı kayıtlı yanıttan.
"""
from __future__ import annotations

from agent_service.domain.caller import CallerKey
from agent_service.domain.recorded import Recorded
from agent_service.ports import McpServer, McpTools, McpToolSpec


class RecordedMcpTools:
    def __init__(self, recorded: Recorded, servers: list[McpServer], live: McpTools | None) -> None:
        self._recorded, self._live = recorded, live
        self._by_name = {s.server_name: s for s in servers}
        self._servers = servers

    async def list_tools(self, caller: CallerKey) -> list[McpToolSpec]:
        snap = {s.slug for s in self._servers} & {t.connection for t in self._recorded.tools}
        out = [McpToolSpec(f"{s.server_name}-{t.tool}", t.description, t.input_schema)
               for s in self._servers for t in self._recorded.tools if t.connection == s.slug]
        if self._live is not None and len(snap) < len(self._servers):
            # Kaydı olmayan bağlantı: şema canlı listeden (kurum verisi değil); çağrı yine kayıttan
            missing = {s.server_name for s in self._servers if s.slug not in snap}
            out += [spec for spec in await self._live.list_tools(caller)
                    if any(spec.name.startswith(f"{m}-") for m in missing)]
        return out

    async def call(self, caller: CallerKey, name: str, arguments: dict) -> tuple[str, bool]:
        server = next((s for n, s in self._by_name.items() if name.startswith(f"{n}-")), None)
        if server is None:
            return "Kayıtlı yanıt yok: bilinmeyen araç.", True
        return self._recorded.answer(server.name, name[len(server.server_name) + 1:], arguments)
