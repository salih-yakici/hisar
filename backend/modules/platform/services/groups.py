"""Kurum grupları (YT2 K1, ADR-092): Ayarlar › Gruplar. Grupların kaynağı kurum realm'i (Keycloak); `users.groups`
izdüşümdür. Gruba üye ve kurum rolü verilir; kurallar `domain/roles.py`'de (K4: grubun izinlerini taşımayan grubu
kimseye veremez / alamaz, kendi üyeliğini ve üyesi olduğu grubun rollerini değiştiremez), sınır `tenant_groups_max`
(K6). Silme (K8): asistan ya da koleksiyon erişim listesinde adı geçen grup silinmez (önce listeden çıkarılır; listeler
studio ve knowledge'da — sözleşmeyle okunur), kullanılan grup yalnızca onayla; SSO eşlemesi grupla birlikte kalkar.
SSO grup eşlemesi (K7): kurum sağlayıcısının grup talebindeki değer → bu grup, Keycloak'ın IdP eşleyicisiyle (girişte
Keycloak uygular); yalnızca canlı SSO'da, K4 gereği grubun izinlerini taşıyan yazar. Denetim kaydı `group.*`.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import User, normalize_groups
from modules.platform.domain.roles import (
    TenantGroup,
    require_can_change_group,
    require_mutable,
    require_not_member,
    require_within,
    role_name,
)
from modules.platform.domain.sso import GroupSso, SsoLink, clean_group_values
from modules.platform.ports import PlatformScope, PlatformUnit, RealmGroups, RealmRoles
from modules.platform.services.access_projection import AccessProjection
from modules.platform.services.users import actor_user_id

GROUP_NOT_FOUND = ("group_not_found", 404, "Grup bulunamadı")


class GroupsService:
    def __init__(self, scope: PlatformScope, roles: RealmRoles, groups: RealmGroups) -> None:
        self._scope, self._roles, self._groups = scope, roles, groups
        self._projection = AccessProjection(roles, groups)

    async def list(self, actor: Principal) -> list[TenantGroup]:
        actor.require(Perm.USERS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            slug = (await uow.tenants.get()).slug
        return await self._groups.list_groups(slug)

    async def create(self, actor: Principal, name: str) -> TenantGroup:
        require_can_change_group(actor, ())
        (name,) = normalize_groups([name])
        async with self._scope(actor.tenant_id) as uow:
            slug, limits = (await uow.tenants.get()).slug, await uow.effective_limits()
            require_within(len(await self._groups.list_groups(slug)), limits[Limit.TENANT_GROUPS_MAX],
                           "group_limit_reached", "Grup")
            await self._groups.create_group(slug, name)
            await uow.audit.append("group.created", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor), detail={"by": actor.subject})
        return TenantGroup(name)

    async def delete(self, actor: Principal, name: str, force: bool) -> None:
        async with self._scope(actor.tenant_id) as uow:
            slug = (await uow.tenants.get()).slug
            group = await self._get(slug, name)
            members = await self._groups.group_members(slug, name)
            require_can_change_group(actor, await self._groups.group_permissions(slug, name))
            require_not_member(actor, members)
            await self._refuse_if_in_acl(uow, name)
            if (members or group.roles) and not force:
                raise AppError("group_in_use", 409,
                               f"Grupta {len(members)} kişi ve {len(group.roles)} rol var",
                               details=[{"field": "members", "issue": str(len(members))},
                                        {"field": "roles", "issue": str(len(group.roles))}])
            # Eşleyici grup yoluyla bağlı: aynı adla açılacak yeni grup eski SSO eşlemesini devralmasın
            await self._groups.set_group_sso_values(slug, name, None, ())
            await self._groups.delete_group(slug, name)
            await self._projection.write_subjects(uow, slug, members)
            await uow.audit.append("group.deleted", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "members": len(members), "roles": list(group.roles)})

    async def members(self, actor: Principal, name: str) -> list[User]:
        actor.require(Perm.USERS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            slug = (await uow.tenants.get()).slug
            subjects = set(await self._groups.group_members(slug, name))
            return [u for u in await uow.users.list() if u.subject in subjects]

    async def add_member(self, actor: Principal, name: str, user_id: UUID) -> User:
        return await self._change_member(actor, name, user_id, self._groups.add_member, "group.member_added")

    async def remove_member(self, actor: Principal, name: str, user_id: UUID) -> User:
        return await self._change_member(actor, name, user_id, self._groups.remove_member, "group.member_removed")

    async def _change_member(self, actor: Principal, name: str, user_id: UUID,
                             apply: Callable[[str, str, str], Awaitable[None]], action: str) -> User:
        async with self._scope(actor.tenant_id) as uow:
            slug, user = (await uow.tenants.get()).slug, await self._user(uow, user_id)
            await self._get(slug, name)
            require_can_change_group(actor, await self._groups.group_permissions(slug, name), user.subject)
            await apply(slug, name, user.subject)
            updated = await self._projection.write(uow, slug, user)
            await uow.audit.append(action, resource=name, actor_type="user", user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "user": str(user.id)})
        return updated

    async def set_roles(self, actor: Principal, name: str, keys: list[str]) -> TenantGroup:
        """Grubun kurum rolleri tam olarak `keys` olur. K4: eklenen ve çıkarılan rollerin izinleri kişide olmalı;
        üyesi olduğu grubun rollerini değiştiremez (kendi yetkisini değiştirmiş olur)."""
        wanted = tuple(sorted({role_name(k) for k in keys}))
        async with self._scope(actor.tenant_id) as uow:
            slug = (await uow.tenants.get()).slug
            group = await self._get(slug, name)
            changed = set(wanted) ^ set(group.roles)
            permissions: set[str] = set()
            for role_ in changed:
                found = await self._roles.role(slug, role_)
                if found is None:
                    raise AppError("not_found", 404, "Rol bulunamadı")
                require_mutable(found)              # sistem rolü gruba verilmez (kişi başına tek, Kullanıcılar)
                permissions |= found.permissions
            members = await self._groups.group_members(slug, name)
            require_can_change_group(actor, permissions)
            require_not_member(actor, members)
            await self._groups.set_group_roles(slug, name, wanted)
            if changed:
                await self._projection.write_subjects(uow, slug, members)
            await uow.audit.append("group.roles_set", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "added": sorted(set(wanted) - set(group.roles)),
                                           "removed": sorted(set(group.roles) - set(wanted))})
        return TenantGroup(name, wanted)

    async def sso(self, actor: Principal, name: str) -> GroupSso:
        actor.require(Perm.SSO_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            slug, link = await self._sso_link(uow)
            limit = (await uow.effective_limits())[Limit.GROUP_SSO_VALUES_MAX]
            await self._get(slug, name)
        values = await self._groups.group_sso_values(slug, name) if link else ()
        return GroupSso(link is not None, link.claim if link else None, values, limit)

    async def set_sso(self, actor: Principal, name: str, values: list[str]) -> GroupSso:
        """Grubun SSO eşlemesi tam olarak `values` olur; kişinin bir sonraki SSO girişinde uygulanır. K4: eşleme
        gruba üye vermektir — grubun izinlerini taşımayan yazamaz."""
        actor.require(Perm.SSO_GROUPS)
        async with self._scope(actor.tenant_id) as uow:
            limit = (await uow.effective_limits())[Limit.GROUP_SSO_VALUES_MAX]
            cleaned = clean_group_values(values, limit)
            slug, link = await self._sso_link(uow)
            await self._get(slug, name)
            require_can_change_group(actor, await self._groups.group_permissions(slug, name))
            if link is None:
                raise AppError("sso_not_live", 409, "Kurumun etkin SSO bağlantısı yok")
            before = set(await self._groups.group_sso_values(slug, name))
            await self._groups.set_group_sso_values(slug, name, link, cleaned)
            await uow.audit.append("group.sso_set", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "added": len(set(cleaned) - before),
                                           "removed": len(before - set(cleaned))})
        return GroupSso(True, link.claim, cleaned, limit)

    async def _sso_link(self, uow: PlatformUnit) -> tuple[str, SsoLink | None]:
        """Kurumun kısa adı ve canlı SSO bağlantısı (uygulamada canlı ve Keycloak'ta kurulu)."""
        slug, cfg = (await uow.tenants.get()).slug, await uow.sso.get()
        return slug, (await self._groups.sso_link(slug) if cfg is not None and cfg.live else None)

    async def _get(self, slug: str, name: str) -> TenantGroup:
        group = await self._groups.group(slug, name)
        if group is None:
            raise AppError(*GROUP_NOT_FOUND)
        return group

    @staticmethod
    async def _user(uow: PlatformUnit, user_id: UUID) -> User:
        user = await uow.users.get(user_id)
        if user is None:            # başka kiracının kullanıcısı da buraya düşer (RLS): 404
            raise AppError("not_found", 404, "Kullanıcı bulunamadı")
        return user

    @staticmethod
    async def _refuse_if_in_acl(uow: PlatformUnit, name: str) -> None:
        """K8: erişim listeleri grup adıyla çalışır (YT3'e kadar); silinen grubun adı listede kalırsa aynı adla açılan
        yeni grup eski erişimi devralırdı."""
        assistants = sum(1 for a in await uow.assistants.list() if name in a.allowed_groups)
        collections = sum(1 for c in await uow.collections.list() if name in c.allowed_groups)
        if assistants or collections:
            raise AppError("group_in_acl", 409,
                           f"Grup {assistants} asistanın ve {collections} koleksiyonun erişim listesinde",
                           details=[{"field": "assistants", "issue": str(assistants)},
                                    {"field": "collections", "issue": str(collections)}])
