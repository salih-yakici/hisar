"""Asistan bağımlılık uyarıları (ADR-049, owner/admin): asistan başına sorunlar, kurum geneli sayılar ve silme /
kapatma öncesi etkilenecek asistanlar. Hesap saf (`domain/dependencies`); burada yalnızca güncel durum toplanır."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from modules.studio.contract import Skill
from portal_api.domain.assistant import Assistant
from portal_api.domain.dependencies import (
    WARNING,
    Connection,
    Issue,
    Peer,
    TenantState,
    definition_issues,
    eval_issues,
    uses,
)
from portal_api.ports import TenantScope
from portal_api.services.skills_service import available_skills


@dataclass(frozen=True)
class AssistantIssues:
    assistant: Assistant
    issues: list[Issue]

    @property
    def warnings(self) -> int:
        return sum(1 for i in self.issues if i.severity == WARNING)


class DependenciesService:
    def __init__(self, scope: TenantScope, skills: dict[str, Skill]) -> None:
        self._scope, self._skills = scope, skills

    async def _state(self, uow, assistants: list[Assistant]) -> TenantState:
        connections = {}
        for c in await uow.mcp.list():
            tools = {t.name: t.schema_hash for t in await uow.mcp.catalog(c.id)}
            connections[c.slug] = Connection(c.status, tuple(c.write_tools), tools)
        peers = {}
        for a in assistants:
            published = (await uow.assistants.version(a.id, a.published_version)
                         if a.published_version is not None else None)
            peers[a.slug] = Peer(published is not None,
                                 tuple(d.assistant for d in published.definition.delegates) if published else ())
        return TenantState(connections, frozenset(await available_skills(uow, self._skills)), peers)

    async def _issues(self, uow, a: Assistant, state: TenantState, with_evals: bool) -> list[Issue]:
        issues = definition_issues(a.slug, a.definition, state, "draft")
        seen: set[int] = set()
        for target, version in (("production", a.published_version), ("test", a.test_version)):
            if version is None or version in seen:
                continue
            seen.add(version)
            v = await uow.assistants.version(a.id, version)
            if v is not None:
                issues += definition_issues(a.slug, v.definition, state, target, version)
        if with_evals:
            issues += eval_issues(a.definition, await uow.evals.cases(a.id), await uow.evals.mock_tools(a.id), state)
        return issues

    async def for_assistant(self, actor: Principal, assistant_id: UUID) -> list[Issue]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            assistant = await uow.assistants.get(assistant_id)
            if assistant is None:
                raise AppError("not_found", 404, "Asistan bulunamadı")
            state = await self._state(uow, await uow.assistants.list())
            return await self._issues(uow, assistant, state, with_evals=True)

    async def summary(self, actor: Principal) -> list[AssistantIssues]:
        """Kurum geneli: sorunu olan asistanlar (değerlendirme dahil)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            assistants = await uow.assistants.list()
            state = await self._state(uow, assistants)
            out = [AssistantIssues(a, await self._issues(uow, a, state, with_evals=True)) for a in assistants]
        return [x for x in out if x.issues]

    async def impact(self, actor: Principal, connection: str | None = None,
                     skill: str | None = None) -> list[Assistant]:
        """Silme / araç kapatma / geri çekme öncesi: taslağı ya da çalışan sürümü bunu kullanan asistanlar."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        if not connection and not skill:
            raise AppError("validation_error", 422, "Bağlantı ya da skill ver")
        async with self._scope(actor.tenant_id) as uow:
            out = []
            for a in await uow.assistants.list():
                definitions = [a.definition]
                for version in {a.published_version, a.test_version} - {None}:
                    v = await uow.assistants.version(a.id, version)
                    if v is not None:
                        definitions.append(v.definition)
                if any(uses(d, connection, skill) for d in definitions):
                    out.append(a)
            return out
