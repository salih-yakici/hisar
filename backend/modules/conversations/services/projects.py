"""Kişisel projeler (KPA, ADR-110): ad + kalıcı talimat; proje sohbetleri genel sohbette o talimatla çalışır.

- Yalnızca sahibi görür (`user_id = aktör`; kurum yöneticisi dahil başkası, başka kurum, olmayan 404).
- Kurumun `projects_per_user` kısıtı sayıyı sınırlar; 0 → her işlem 403 `projects_disabled` (veri silinmez).
- Talimat sistem istemine girer ve geçit sistem iletisini yargılamaz: kayıtta kurumun varsayılan koruma profiliyle
  (girdi tarafı, `Source.GATEWAY` — Etkinlik'te görünür) denetlenir; boş talimat ve değişmeyen talimat denetlenmez.
  Yargıç metnin tamamına bakar (`JudgeScope.FULL`, PPY): bir pencere denetlenemezse kayıt 503.
  Ret ve kesintide hiçbir şey yazılmaz (security §3 şart 1–4). Genel sohbetin `_prepare` / `_save` düzeni: kısa
  işlemde sahiplik, kısıt ve idempotency ayırması; koruma denetimi işlem DIŞINDA (havuz bağlantısı beklemez); yazma
  işleminde kurum kısıtı, sahiplik ve sayı yeniden doğrulanır (sayı kişi başı işlem kilidiyle). Denetimden sonra
  saklanacak (maskeli) metin de sınırı aşmaz (422). Yazma olmazsa idempotency ayırması bırakılır.
- Ad ve talimat loglanmaz; denetim kaydında yalnızca kimlik, kişi ve sayılar (şart 10).
- Silme bugünkü sohbet silmesiyle aynı temizliği yapar: sohbetler, iletiler, ekler CASCADE; resim nesneleri işlem
  sonrası silinir (silinemezse süpürücü toplar).
"""
from __future__ import annotations

import logging
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.gateway_errors import block_error
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.conversations.contract import ImageStore, Project
from modules.conversations.domain.project import (
    GUARD_UNAVAILABLE,
    PROJECT_NOT_FOUND,
    clean_instructions,
    clean_name,
    require_open,
)
from modules.conversations.ports import ConversationsScope
from modules.conversations.services.actors import current_user_id
from modules.conversations.services.image_upload import release_images
from modules.conversations.services.project_turn import owned_project
from modules.guard.contract import (
    KEYWORD_BLOCK_LABEL,
    CheckResult,
    GuardChecks,
    GuardServiceUnavailableError,
    JudgeScope,
    ProfileRef,
    Side,
    Source,
    Verdict,
)

IDEMPOTENCY_SCOPE = "conversations.project_create"
log = logging.getLogger("hisar.conversations")


def screened_text(result: CheckResult) -> str:
    """Kayıttaki koruma kararı (security §3 şart 2–3): yalnızca uygulanan engel (`verdict = block`) reddeder; izle
    kipindeki `would_block`, işaret ve yönlendirme kaydı engellemez. Yargıç denetleyemediyse (`unchecked`) kalıcı metin
    geçirilmez (503). Saklanan metin denetimin uyguladığı metindir (maskede maskeli; sistem iletisi geçitte
    maskelenmez)."""
    if result.unchecked:
        raise AppError(*GUARD_UNAVAILABLE)
    if result.verdict == Verdict.BLOCK:
        label = result.blocked_by if result.blocked_by and result.blocked_by != KEYWORD_BLOCK_LABEL else ""
        raise block_error(label, "input", result.refusal)
    return result.text


def _check_room(count: int, limit: int) -> None:
    if count >= limit:
        raise AppError("project_limit_reached", 409, f"Proje sınırı ({limit}) dolu")


class ProjectService:
    def __init__(self, scope: ConversationsScope, guard: GuardChecks, images: ImageStore | None = None) -> None:
        """`guard`: kurumun koruma denetimi (guard sözleşmesi; portalda guard-service'e HTTP). `images`: proje
        sohbetlerinin resim nesneleri (GR)."""
        self._scope, self._guard, self._images = scope, guard, images

    async def _screened(self, tenant_id: UUID, instructions: str) -> str:
        if not instructions:
            return instructions
        try:
            result = await self._guard.check(tenant_id, ProfileRef(None), Side.INPUT, instructions, Source.GATEWAY,
                                             JudgeScope.FULL)
        except GuardServiceUnavailableError:
            raise AppError(*GUARD_UNAVAILABLE) from None
        return screened_text(result)

    async def list(self, actor: Principal) -> list[Project]:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            require_open(await uow.effective_limits())
            return await uow.projects.list(user_id)

    async def get(self, actor: Principal, project_id: UUID) -> Project:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            require_open(await uow.effective_limits())
            return await owned_project(uow, user_id, project_id)

    async def create(self, actor: Principal, name: str, instructions: str = "",
                     idempotency_key: str | None = None) -> Project:
        actor.require(Perm.CHAT_USE)
        name = clean_name(name)
        async with self._scope(actor.tenant_id) as uow:             # 1. kısa işlem: kısıt, ayırma, erken sayı
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            limit = require_open(limits)
            instructions = clean_instructions(instructions, limits)
            if idempotency_key:
                fingerprint = canonical_digest({"user": str(user_id), "name": name, "instructions": instructions})
                stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key, fingerprint)
                if stored is not None:
                    return await owned_project(uow, user_id, UUID(str(stored["id"])))
            _check_room(await uow.projects.count(user_id), limit)
        try:
            screened = clean_instructions(await self._screened(actor.tenant_id, instructions), limits)   # 2. dışarıda
            async with self._scope(actor.tenant_id) as uow:         # 3. yazma: kilit, yeniden doğrulama
                limit = require_open(await uow.effective_limits())
                await uow.projects.lock_owner(user_id)
                _check_room(await uow.projects.count(user_id), limit)
                project = await uow.projects.create(user_id, name, screened)
                await uow.audit.append("project.created", resource=str(project.id), actor_type="user",
                                       user_id=user_id,
                                       detail={"by": actor.subject, "instructions_chars": len(project.instructions)})
                if idempotency_key:
                    await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key, {"id": str(project.id)})
        except BaseException:
            if idempotency_key:
                await self._release(actor.tenant_id, idempotency_key)
            raise
        return project

    async def _release(self, tenant_id: UUID, key: str) -> None:
        """Yazılamayan açmanın ayırmasını bırakır. Bırakılamazsa asıl hata gölgelenmez: loglanır (içeriksiz) ve
        çağıran asıl hatayı yükseltir; ayırma 24 saatte kendiliğinden düşer."""
        try:
            async with self._scope(tenant_id) as uow:
                await uow.idempotency.release(IDEMPOTENCY_SCOPE, key)
        except Exception:
            log.warning("conversations.project_release_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)

    async def update(self, actor: Principal, project_id: UUID, *, name: str | None = None,
                     instructions: str | None = None) -> Project:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:             # 1. kısa işlem: kısıt, sahiplik
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            require_open(limits)
            current = await owned_project(uow, user_id, project_id)
        new_name = clean_name(name) if name is not None else current.name
        new_instructions = current.instructions
        # Değişmeyen talimat yeniden denetlenmez ve düşürülen sınıra takılmaz (kırpma harness'ta, istemde)
        if instructions is not None and instructions.strip() != current.instructions:
            cleaned = clean_instructions(instructions, limits)
            new_instructions = clean_instructions(await self._screened(actor.tenant_id, cleaned), limits)  # 2.
        async with self._scope(actor.tenant_id) as uow:             # 3. yazma: yeniden doğrulama
            require_open(await uow.effective_limits())
            updated = await uow.projects.update(user_id, project_id, new_name, new_instructions)
            if updated is None:                                     # bu arada silindi
                raise AppError(*PROJECT_NOT_FOUND)
            await uow.audit.append("project.updated", resource=str(project_id), actor_type="user", user_id=user_id,
                                   detail={"by": actor.subject, "instructions_chars": len(updated.instructions)})
        return updated

    async def delete(self, actor: Principal, project_id: UUID) -> int:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            require_open(await uow.effective_limits())
            await owned_project(uow, user_id, project_id)
            conversations = await uow.projects.conversation_ids(user_id, project_id)
            keys = await uow.attachments.image_keys(user_id, conversation_ids=conversations) if conversations else []
            if not await uow.projects.delete(user_id, project_id):
                raise AppError(*PROJECT_NOT_FOUND)
            await uow.audit.append("project.deleted", resource=str(project_id), actor_type="user", user_id=user_id,
                                   detail={"by": actor.subject, "conversations": len(conversations)})
        await release_images(self._images, keys)
        return len(conversations)
