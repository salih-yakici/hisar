from __future__ import annotations

import logging
from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.permissions import expand
from modules.platform.contract import User, UserRemoved, normalize_groups
from modules.platform.domain.users import ensure_not_last_owner, require_can_assign
from modules.platform.ports import IdentityUsers, PlatformScope, RateLimiter

log = logging.getLogger(__name__)


async def actor_user_id(uow, actor: Principal) -> UUID | None:
    """Denetim kaydının `user_id`'si: işlemi yapan kullanıcı (security Y11); kurumda değilse (operatör) None."""
    me = await uow.users.get_by_subject(actor.subject)
    return me.id if me else None

class UsersService:
    """Kiracı üyeleri (ADR-015): üyelik yalnızca davetle. Hesap ve sistem rolü kurumun Keycloak realm'inde (YT1,
    ADR-092; izinlerin kaynağı), üyelik ve gruplar users tablosunda; rol değişikliği önce Keycloak'a yazılır."""

    def __init__(self, scope: PlatformScope, identities: IdentityUsers, limiter: RateLimiter) -> None:
        self._scope, self._identities, self._limiter = scope, identities, limiter

    async def list(self, actor: Principal) -> list[User]:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.users.list()

    async def invite(self, actor: Principal, email: str, role: Role, groups: list[str]) -> User:
        require_can_assign(actor, role)
        groups_ = normalize_groups(groups)
        email = email.strip().lower()
        await self._check_invite_limits(actor)   # Keycloak'tan ÖNCE: reddedilen davet hesap açmaz, e-posta atmaz
        slug = await self._slug(actor)
        keycloak_id, needs_setup = await self._identities.ensure_user(slug, email, verified=False)
        await self._identities.set_role(slug, keycloak_id, role.value)
        permissions = await self._identities.effective_permissions(slug, keycloak_id)
        try:
            async with self._scope(actor.tenant_id) as uow:
                user = await uow.users.create(keycloak_id, email, role, groups_)
                await uow.users.set_permissions(user.id, permissions)
                await uow.audit.append("user.invited", resource=str(user.id), actor_type="user",
                                       user_id=await actor_user_id(uow, actor),
                                       detail={"by": actor.subject, "role": role.value, "setup_email": needs_setup})
        except AppError as exc:
            if exc.code == "user_in_other_tenant":   # bu realm'de açılan hesap sahipsiz kalmasın
                await self._identities.remove(slug, keycloak_id)
            raise
        if needs_setup:   # parolası olmayan hesap (yeni ya da kurulumu bitmemiş)
            await self._identities.send_setup_email(slug, keycloak_id)
        return user

    async def update(self, actor: Principal, user_id: UUID, role: Role | None, groups: list[str] | None) -> User:
        async with self._scope(actor.tenant_id) as uow:
            user = await self._get(uow, user_id)
            new_role = role or user.role
            require_can_assign(actor, new_role, user.role)
            ensure_not_last_owner(await uow.users.lock_owners(), user.role, new_role)
            updated = await uow.users.update(
                user_id, new_role, normalize_groups(groups) if groups is not None else user.groups
            )
            if new_role is not user.role:   # Keycloak önce: başarısızsa işlem geri alınır, iki taraf ayrışmaz
                slug = (await uow.tenants.get()).slug
                await self._identities.set_role(slug, user.subject, new_role.value)
                permissions = await self._identities.effective_permissions(slug, user.subject)
                await uow.users.set_permissions(user_id, permissions)
                updated = replace(updated, permissions=expand(permissions))
            await uow.audit.append("user.updated", resource=str(user_id), actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "role": new_role.value, "from_role": user.role.value,
                                           "groups": list(updated.groups)})
        return updated

    async def remove(self, actor: Principal, user_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            user = await self._get(uow, user_id)
            require_can_assign(actor, user.role, user.role)
            ensure_not_last_owner(await uow.users.lock_owners(), user.role, None)
            by = await actor_user_id(uow, actor)        # kendini çıkaran da kayıtta kalır: silmeden önce
            await uow.users.delete(user_id)
            # Bağlı sistemlerde kullanıcı adına saklanan belirteçler (connections, ADR-072) olayla, aynı işlemde
            await uow.events.publish(UserRemoved(actor.tenant_id, user.subject, user_id))
            await uow.audit.append("user.removed", resource=str(user_id), actor_type="user", user_id=by,
                                   detail={"by": actor.subject})
            slug = (await uow.tenants.get()).slug
        # Üyelik kalktı (giriş artık reddedilir); hesabın realm'den silinmesi sonra — olmazsa yeniden denenebilir
        try:
            await self._identities.remove(slug, user.subject)
        except AppError:
            log.warning("users.identity_remove_failed", extra={"tenant_id": str(actor.tenant_id)})

    async def _slug(self, actor: Principal) -> str:
        async with self._scope(actor.tenant_id) as uow:
            return (await uow.tenants.get()).slug

    async def _check_invite_limits(self, actor: Principal) -> None:
        """security Y5 (docs/03, docs/11). Toplam sayı yarışa açık bir üst sınırdır; kesinlik gerekmez."""
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            count = len(await uow.users.list())
        max_users, per_day = limits[Limit.USERS_PER_TENANT], limits[Limit.INVITES_PER_DAY]
        if count >= max_users:
            raise AppError("user_limit_reached", 409, f"Kullanıcı sınırı ({max_users}) dolu")
        if not await self._limiter.hit(f"invite:{actor.tenant_id}", per_day, 86400):
            raise AppError("rate_limited", 429, "Günlük davet sınırı doldu")

    @staticmethod
    async def _get(uow, user_id: UUID) -> User:
        user = await uow.users.get(user_id)
        if user is None:       # başka kiracının kullanıcısı da buraya düşer (RLS): 404, 403 değil
            raise AppError("not_found", 404, "Kullanıcı bulunamadı")
        return user
