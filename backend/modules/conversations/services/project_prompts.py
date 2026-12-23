"""Projenin hazır prompt'ları (PPY, ADR-110 Ek 1 madde 7): ad + metin; kişi seçince yazma kutusuna gelir.

- Her işlem önce projedeki yetkiyi denetler (`project_access.py`, tek kural): okumak görüntüleme, yazmak düzenleme ister
  (yetmezse 403); erişimi olmayan (kurum yöneticisi dahil), başka kurum, olmayan 404 `project_not_found`; kurumda
  projeler kapalıysa 403. Başka projenin prompt'u 404 `project_prompt_not_found`.
- Yazma proje satırı kilidi altında: paylaşım değişikliğiyle sıralanır, yetki kilitten sonra okunur. Güncelleme sürüm
  koşulludur (409 `project_conflict`).
- Sayı kurumun `project_prompts_max` kısıtıyla sınırlı (0 = eklenemez, var olanlar kalır); aynı kilit eşzamanlı
  eklemede sınırı korur. Metnin sınırı tek iletinin sınırı (`chat_message_max_chars`); değişmeyen metin düşürülen sınıra
  takılmaz.
- Kayıtta koruma denetiminden geçmez: sistem istemine girmez, kullanıcı iletisi olarak gönderilince geçitte denetlenir.
- Ad ve metin loglanmaz; denetim kaydında yalnızca kimlikler, kişi ve uzunluk.
"""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.conversations.contract import ProjectAccess, ProjectPrompt
from modules.conversations.domain.project import (
    PROJECT_NOT_FOUND,
    PROMPT_NOT_FOUND,
    clean_prompt_body,
    clean_prompt_name,
    require_open,
)
from modules.conversations.domain.project_access import PROJECT_CONFLICT, require_version
from modules.conversations.ports import ConversationsScope, ConversationsUnit
from modules.conversations.services.actors import current_user_id
from modules.conversations.services.project_access import accessible_project


async def _audit(uow: ConversationsUnit, action: str, actor: Principal, user_id: UUID, project_id: UUID,
                 prompt_id: UUID, **detail: int) -> None:
    await uow.audit.append(action, resource=str(prompt_id), actor_type="user", user_id=user_id,
                           detail={"by": actor.subject, "project_id": str(project_id), **detail})


async def _writable(uow: ConversationsUnit, actor: Principal, project_id: UUID) -> tuple[UUID, Mapping[Limit, int]]:
    """Kurumun kısıtı, proje satırı kilidi ve (kilit altında) düzenleme yetkisi."""
    user_id = await current_user_id(uow, actor)
    limits = await uow.effective_limits()
    require_open(limits)
    if not await uow.projects.lock(project_id):
        raise AppError(*PROJECT_NOT_FOUND)
    await accessible_project(uow, actor, user_id, limits, project_id, ProjectAccess.EDIT)
    return user_id, limits


class ProjectPromptService:
    def __init__(self, scope: ConversationsScope) -> None:
        self._scope = scope

    async def list(self, actor: Principal, project_id: UUID) -> list[ProjectPrompt]:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            require_open(limits)
            await accessible_project(uow, actor, user_id, limits, project_id)
            return await uow.project_prompts.list(project_id)

    async def create(self, actor: Principal, project_id: UUID, name: str, body: str) -> ProjectPrompt:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _writable(uow, actor, project_id)
            name, body = clean_prompt_name(name), clean_prompt_body(body, limits)
            limit = limits[Limit.PROJECT_PROMPTS_MAX]
            if await uow.project_prompts.count(project_id) >= limit:
                raise AppError("project_prompt_limit_reached", 409, f"Projenin hazır prompt sınırı ({limit}) dolu")
            prompt = await uow.project_prompts.create(project_id, name, body)
            await _audit(uow, "project.prompt_created", actor, user_id, project_id, prompt.id, body_chars=len(body))
            return prompt

    async def update(self, actor: Principal, project_id: UUID, prompt_id: UUID, *, name: str | None = None,
                     body: str | None = None, version: int | None = None) -> ProjectPrompt:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _writable(uow, actor, project_id)
            current = await uow.project_prompts.get(project_id, prompt_id)
            if current is None:
                raise AppError(*PROMPT_NOT_FOUND)
            require_version(current.version, version)
            new_name = clean_prompt_name(name) if name is not None else current.name
            changed = body is not None and body.strip() != current.body
            new_body = clean_prompt_body(body, limits) if body is not None and changed else current.body
            updated = await uow.project_prompts.update(project_id, prompt_id, new_name, new_body,
                                                       version=current.version)
            if updated is None:
                raise AppError(*PROJECT_CONFLICT)
            await _audit(uow, "project.prompt_updated", actor, user_id, project_id, prompt_id,
                         body_chars=len(updated.body))
            return updated

    async def delete(self, actor: Principal, project_id: UUID, prompt_id: UUID) -> None:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, _ = await _writable(uow, actor, project_id)
            if not await uow.project_prompts.delete(project_id, prompt_id):
                raise AppError(*PROMPT_NOT_FOUND)
            await _audit(uow, "project.prompt_deleted", actor, user_id, project_id, prompt_id)
