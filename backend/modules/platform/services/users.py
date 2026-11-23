from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.permissions import Perm, expand
from hisar_core.ratelimit import PER_DAY, RateBucket
from modules.platform.contract import User, UserRemoved, current_tenant, normalize_groups
from modules.platform.domain.access_history import AccessCause
from modules.platform.domain.roles import group_path, require_holds, require_not_self
from modules.platform.domain.users import ensure_not_last_owner, require_can_assign
from modules.platform.ports import PlatformScope, PlatformUnit, RateLimiter, RealmAdmin
from modules.platform.services.access_projection import record_access

log = logging.getLogger("hisar.users")
INVITE_BUCKET = RateBucket("invite", PER_DAY, "invites_per_day")


async def actor_user_id(uow: PlatformUnit, actor: Principal) -> UUID | None:
    """Denetim kaydının `user_id`'si: işlemi yapan kullanıcı (security Y11); kurumda değilse (operatör) None."""
    me = await uow.users.get_by_subject(actor.subject)
    return me.id if me else None

class UsersService:
    """Kiracı üyeleri (ADR-015): üyelik yalnızca davetle. Hesap, sistem rolü ve gruplar kurumun Keycloak realm'inde
    (YT1, YT2 K1, ADR-092; izinlerin kaynağı), üyelik users tablosunda; `users.role`, `users.groups` ve
    `users.permissions` izdüşüm — değişiklik önce Keycloak'a yazılır. Kişi kendi rolünü ve grubunu değiştiremez,
    taşımadığı izinleri veren gruba kimseyi koyamaz (YT2 K4)."""

    def __init__(self, scope: PlatformScope, identities: RealmAdmin, limiter: RateLimiter) -> None:
        self._scope, self._identities, self._limiter = scope, identities, limiter

    async def list(self, actor: Principal) -> list[User]:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.users.list()

    async def invite(self, actor: Principal, email: str, role: Role, groups: list[str]) -> User:
        require_can_assign(actor, role)
        groups_ = normalize_groups(groups)
        email = email.strip().lower()
        limits = await self._check_invite_limits(actor)   # Keycloak'tan ÖNCE: reddedilen davet hesap açmaz
        slug = await self._slug(actor)
        await self._prepare_groups(actor, slug, limits, (), groups_)
        keycloak_id, needs_setup = await self._identities.ensure_user(slug, email, verified=False)
        await self._identities.set_role(slug, keycloak_id, role.value)
        for group in groups_:
            await self._identities.add_member(slug, group, keycloak_id)
        permissions = await self._identities.effective_permissions(slug, keycloak_id)
        try:
            async with self._scope(actor.tenant_id) as uow:
                user = await uow.users.create(keycloak_id, email, role, groups_)
                await record_access(uow, user, groups_, permissions, AccessCause(
                    "user.invited", actor.subject, await actor_user_id(uow, actor)), new=True)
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
            new_groups = normalize_groups(groups) if groups is not None else user.groups
            require_can_assign(actor, new_role, user.role)
            if new_role is not user.role or set(new_groups) != set(user.groups):
                require_not_self(actor, user.subject)
            ensure_not_last_owner(await uow.users.lock_owners(), user.role, new_role)
            slug = (await current_tenant(uow.tenants)).slug
            groups_changed = await self._write_groups(actor, uow, slug, user.subject, new_groups)
            updated = await uow.users.update(user_id, new_role, new_groups)
            if new_role is not user.role:   # Keycloak önce: başarısızsa işlem geri alınır, iki taraf ayrışmaz
                await self._identities.set_role(slug, user.subject, new_role.value)
            if new_role is not user.role or groups_changed:
                permissions = await self._identities.effective_permissions(slug, user.subject)
                await record_access(uow, user, updated.groups, permissions, AccessCause(
                    "user.updated", actor.subject, await actor_user_id(uow, actor)))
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
            slug = (await current_tenant(uow.tenants)).slug
        # Üyelik kalktı (giriş artık reddedilir); hesabın realm'den silinmesi sonra — olmazsa yeniden denenebilir
        try:
            await self._identities.remove(slug, user.subject)
        except AppError:
            log.warning("users.identity_remove_failed", extra={"tenant_id": str(actor.tenant_id)})

    async def _slug(self, actor: Principal) -> str:
        async with self._scope(actor.tenant_id) as uow:
            return (await current_tenant(uow.tenants)).slug

    async def _write_groups(self, actor: Principal, uow: PlatformUnit, slug: str, subject: str,
                            wanted: tuple[str, ...]) -> bool:
        """Kişinin Keycloak gruplarını `wanted`'a eşitler; değişti mi."""
        current = await self._identities.user_groups(slug, subject)
        if set(current) == set(wanted):
            return False
        await self._prepare_groups(actor, slug, await uow.effective_limits(), current, wanted)
        for group in sorted(set(wanted) - set(current)):
            await self._identities.add_member(slug, group, subject)
        for group in sorted(set(current) - set(wanted)):
            await self._identities.remove_member(slug, group, subject)
        return True

    async def _prepare_groups(self, actor: Principal, slug: str, limits: Mapping[Limit, int], current: tuple[str, ...],
                              wanted: tuple[str, ...]) -> None:
        """Eklenen / çıkarılan grupların izinleri kişide olmalı (K4). Realm'de olmayan grup, grup yönetimi izni
        olana açılır (`tenant_groups_max`, `group_depth_max` içinde); olmayana group_not_found."""
        changed = set(wanted) ^ set(current)
        if not changed:
            return
        existing = {g.name for g in await self._identities.list_groups(slug)}
        if missing := sorted(changed - existing):
            if not actor.can(Perm.GROUPS_MANAGE):
                raise AppError("group_not_found", 404, f"Grup bulunamadı: {missing[0]}")
            if len(existing) + len(missing) > limits[Limit.TENANT_GROUPS_MAX]:
                raise AppError("group_limit_reached", 409, f"Grup sınırı ({limits[Limit.TENANT_GROUPS_MAX]}) dolu")
            for group in missing:          # üst grup yoksa Keycloak'ta group_not_found (YT3 K4: ağaç elle kurulur)
                parent, _, leaf = group.rpartition("/")
                await self._identities.create_group(slug, group_path(parent or None, leaf,
                                                                     limits[Limit.GROUP_DEPTH_MAX]))
        permissions: set[str] = set()
        for group in sorted(changed & existing):
            permissions |= await self._identities.group_permissions(slug, group)
        require_holds(actor, permissions)

    async def _check_invite_limits(self, actor: Principal) -> Mapping[Limit, int]:
        """security Y5 (docs/03, docs/11). Toplam sayı yarışa açık bir üst sınırdır; kesinlik gerekmez."""
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            count = len(await uow.users.list())
        max_users, per_day = limits[Limit.USERS_PER_TENANT], limits[Limit.INVITES_PER_DAY]
        if count >= max_users:
            raise AppError("user_limit_reached", 409, f"Kullanıcı sınırı ({max_users}) dolu")
        if not await self._limiter.hit(INVITE_BUCKET.key(actor.tenant_id), per_day, INVITE_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Günlük davet sınırı doldu")
        return limits

    @staticmethod
    async def _get(uow: PlatformUnit, user_id: UUID) -> User:
        user = await uow.users.get(user_id)
        if user is None:       # başka kiracının kullanıcısı da buraya düşer (RLS): 404, 403 değil
            raise AppError("not_found", 404, "Kullanıcı bulunamadı")
        return user
