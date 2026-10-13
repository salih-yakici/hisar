"""Ajan kaynakları kayıt defteri (HS adım 4b, docs/planlar/MP.md §6): harness ajanı "kaynak + kimlik" ile çözer.

Bugün tek kaynak studio'nun asistanıdır. Pazaryeri ikinci kaynak olarak bağlamada eklenir; harness değişmez.
"""
from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from modules.harness.contract import AgentSource, ResolvedAgent
from modules.studio.contract import AssistantCatalog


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
        prefix, sep, ident = assistant_id.partition(":")
        source = self._by_prefix.get(prefix) if sep and ident else None
        return None if source is None else await source.resolve(tenant_id, ident, version)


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
