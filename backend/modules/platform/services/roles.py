"""Kurum rolleri (YT2, ADR-092): Ayarlar › Roller. Rolün kaynağı kurum realm'i (Keycloak); uygulamada rol tablosu
yok. Kurallar `domain/roles.py`'de tek yerde (K4: yetki yükseltme yasağı, sistem rolü kilidi, kendi erişimi), sınırlar
`limits.toml`'dan (K6), silme koruması atama sayısıyla (K8). Her değişiklik denetim kaydına (`role.*`) yazılır;
etkilenen kişilerin izin izdüşümü Keycloak'tan yeniden yazılır.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from uuid import UUID

from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import CATALOG
from hisar_core.resource_access import effective_groups
from modules.platform.contract import User, current_tenant
from modules.platform.domain.access import UserAccess, explain, resource_access
from modules.platform.domain.access_history import AccessCause
from modules.platform.domain.roles import (
    TenantRole,
    check_permissions,
    check_role_text,
    is_custom_role,
    require_can_define,
    require_can_grant_to_user,
    require_can_view,
    require_mutable,
    require_role_capacity,
    role_name,
)
from modules.platform.ports import PlatformScope, PlatformUnit, RealmGroups, RealmRoles
from modules.platform.services.access_projection import AccessProjection
from modules.platform.services.users import actor_user_id

ROLE_NOT_FOUND = "Rol bulunamadı"
USER_NOT_FOUND = "Kullanıcı bulunamadı"


@dataclass(frozen=True)
class PermissionInfo:
    """Katalogdaki izin (Ayarlar › Roller'de modüle göre gruplu seçim). `description` arayüzde çeviri anahtarı."""

    name: str
    module: str
    description: str
    system_roles: tuple[str, ...]


@dataclass(frozen=True)
class RoleAssignments:
    users: tuple[User, ...]
    groups: tuple[str, ...]


class RolesService:
    def __init__(self, scope: PlatformScope, roles: RealmRoles, groups: RealmGroups) -> None:
        self._scope, self._roles, self._groups = scope, roles, groups
        self._projection = AccessProjection(roles, groups)

    async def catalog(self, actor: Principal) -> list[PermissionInfo]:
        require_can_view(actor)
        return [PermissionInfo(p.value, p.value.split(".")[0], info.description, info.roles)
                for p, info in CATALOG.items()]

    async def list(self, actor: Principal) -> list[TenantRole]:
        require_can_view(actor)
        return await self._roles.list_roles(await self._slug(actor))

    async def create(self, actor: Principal, key: str, display_name: str, description: str,
                     permissions: list[str]) -> TenantRole:
        name = role_name(key)
        require_mutable(TenantRole(name))
        display_name, description = check_role_text(display_name, description)
        async with self._scope(actor.tenant_id) as uow:
            limits, slug = await uow.effective_limits(), (await current_tenant(uow.tenants)).slug
            chosen = check_permissions(permissions, limits[Limit.ROLE_PERMISSIONS_MAX])
            require_can_define(actor, chosen)
            custom = [r for r in await self._roles.list_roles(slug) if is_custom_role(r.name)]
            require_role_capacity(len(custom), limits[Limit.TENANT_ROLES_MAX])
            role = TenantRole(name, display_name, description, chosen)
            await self._roles.create_role(slug, role)
            await uow.audit.append("role.created", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "permissions": sorted(chosen)})
        return role

    async def update(self, actor: Principal, key: str, display_name: str, description: str,
                     permissions: list[str]) -> TenantRole:
        display_name, description = check_role_text(display_name, description)
        async with self._scope(actor.tenant_id) as uow:
            limits, slug = await uow.effective_limits(), (await current_tenant(uow.tenants)).slug
            current = await self._get(slug, key)
            require_mutable(current)
            chosen = check_permissions(permissions, limits[Limit.ROLE_PERMISSIONS_MAX])
            added, removed = chosen - current.permissions, current.permissions - chosen
            require_can_define(actor, added | removed)      # K4: taşımadığı izne dokunamaz (koyamaz, alamaz)
            role = TenantRole(current.name, display_name, description, chosen)
            await self._roles.update_role(slug, role)
            if added or removed:
                await self._project_holders(uow, slug, current.name, AccessCause(
                    "role.updated", actor.subject, await actor_user_id(uow, actor), current.name))
            await uow.audit.append("role.updated", resource=current.name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "added": sorted(added), "removed": sorted(removed)})
        return role

    async def delete(self, actor: Principal, key: str, *, force: bool) -> None:
        """K8: kullanılan rol (kişide ya da grupta) yalnızca onayla (`force`) silinir; sayılar hatada döner."""
        async with self._scope(actor.tenant_id) as uow:
            slug = (await current_tenant(uow.tenants)).slug
            current = await self._get(slug, key)
            require_mutable(current)
            require_can_define(actor, current.permissions)
            users, groups = await self._roles.role_holders(slug, current.name)
            if (users or groups) and not force:
                raise AppError("role_in_use", 409, f"Rol {len(users)} kişide ve {len(groups)} grupta kullanılıyor",
                               details=[{"field": "users", "issue": str(len(users))},
                                        {"field": "groups", "issue": str(len(groups))}])
            affected = await self._group_members(slug, groups) | set(users)
            await self._roles.delete_role(slug, current.name)
            await self._projection.write_subjects(uow, slug, affected, AccessCause(
                "role.deleted", actor.subject, await actor_user_id(uow, actor), current.name))
            await uow.audit.append("role.deleted", resource=current.name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "users": len(users), "groups": len(groups)})

    async def assignments(self, actor: Principal, key: str) -> RoleAssignments:
        require_can_view(actor)
        async with self._scope(actor.tenant_id) as uow:
            slug = (await current_tenant(uow.tenants)).slug
            current = await self._get(slug, key)
            subjects, groups = await self._roles.role_holders(slug, current.name)
            members = tuple(u for u in await uow.users.list() if u.subject in set(subjects))
        return RoleAssignments(members, tuple(sorted(groups)))

    async def grant(self, actor: Principal, key: str, user_id: UUID) -> User:
        return await self._change_user_role(actor, key, user_id, self._roles.grant_role, "role.granted")

    async def revoke(self, actor: Principal, key: str, user_id: UUID) -> User:
        return await self._change_user_role(actor, key, user_id, self._roles.revoke_role, "role.revoked")

    async def _change_user_role(self, actor: Principal, key: str, user_id: UUID,
                                apply: Callable[[str, str, str], Awaitable[None]], action: str) -> User:
        async with self._scope(actor.tenant_id) as uow:
            slug, user = (await current_tenant(uow.tenants)).slug, await self._user(uow, user_id)
            role = await self._get(slug, key)
            require_mutable(role)                    # sistem rolü kişiye Kullanıcılar ekranından, tek
            require_can_grant_to_user(actor, user.subject, role.permissions)
            await apply(slug, user.subject, role.name)
            updated = await self._projection.write(uow, slug, user, AccessCause(
                action, actor.subject, await actor_user_id(uow, actor), role.name))
            await uow.audit.append(action, resource=role.name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "user": str(user.id)})
        return updated

    async def access(self, actor: Principal, user_id: UUID) -> UserAccess:
        """Kişinin izinleri ve her iznin kaynağı (doğrudan rol, grup, varsayılan rol); Keycloak'tan, önbelleksiz."""
        require_can_view(actor)
        async with self._scope(actor.tenant_id) as uow:
            slug, user = (await current_tenant(uow.tenants)).slug, await self._user(uow, user_id)
        found = explain(await self._roles.access_sources(slug, user.subject))
        # YT3: grup üzerinden kaynaklar — tabloları sahibi modüller okur (`GroupReferences`, B1)
        groups = effective_groups(found.groups)
        async with self._scope(actor.tenant_id) as uow:
            records = [r for ref in uow.group_references for r in await ref.granted(groups)] if groups else []
        return replace(found, resources=resource_access(found.groups, records))

    async def _get(self, slug: str, key: str) -> TenantRole:
        role = await self._roles.role(slug, role_name(key))
        if role is None:
            raise AppError.shared(Shared.NOT_FOUND, ROLE_NOT_FOUND)
        return role

    @staticmethod
    async def _user(uow: PlatformUnit, user_id: UUID) -> User:
        user = await uow.users.get(user_id)
        if user is None:            # başka kiracının kullanıcısı da buraya düşer (RLS): 404
            raise AppError.shared(Shared.NOT_FOUND, USER_NOT_FOUND)
        return user

    async def _project_holders(self, uow: PlatformUnit, slug: str, name: str, why: AccessCause) -> None:
        users, groups = await self._roles.role_holders(slug, name)
        await self._projection.write_subjects(uow, slug, await self._group_members(slug, groups) | set(users), why)

    async def _group_members(self, slug: str, groups: list[str]) -> set[str]:
        members: set[str] = set()
        for group in groups:
            members |= set(await self._groups.group_members(slug, group))
        return members

    async def _slug(self, actor: Principal) -> str:
        async with self._scope(actor.tenant_id) as uow:
            return (await current_tenant(uow.tenants)).slug
