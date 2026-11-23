"""Ajan kaynakları kayıt defteri (HS adım 4b, docs/planlar/MP.md §6): harness ajanı "kaynak + kimlik" ile çözer.

İki kaynak: studio'nun asistanı (`assistant:`) ve pazaryerinden kurulu ajan (`agent:`, MP adım 4). Kurulu ajanın
içeriği yalnızca burada, bellekte açılır; kurumun değerleri talimata (mustache, D1), bağlantılara ve koleksiyonlara
uygulanır.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from typing import Any
from uuid import UUID

from langchain_core.utils.mustache import render

from hisar_core.errors import AppError
from hisar_core.sealedbox import SealedBoxError
from modules.harness.contract import AgentInfo, AgentSource, ConfigSchema, ResolvedAgent
from modules.marketplace.contract import InstalledAgent, InstalledAgents, InstallStatus, PackageKind
from modules.studio.contract import AssistantCatalog, AssistantSummary, Definition, Skill, skill_from_md

log = logging.getLogger("hisar.agent")
_SCALAR = ("text", "number", "boolean", "select")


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
                             stored.collection_ids, stored.skills_snapshot, allowed_groups=stored.allowed_groups,
                             archived=stored.archived)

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


class MarketplaceAgentSource:
    """Kurulu ajan → `agent:<kurulum>`. Sürüm sabitleme, taslak ve test ortamı yok (kurulu sürüm çalışır).
    `open_sealed(metin, bağlam)`: platformun gizli anahtarıyla açar (yalnızca harness süreçlerinde, MK2)."""

    prefix = "agent"

    def __init__(self, agents: InstalledAgents, open_sealed: Callable[[str, str], bytes],
                 platform_skills: Mapping[str, Skill], mark: Callable[[str], str]) -> None:
        """`mark(kimlik)`: kurulum başına gizli kanarya (MP adım 5; sırla türetilir, saklanmaz)."""
        self._agents, self._open, self._platform_skills, self._mark = agents, open_sealed, platform_skills, mark

    async def resolve(self, tenant_id: UUID, ident: str, version: int | str | None) -> ResolvedAgent | None:
        got = await self._agents.get(tenant_id, ident) if version is None else None
        if got is None:
            return None
        if got.status != InstallStatus.ACTIVE:
            raise AppError("installation_needs_config", 409, "Kurulu ajanın yapılandırması yeniden yapılmalı")
        values = _with_defaults(got.config_schema, got.config)
        try:
            content = json.loads(self._open(got.sealed_content, got.seal_context))
            definition, collections = _apply(Definition.from_dict(content["definition"]), got.config_schema, values)
            snapshot = self._snapshot(got.package, definition.skills, content.get("skills") or {})
        except (SealedBoxError, ValueError, KeyError, TypeError):   # içerik ve anahtar loga yazılmaz
            log.error("marketplace.unseal_failed", extra={"package": got.package, "version": got.version})
            raise AppError("internal_error", 500, "Kurulu ajan açılamadı") from None
        sealed = got.kind == PackageKind.SEALED
        canary = self._mark(str(got.id)) if sealed else None
        if canary:                                  # cevapta görülürse talimat sızmış demektir (çıktı denetimi)
            definition = replace(definition, system_prompt=f"{definition.system_prompt}\n\n[iç işaret: {canary}]")
        return ResolvedAgent(f"{self.prefix}:{got.slug}", got.name, None, definition, collections, snapshot,
                             values, got.config_schema, sealed=sealed, hide_tools=got.hide_tools, canary=canary,
                             allowed_groups=got.allowed_groups)

    def _snapshot(self, package: str, selected: tuple[str, ...], own: Mapping[str, dict[str, Any]]) -> dict[str, Any]:
        """Paketin skill'leri (mühürlü içerikten) + seçili platform skill'leri: yayın sürümü gibi sabit kopya."""
        out: dict[str, Any] = {}
        for slug in selected:
            if slug in own:
                out[slug] = skill_from_md(slug, own[slug]["md"], own[slug].get("files") or {},
                                          source=f"marketplace:{package}").snapshot()
            elif slug in self._platform_skills:
                out[slug] = self._platform_skills[slug].snapshot()
        return out

    async def search(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[AgentInfo]:
        return [self._info(a) for a in await self._agents.search(
            tenant_id, name=name, sort=sort, descending=descending, limit=limit, offset=offset)]

    async def count(self, tenant_id: UUID, name: str | None) -> int:
        return await self._agents.count(tenant_id, name)

    async def describe(self, tenant_id: UUID, ident: str) -> AgentInfo | None:
        """Katalogdaki gibi (YT3 K9): gruba kısıtlı kurulu ajan katalogda yok — studio asistanıyla aynı."""
        got = await self._agents.get(tenant_id, ident)
        return self._info(got) if got and not got.allowed_groups else None

    def _info(self, a: InstalledAgent) -> AgentInfo:
        return AgentInfo(f"{self.prefix}:{a.slug}", a.name, a.description, a.version, a.created_at, a.updated_at,
                         a.config_schema)


def _with_defaults(schema: ConfigSchema, values: Mapping[str, object]) -> dict[str, object]:
    return {f.key: values.get(f.key, f.default) for f in schema.fields}


def _apply(d: Definition, schema: ConfigSchema, values: Mapping[str, object]) -> tuple[Definition, tuple[UUID, ...]]:
    """Kurumun değerleri: talimattaki yer tutucular, paketin bağlantı adı → kurumun bağlantısı (seçilmemişse yok),
    koleksiyon alanları → aranacak koleksiyonlar."""
    kinds = {f.key: f.type for f in schema.fields}
    prompt = render(d.system_prompt, {k: v for k, v in values.items() if kinds[k] in _SCALAR})
    mcp = tuple(dict.fromkeys(str(values[name]) for name in d.mcp if values.get(name)))
    collections = tuple(UUID(str(v)) for k, v in values.items() if kinds[k] == "collection" and v)
    return replace(d, system_prompt=prompt, mcp=mcp), collections
