"""Ajan kaynakları kayıt defteri (HS adım 4b, docs/planlar/MP.md §6): harness ajanı "kaynak + kimlik" ile çözer.

Bugün tek kaynak studio'nun asistanıdır. Pazaryeri ikinci kaynak olarak bağlamada eklenir; harness değişmez.
"""
from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from modules.harness.contract import AgentInfo, AgentSource, ResolvedAgent
from modules.studio.contract import AssistantCatalog, AssistantSummary


class AgentSources:
    def __init__(self, sources: Iterable[AgentSource]) -> None:
        self._by_prefix: dict[str, AgentSource] = {}
        for s in sources:
            if s.prefix in self._by_prefix:
                raise ValueError(f"ajan kaynağı iki kez kayıtlı: {s.prefix}")
            self._by_prefix[s.prefix] = s

    async def resolve(self, tenant_id: UUID, assistant_id: str,
                      version: int | str | None = None) -> ResolvedAgent | None:
        """`<kaynak>:<kimlik>`; bilinmeyen kaynak da bulunamayan ajan gibi None."""
        source, ident = self._split(assistant_id)
        return None if source is None else await source.resolve(tenant_id, ident, version)

    async def describe(self, tenant_id: UUID, assistant_id: str) -> AgentInfo | None:
        source, ident = self._split(assistant_id)
        return None if source is None else await source.describe(tenant_id, ident)

    def _sources(self, graph_id: str | None) -> list[AgentSource]:
        """`graph_id` (Agent Protocol) = kaynak adı; verilmezse kayıt sırasıyla hepsi."""
        if graph_id is None:
            return list(self._by_prefix.values())
        return [self._by_prefix[graph_id]] if graph_id in self._by_prefix else []

    async def count(self, tenant_id: UUID, *, name: str | None = None, graph_id: str | None = None) -> int:
        return sum([await s.count(tenant_id, name) for s in self._sources(graph_id)])

    async def search(self, tenant_id: UUID, *, name: str | None = None, graph_id: str | None = None,
                     sort: str = "name", descending: bool = False, limit: int = 10,
                     offset: int = 0) -> list[AgentInfo]:
        """Kaynaklar kayıt sırasıyla art arda; sıralama kaynağın içinde. Sayfa kaynak sınırını aşabilir."""
        out: list[AgentInfo] = []
        for source in self._sources(graph_id):
            if len(out) >= limit:
                break
            if offset:
                n = await source.count(tenant_id, name)
                if offset >= n:
                    offset -= n
                    continue
            out += await source.search(tenant_id, name=name, sort=sort, descending=descending,
                                       limit=limit - len(out), offset=offset)
            offset = 0
        return out

    def _split(self, assistant_id: str) -> tuple[AgentSource | None, str]:
        prefix, sep, ident = assistant_id.partition(":")
        return (self._by_prefix.get(prefix) if sep and ident else None), ident


class StudioAgentSource:
    """studio asistanı → `assistant:<ad>`. Kurumun kendi asistanı: mühürsüz, yapılandırma şeması yok."""

    prefix = "assistant"

    def __init__(self, catalog: AssistantCatalog) -> None:
        self._catalog = catalog

    async def resolve(self, tenant_id: UUID, ident: str, version: int | str | None) -> ResolvedAgent | None:
        stored = await self._catalog.get(tenant_id, ident, version)
        if stored is None:
            return None
        return ResolvedAgent(f"{self.prefix}:{stored.slug}", stored.name, version, stored.definition,
                             stored.collection_ids, stored.skills_snapshot)

    async def search(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[AgentInfo]:
        return [self._info(a) for a in await self._catalog.published(
            tenant_id, name=name, sort=sort, descending=descending, limit=limit, offset=offset)]

    async def count(self, tenant_id: UUID, name: str | None) -> int:
        return await self._catalog.count_published(tenant_id, name)

    async def describe(self, tenant_id: UUID, ident: str) -> AgentInfo | None:
        found = await self._catalog.published(tenant_id, slug=ident, limit=1)
        return self._info(found[0]) if found else None

    def _info(self, a: AssistantSummary) -> AgentInfo:
        return AgentInfo(f"{self.prefix}:{a.slug}", a.name, a.description, a.version, a.created_at, a.updated_at)
