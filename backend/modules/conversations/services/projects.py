"""Kişisel projeler (KPA, ADR-110; paylaşım PPY Ek 1): ad + kalıcı talimat; proje sohbetleri genel sohbette o
talimatla çalışır.

- Erişim tek kuraldan (`project_access.py`): okumak görüntüleme, değiştirmek düzenleme, silmek sahiplik ister. Erişimi
  olmayan (kurum yöneticisi dahil), başka kurum ve olmayan 404; yetkisi yetmeyen 403.
- Kurumun `projects_per_user` kısıtı sayıyı sınırlar; 0 → her işlem 403 `projects_disabled` (veri silinmez).
- Talimat sistem istemine girer ve geçit sistem iletisini yargılamaz: kayıtta kurumun varsayılan koruma profiliyle
  (girdi tarafı, `Source.GATEWAY` — Etkinlik'te görünür) denetlenir; boş talimat ve değişmeyen talimat denetlenmez.
  Yargıç metnin tamamına bakar (`JudgeScope.FULL`, PPY): bir pencere denetlenemezse kayıt 503.
  Ret ve kesintide hiçbir şey yazılmaz (security §3 şart 1–4). Genel sohbetin `_prepare` / `_save` düzeni: kısa
  işlemde sahiplik, kısıt ve idempotency ayırması; koruma denetimi işlem DIŞINDA (havuz bağlantısı beklemez); yazma
  işleminde kurum kısıtı, yetki ve sayı yeniden doğrulanır (sayı kişi başı işlem kilidiyle). Güncelleme her zaman sürüm
  koşulludur: denetim sürerken yetkisi kalkan yazamaz, araya giren değişiklik ezilmez (409 `project_conflict`).
  Denetimden sonra saklanacak (maskeli) metin de sınırı aşmaz (422). Yazma olmazsa idempotency ayırması bırakılır.
- Ad ve talimat loglanmaz; denetim kaydında yalnızca kimlik, kişi ve sayılar (şart 10).
- `instructions_by_other`: talimatı sahibi olmayan biri değiştirince doğru, sahibi değiştirince yanlış; ad değişikliği
  ve değişmeyen talimat dokunmaz (security PPY bulgu 1).
- Silme yalnızca sahibin sohbetlerini siler (iletiler, ekler CASCADE; resim nesneleri işlem sonrası, silinemezse
  süpürücü toplar); başkalarının sohbetleri projesiz kalır.
"""
from __future__ import annotations

import logging
from dataclasses import replace
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.gateway_errors import block_error
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.conversations.contract import ImageStore, Project, ProjectAccess
from modules.conversations.domain.project import (
    GUARD_UNAVAILABLE,
    PROJECT_NOT_FOUND,
    clean_instructions,
    clean_name,
    require_open,
)
from modules.conversations.domain.project_access import PROJECT_CONFLICT, require_version, seen_by
from modules.conversations.ports import ConversationsScope
from modules.conversations.services.actors import current_user_id
from modules.conversations.services.image_upload import release_images
from modules.conversations.services.project_access import accessible_project
from modules.conversations.services.workspace_release import release_workspaces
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
from modules.sandbox.contract import SandboxFiles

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
    def __init__(self, scope: ConversationsScope, guard: GuardChecks, images: ImageStore | None = None,
                 files: SandboxFiles | None = None) -> None:
        """`guard`: kurumun koruma denetimi (guard sözleşmesi; portalda guard-service'e HTTP). `images`: proje
        sohbetlerinin resim nesneleri (GR). `files`: onların çalışma alanı arşivleri (CAK)."""
        self._scope, self._guard, self._images, self._files = scope, guard, images, files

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
            limits = await uow.effective_limits()
            require_open(limits)
            found = await uow.projects.list(user_id)
            shares = await uow.project_shares.for_projects([p.id for p in found])
            return [v for p in found
                    if (v := seen_by(p, shares.get(p.id, []), user_id, actor.groups, limits)) is not None]

    async def get(self, actor: Principal, project_id: UUID) -> Project:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            require_open(limits)
            return await accessible_project(uow, actor, user_id, limits, project_id)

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
                    return await accessible_project(uow, actor, user_id, limits, UUID(str(stored["id"])))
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
                     instructions: str | None = None, version: int | None = None) -> Project:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:             # 1. kısa işlem: kısıt, yetki, sürüm
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            require_open(limits)
            current = await accessible_project(uow, actor, user_id, limits, project_id, ProjectAccess.EDIT)
            require_version(current.version, version)
        new_name = clean_name(name) if name is not None else current.name
        new_instructions = current.instructions
        # Değişmeyen talimat yeniden denetlenmez ve düşürülen sınıra takılmaz (kırpma harness'ta, istemde)
        if instructions is not None and instructions.strip() != current.instructions:
            cleaned = clean_instructions(instructions, limits)
            new_instructions = clean_instructions(await self._screened(actor.tenant_id, cleaned), limits)  # 2.
        async with self._scope(actor.tenant_id) as uow:             # 3. yazma: yeniden doğrulama
            limits = await uow.effective_limits()
            require_open(limits)
            latest = await accessible_project(uow, actor, user_id, limits, project_id, ProjectAccess.EDIT)
            by_other = (latest.access is not ProjectAccess.OWNER if new_instructions != current.instructions
                        else current.instructions_by_other)
            updated = await uow.projects.update(project_id, user_id, new_name, new_instructions,
                                                version=current.version, by_other=by_other)
            if updated is None:                                     # bu arada değişti, paylaşımı değişti ya da silindi
                raise AppError(*PROJECT_CONFLICT)
            await uow.audit.append("project.updated", resource=str(project_id), actor_type="user", user_id=user_id,
                                   detail={"by": actor.subject, "instructions_chars": len(updated.instructions)})
        return replace(updated, access=latest.access, owner_email=latest.owner_email, sharing=latest.sharing,
                       can_leave=latest.can_leave)

    async def delete(self, actor: Principal, project_id: UUID) -> int:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            require_open(limits)
            await uow.projects.lock_for_delete(project_id)          # silme sürerken projede yeni sohbet açılmaz
            await accessible_project(uow, actor, user_id, limits, project_id, ProjectAccess.OWNER)
            conversations = await uow.projects.conversation_ids(user_id, project_id)
            keys = await uow.attachments.image_keys(user_id, conversation_ids=conversations) if conversations else []
            others = await uow.projects.others_conversation_count(user_id, project_id)
            gone = await uow.projects.delete(user_id, project_id)
            if gone is None:
                raise AppError(*PROJECT_NOT_FOUND)
            await uow.audit.append("project.deleted", resource=str(project_id), actor_type="user", user_id=user_id,
                                   detail={"by": actor.subject, "conversations": len(gone),
                                           "other_conversations": others})
        await release_images(self._images, keys)
        await release_workspaces(self._files, actor.tenant_id, gone)
        return len(gone)
