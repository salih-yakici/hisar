"""Genel sohbetin proje tarafı (KPA adım 4, ADR-110; security KPA §3 şart 5 ve 7): sohbetin projesi ve bu turda
modele gidecek talimat — conversations servislerinin tek okuması.

- Yeni sohbette proje istekten gelir: kurumda projeler kapalıysa 403 `projects_disabled`, projeye erişimin yoksa
  (kurum yöneticisi dahil) 404 `project_not_found`.
- Proje tek yetki kuralından okunur (`project_access.py`). `CHAT_ACCESS`: projede sohbetin istediği yetki. Paylaşılan
  talimat ancak koşuya paylaşıldığı bildirilip kişisel bellek kapatılınca başkasının istemine girebilir (PPY K2,
  adım 9); o zamana kadar yalnızca sahibin sohbeti: paylaşımla gelen 403.
- Devam eden sohbette proje konuşmanın kendi kaydından (istemciden değil); talimat her turda güncel proje kaydından.
  Kurum projeleri kapattıysa sohbet talimatsız sürer: kullanıcı metni sistem istemine girmez.
- Boş talimat gönderilmez; proje adı ve kimliği hiçbir zaman modele gitmez.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.conversations.contract import ProjectAccess
from modules.conversations.domain.project import require_open
from modules.conversations.ports import ConversationsUnit
from modules.conversations.services.project_access import accessible_project, find_project

CHAT_ACCESS = ProjectAccess.OWNER


@dataclass(frozen=True)
class ProjectTurn:
    """Sohbetin projesi (`id`, konuşmaya yazılır) ve bu turun talimatı (`instructions`; yoksa gönderilmez)."""
    id: UUID | None = None
    instructions: str | None = None


async def project_turn(uow: ConversationsUnit, actor: Principal, user_id: UUID, limits: Mapping[Limit, int],
                       project_id: UUID | None, *, new_chat: bool) -> ProjectTurn:
    if project_id is None:
        return ProjectTurn()
    if new_chat:
        require_open(limits)
        opened = await accessible_project(uow, actor, user_id, limits, project_id, CHAT_ACCESS)
        return ProjectTurn(project_id, opened.instructions or None)
    if limits[Limit.PROJECTS_PER_USER] == 0:
        return ProjectTurn(project_id)
    found = await find_project(uow, actor, user_id, limits, project_id)
    return ProjectTurn(project_id, found.instructions or None if found and found.access is CHAT_ACCESS else None)
