"""Genel sohbetin proje tarafı (KPA adım 4, ADR-110; PPY Ek 1; security KPA §3 şart 5 ve 7, PPY §5 şart 2.3, 2.5–2.7):
sohbetin projesi, bu turda modele gidecek talimat, cevabın kaydedileceği proje ve geçmişteki proje bilgisi.

- Proje her turda tek yetki kuralından okunur (`project_access.py`). Yeni sohbette istekten gelir: kurumda projeler
  kapalıysa 403 `projects_disabled`, erişimin yoksa (kurum yöneticisi dahil) 404 `project_not_found`.
- Devam eden sohbette proje konuşmanın kendi kaydından (istemciden değil), talimat güncel proje kaydından. Erişim
  kalktıysa ya da kurum projeleri kapattıysa sohbet talimatsız sürer.
- Talimatla birlikte paylaşılmış sayılıp sayılmadığı da gider (`is_shared_run`); harness kişisel belleği buna göre
  kapatır (PPY K2). Boş talimat gönderilmez; proje ve sahip adı ile kimliği hiçbir zaman modele gitmez.
- Cevap beklenirken erişim kalkabilir: kaydeden işlem projeyi silinmeye karşı kilitleyip yetkiyi yeniden okur.
  Başkasının projesinde erişim yoksa cevap kaybolmaz, sohbet projesiz açılır; kişinin kendi projesi silindiyse 404
  (sildiği projenin sohbeti geri gelmez).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.conversations.contract import Conversation, Project, ProjectAccess, ProjectInstructions
from modules.conversations.domain.project import PROJECT_NOT_FOUND, require_open
from modules.conversations.domain.project_access import is_shared_run
from modules.conversations.ports import ConversationsUnit
from modules.conversations.services.project_access import accessible_project, find_project, visible_projects


@dataclass(frozen=True)
class ProjectTurn:
    """Sohbetin projesi (`id`), kişinin kendi projesi mi (`own`) ve bu turun talimatı (yoksa gönderilmez)."""
    id: UUID | None = None
    own: bool = False
    instructions: ProjectInstructions | None = None


async def project_turn(uow: ConversationsUnit, actor: Principal, user_id: UUID, limits: Mapping[Limit, int],
                       project_id: UUID | None, *, new_chat: bool) -> ProjectTurn:
    if project_id is None:
        return ProjectTurn()
    if new_chat:
        require_open(limits)
        found: Project | None = await accessible_project(uow, actor, user_id, limits, project_id)
    else:
        found = await find_project(uow, actor, user_id, limits, project_id)
    if found is None:
        return ProjectTurn(project_id)
    send = found.instructions and limits[Limit.PROJECTS_PER_USER] > 0
    return ProjectTurn(project_id, found.access is ProjectAccess.OWNER,
                       ProjectInstructions(found.instructions, is_shared_run(found)) if send else None)


async def project_to_save(uow: ConversationsUnit, actor: Principal, user_id: UUID, turn: ProjectTurn) -> UUID | None:
    """Cevapla açılan sohbetin projesi, kaydeden işlemde. Kilit yetkiden önce: süren silme beklenir."""
    if turn.id is None:
        return None
    if await uow.projects.lock_for_chat(turn.id) and await find_project(
            uow, actor, user_id, await uow.effective_limits(), turn.id) is not None:
        return turn.id
    if turn.own:
        raise AppError(*PROJECT_NOT_FOUND)
    return None


async def with_projects(uow: ConversationsUnit, actor: Principal, user_id: UUID,
                        conversations: Sequence[Conversation]) -> list[Conversation]:
    """Kişinin kendi sohbetleri, proje adıyla; projesine artık erişemediği sohbette kimlik yerine `project_lost`."""
    ids = {c.project_id for c in conversations if c.project_id is not None}
    if not ids:
        return [*conversations]
    seen = await visible_projects(uow, actor, user_id, await uow.effective_limits(), ids)

    def described(c: Conversation) -> Conversation:
        if c.project_id is None:
            return c
        project = seen.get(c.project_id)
        if project is None:
            return replace(c, project_id=None, project_lost=True)
        return replace(c, project_name=project.name)
    return [described(c) for c in conversations]
