"""Asistan bağımlılık uyarıları (ADR-049): asistan başına sorunlar (`görür`, YT3), kurum geneli sayılar ve silme /
kapatma öncesi etkilenecek asistanlar (owner/admin). Hesap saf (`domain/dependencies`); burada yalnızca güncel
durum toplanır."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Level, use_groups
from modules.studio.contract import Assistant, AssistantIssues, Issue, IssueTarget, Skill, require_level
from modules.studio.domain.dependencies import Connection, Peer, TenantState, definition_issues, eval_issues, uses
from modules.studio.ports import StudioScope, StudioUnit
from modules.studio.services.skills import available_skills


class DependenciesService:
    def __init__(self, scope: StudioScope, skills: dict[str, Skill]) -> None:
        self._scope, self._skills = scope, skills

    async def _state(self, uow: StudioUnit, assistants: list[Assistant]) -> TenantState:
        connections: dict[str, Connection] = {}
        for c in await uow.mcp.list():
            tools = {t.name: t.schema_hash for t in await uow.mcp.catalog(c.id)}
            connections[c.slug] = Connection(c.status, tuple(c.write_tools), tools, tuple(c.allowed_groups))
        peers: dict[str, Peer] = {}
        for a in assistants:
            published = (await uow.assistants.version(a.id, a.published_version)
                         if a.published_version is not None else None)
            peers[a.slug] = Peer(published is not None,
                                 tuple(d.assistant for d in published.definition.delegates) if published else (),
                                 use_groups(a.grants))
        return TenantState(connections, frozenset(await available_skills(uow, self._skills)), peers,
                           dict(await uow.voices.groups()))

    async def _issues(self, uow: StudioUnit, a: Assistant, state: TenantState, *, with_evals: bool) -> list[Issue]:
        audience = use_groups(a.grants)
        issues = definition_issues(a.slug, a.definition, state, IssueTarget.DRAFT, own_groups=audience)
        seen: set[int] = set()
        for target, version in ((IssueTarget.PRODUCTION, a.published_version), (IssueTarget.TEST, a.test_version)):
            if version is None or version in seen:
                continue
            seen.add(version)
            v = await uow.assistants.version(a.id, version)
            if v is not None:
                issues += definition_issues(a.slug, v.definition, state, target, version, audience)
        if with_evals:
            issues += eval_issues(a.definition, await uow.evals.cases(a.id), await uow.evals.mock_tools(a.id), state)
        return issues

    async def for_assistant(self, actor: Principal, assistant_id: UUID) -> list[Issue]:
        """Asistanın uyarı paneli: `görür` ve üstü (YT3 adım 8a; düzenleyen de uyarıları görsün). Kullanamıyorsa 404."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.VIEW)
            state = await self._state(uow, await uow.assistants.list())
            return await self._issues(uow, assistant, state, with_evals=True)

    async def summary(self, actor: Principal) -> list[AssistantIssues]:
        """Kurum geneli: sorunu olan asistanlar (değerlendirme dahil)."""
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            assistants = await uow.assistants.list()
            state = await self._state(uow, assistants)
            out = [AssistantIssues(a, await self._issues(uow, a, state, with_evals=True)) for a in assistants]
        return [x for x in out if x.issues]

    async def impact(self, actor: Principal, connection: str | None = None,
                     skill: str | None = None) -> list[Assistant]:
        """Silme / araç kapatma / geri çekme öncesi: taslağı ya da çalışan sürümü bunu kullanan asistanlar."""
        actor.require(Perm.ASSISTANTS_MANAGE)
        if not connection and not skill:
            raise AppError("validation_error", 422, "Bağlantı ya da skill ver")
        async with self._scope(actor.tenant_id) as uow:
            out: list[Assistant] = []
            for a in await uow.assistants.list():
                definitions = [a.definition]
                for version in {v for v in (a.published_version, a.test_version) if v is not None}:
                    v = await uow.assistants.version(a.id, version)
                    if v is not None:
                        definitions.append(v.definition)
                if any(uses(d, connection, skill) for d in definitions):
                    out.append(a)
            return out
