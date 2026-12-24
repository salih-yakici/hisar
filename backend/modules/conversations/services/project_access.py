"""Projeyi yetkisiyle okumanın tek yolu (PPY; security §5 şart 2.1): bütün servisler projeyi buradan alır. Kural saf
(`domain/project_access.py`); burada yalnızca proje, paylaşımları ve sahibinin e-postası aynı işlemde okunur."""
from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.conversations.contract import Project, ProjectAccess
from modules.conversations.domain.project_access import require_access, seen_by
from modules.conversations.ports import ConversationsUnit


async def find_project(uow: ConversationsUnit, actor: Principal, user_id: UUID, limits: Mapping[Limit, int],
                       project_id: UUID) -> Project | None:
    """Kişinin eriştiği proje, yetkisiyle; erişimi yoksa None."""
    found = await uow.projects.find(project_id, user_id)
    if found is None:
        return None
    shares = (await uow.project_shares.for_projects([project_id])).get(project_id, [])
    seen = seen_by(found, shares, user_id, actor.groups, limits)
    if seen is None or seen.access is ProjectAccess.OWNER:
        return seen
    return replace(seen, owner_email=(await uow.users.emails([seen.owner_id])).get(seen.owner_id))


async def visible_projects(uow: ConversationsUnit, actor: Principal, user_id: UUID, limits: Mapping[Limit, int],
                           project_ids: Collection[UUID]) -> dict[UUID, Project]:
    """Verilenlerden kişinin eriştikleri (liste için; talimat kısaltılmış, sahibin e-postası yok)."""
    shares = await uow.project_shares.for_projects(project_ids)
    found = await uow.projects.previews(project_ids, user_id)
    return {p.id: seen for p in found
            if (seen := seen_by(p, shares.get(p.id, []), user_id, actor.groups, limits)) is not None}


async def accessible_project(uow: ConversationsUnit, actor: Principal, user_id: UUID, limits: Mapping[Limit, int],
                             project_id: UUID, minimum: ProjectAccess = ProjectAccess.VIEW) -> Project:
    return require_access(await find_project(uow, actor, user_id, limits, project_id), minimum)
