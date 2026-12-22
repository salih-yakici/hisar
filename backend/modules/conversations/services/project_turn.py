"""Genel sohbetin proje tarafı (KPA adım 4, ADR-110; security KPA §3 şart 5 ve 7): sohbetin projesi ve bu turda
modele gidecek talimat — conversations servislerinin tek okuması.

- Yeni sohbette proje istekten gelir: kurumda projeler kapalıysa 403 `projects_disabled`, kendi projen değilse
  (kurum yöneticisi dahil) 404 `project_not_found`.
- Devam eden sohbette proje konuşmanın kendi kaydından (istemciden değil); talimat her turda güncel proje kaydından.
  Kurum projeleri kapattıysa sohbet talimatsız sürer: kullanıcı metni sistem istemine girmez.
- Boş talimat gönderilmez; proje adı ve kimliği hiçbir zaman modele gitmez.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.conversations.contract import Project
from modules.conversations.domain.project import PROJECT_NOT_FOUND, require_open
from modules.conversations.ports import ConversationsUnit


@dataclass(frozen=True)
class ProjectTurn:
    """Sohbetin projesi (`id`, konuşmaya yazılır) ve bu turun talimatı (`instructions`; yoksa gönderilmez)."""
    id: UUID | None = None
    instructions: str | None = None


async def owned_project(uow: ConversationsUnit, user_id: UUID, project_id: UUID) -> Project:
    found = await uow.projects.get(user_id, project_id)
    if found is None:                  # başkasının (yönetici dahil) ve başka kurumun projesi de buraya düşer: 404
        raise AppError(*PROJECT_NOT_FOUND)
    return found


async def project_turn(uow: ConversationsUnit, user_id: UUID, limits: Mapping[Limit, int], project_id: UUID | None,
                       *, new_chat: bool) -> ProjectTurn:
    if project_id is None:
        return ProjectTurn()
    if new_chat:
        require_open(limits)
        return ProjectTurn(project_id, (await owned_project(uow, user_id, project_id)).instructions or None)
    if limits[Limit.PROJECTS_PER_USER] == 0:
        return ProjectTurn(project_id)
    found = await uow.projects.get(user_id, project_id)
    return ProjectTurn(project_id, found.instructions or None if found else None)
