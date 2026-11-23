"""Kurum grupları (YT2 K1, ADR-092): Ayarlar › Gruplar. Grupların kaynağı kurum realm'i (Keycloak); `users.groups`
izdüşümdür. Gruba üye ve kurum rolü verilir; kurallar `domain/roles.py`'de (K4: grubun izinlerini taşımayan grubu
kimseye veremez / alamaz, kendi üyeliğini ve üyesi olduğu grubun rollerini değiştiremez), sınır `tenant_groups_max`
(K6). Grup ağacı (YT3 K4): ad yol, alt grup üst grubun altında açılır (derinlik `group_depth_max`); yeniden
adlandırma / taşıma yok. Silme alt gruplarla birlikte (YT3; YT2 K8'in yerine): kişi, rol ve kaynak kullanımı
(`RESOURCES`, sahip modüllerin `GroupReferences`'ı) sayılır, kullanılan grup yalnızca onayla; kayıtlardaki yollar aynı
işlemde önekle temizlenir; kullanır listesi yalnızca bu ağaçtan oluşan kaynak varsa (temizlik onu herkese açardı)
silinmez. SSO eşlemesi grupla birlikte kalkar.
SSO grup eşlemesi (K7, YT3 K5): kural listesi — kural koşulları (öznitelik + değer, `*` joker) VE, kurallar VEYA;
kural başına bir Keycloak IdP eşleyicisi (girişte Keycloak uygular); YT2'nin değer listesi onaylı grup talebinde tek
koşullu kurallardır. Yalnızca canlı SSO'da, K4 gereği grubun izinlerini taşıyan yazar. Denetim kaydı `group.*`.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import User, current_tenant, normalize_groups
from modules.platform.domain.access_history import AccessCause
from modules.platform.domain.roles import (
    GROUP_NOT_FOUND,
    TenantGroup,
    group_path,
    in_tree,
    require_can_change_group,
    require_group_capacity,
    require_mutable,
    require_not_member,
    role_name,
)
from modules.platform.domain.sso_groups import (
    GroupSso,
    SsoLink,
    SsoRule,
    clean_group_values,
    clean_rules,
    is_value_rule,
)
from modules.platform.ports import PlatformScope, PlatformUnit, RealmGroups, RealmRoles
from modules.platform.services.access_projection import AccessProjection
from modules.platform.services.users import actor_user_id


class GroupsService:
    def __init__(self, scope: PlatformScope, roles: RealmRoles, groups: RealmGroups) -> None:
        self._scope, self._roles, self._groups = scope, roles, groups
        self._projection = AccessProjection(roles, groups)

    async def list(self, actor: Principal) -> list[TenantGroup]:
        actor.require(Perm.USERS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            slug = (await current_tenant(uow.tenants)).slug
        return await self._groups.list_groups(slug)

    async def create(self, actor: Principal, name: str, parent: str | None = None) -> TenantGroup:
        """Kök grup ya da `parent`'ın alt grubu (YT3 K4); ad tek segment, yol en çok `group_depth_max` düzey. Alt grup
        açmak üst grubun rollerini yeni gruba indirir ama üye vermez: üye eklerken K4 o izinleri ister."""
        require_can_change_group(actor, ())
        async with self._scope(actor.tenant_id) as uow:
            slug, limits = (await current_tenant(uow.tenants)).slug, await uow.effective_limits()
            (path,) = normalize_groups([group_path(parent, name, limits[Limit.GROUP_DEPTH_MAX])])
            require_group_capacity(len(await self._groups.list_groups(slug)), limits[Limit.TENANT_GROUPS_MAX])
            await self._groups.create_group(slug, path)
            await uow.audit.append("group.created", resource=path, actor_type="user",
                                   user_id=await actor_user_id(uow, actor), detail={"by": actor.subject})
        return TenantGroup(path)

    async def delete(self, actor: Principal, name: str, *, force: bool) -> None:
        """Grup alt gruplarıyla birlikte gider (Keycloak). K4: ağaçtaki bütün grupların izinleri kişide olmalı, kişi
        ağaçtaki bir grubun üyesiyse silemez."""
        async with self._scope(actor.tenant_id) as uow:
            slug = (await current_tenant(uow.tenants)).slug
            tree = [g for g in await self._groups.list_groups(slug) if in_tree(g.name, name)]
            if not tree:
                raise AppError(*GROUP_NOT_FOUND)
            members = await self._tree_members(slug, tree)
            permissions: set[str] = set()
            for g in tree:
                permissions |= await self._groups.group_permissions(slug, g.name)
            require_can_change_group(actor, permissions)
            require_not_member(actor, members)
            await self._refuse_sole_use(uow, name)
            roles = sorted({r for g in tree for r in g.roles})
            used = {ref.kind: await ref.count(name) for ref in uow.group_references}
            if (members or roles or len(tree) > 1 or any(used.values())) and not force:
                raise AppError("group_in_use", 409,
                               f"Grupta {len(members)} kişi, {len(roles)} rol ve {len(tree) - 1} alt grup var",
                               details=[{"field": "members", "issue": str(len(members))},
                                        {"field": "roles", "issue": str(len(roles))},
                                        {"field": "subgroups", "issue": str(len(tree) - 1)},
                                        *({"field": f"{kind}s", "issue": str(n)} for kind, n in used.items())])
            for ref in uow.group_references:      # aynı işlemde: Keycloak silmesi başarısızsa geri alınır
                await ref.remove(name)
            # Eşleyici grup yoluyla bağlı: aynı yolla açılacak yeni grup eski SSO eşlemesini devralmasın
            for g in tree:
                await self._groups.set_group_sso_rules(slug, g.name, None, ())
            await self._groups.delete_group(slug, name)
            await self._projection.write_subjects(uow, slug, members, AccessCause(
                "group.deleted", actor.subject, await actor_user_id(uow, actor), name))
            await uow.audit.append("group.deleted", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "members": len(members), "roles": roles,
                                           "subgroups": [g.name for g in tree if g.name != name], "resources": used})

    async def members(self, actor: Principal, name: str) -> list[User]:
        actor.require(Perm.USERS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            slug = (await current_tenant(uow.tenants)).slug
            subjects = set(await self._groups.group_members(slug, name))
            return [u for u in await uow.users.list() if u.subject in subjects]

    async def add_member(self, actor: Principal, name: str, user_id: UUID) -> User:
        return await self._change_member(actor, name, user_id, self._groups.add_member, "group.member_added")

    async def remove_member(self, actor: Principal, name: str, user_id: UUID) -> User:
        return await self._change_member(actor, name, user_id, self._groups.remove_member, "group.member_removed")

    async def _change_member(self, actor: Principal, name: str, user_id: UUID,
                             apply: Callable[[str, str, str], Awaitable[None]], action: str) -> User:
        async with self._scope(actor.tenant_id) as uow:
            slug, user = (await current_tenant(uow.tenants)).slug, await self._user(uow, user_id)
            await self._get(slug, name)
            require_can_change_group(actor, await self._groups.group_permissions(slug, name), user.subject)
            await apply(slug, name, user.subject)
            updated = await self._projection.write(uow, slug, user, AccessCause(
                action, actor.subject, await actor_user_id(uow, actor), name))
            await uow.audit.append(action, resource=name, actor_type="user", user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "user": str(user.id)})
        return updated

    async def set_roles(self, actor: Principal, name: str, keys: list[str]) -> TenantGroup:
        """Grubun kurum rolleri tam olarak `keys` olur. K4: eklenen ve çıkarılan rollerin izinleri kişide olmalı;
        üyesi olduğu grubun rollerini değiştiremez (kendi yetkisini değiştirmiş olur)."""
        wanted = tuple(sorted({role_name(k) for k in keys}))
        async with self._scope(actor.tenant_id) as uow:
            slug = (await current_tenant(uow.tenants)).slug
            group = await self._get(slug, name)
            changed = set(wanted) ^ set(group.roles)
            permissions: set[str] = set()
            for role_ in changed:
                found = await self._roles.role(slug, role_)
                if found is None:
                    raise AppError("not_found", 404, "Rol bulunamadı")
                require_mutable(found)              # sistem rolü gruba verilmez (kişi başına tek, Kullanıcılar)
                permissions |= found.permissions
            # Üst grubun rolü alt gruplara da iner (Keycloak): etkilenen kişiler ağacın bütün üyeleri
            tree = [g for g in await self._groups.list_groups(slug) if in_tree(g.name, name)]
            members = await self._tree_members(slug, tree)
            require_can_change_group(actor, permissions)
            require_not_member(actor, members)
            await self._groups.set_group_roles(slug, name, wanted)
            if changed:
                await self._projection.write_subjects(uow, slug, members, AccessCause(
                    "group.roles_set", actor.subject, await actor_user_id(uow, actor), name))
            await uow.audit.append("group.roles_set", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "added": sorted(set(wanted) - set(group.roles)),
                                           "removed": sorted(set(group.roles) - set(wanted))})
        return TenantGroup(name, wanted)

    async def sso(self, actor: Principal, name: str) -> GroupSso:
        actor.require(Perm.SSO_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            slug, link = await self._sso_link(uow)
            limits = await uow.effective_limits()
            await self._get(slug, name)
        rules = await self._groups.group_sso_rules(slug, name) if link else ()
        return _group_sso(link, rules, limits)

    async def set_sso(self, actor: Principal, name: str, rules: list[list[tuple[str, str]]] | None = None,
                      values: list[str] | None = None) -> GroupSso:
        """Grubun SSO eşlemesi; kişinin bir sonraki SSO girişinde uygulanır. `rules` verilirse eşleme tam olarak
        budur; `values` (YT2) yalnızca onaylı grup talebindeki tek koşullu kuralları değiştirir, öznitelik
        kurallarına dokunmaz. K4: eşleme gruba üye vermektir — grubun izinlerini taşımayan yazamaz."""
        actor.require(Perm.SSO_GROUPS)
        if (rules is None) == (values is None):
            raise AppError("validation_error", 422, "SSO eşlemesi için `rules` ya da `values`'tan biri gerekli")
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            slug, link = await self._sso_link(uow)
            await self._get(slug, name)
            require_can_change_group(actor, await self._groups.group_permissions(slug, name))
            if link is None:
                raise AppError("sso_not_live", 409, "Kurumun etkin SSO bağlantısı yok")
            before = await self._groups.group_sso_rules(slug, name)
            if values is not None:
                kept = [[(c.claim, c.value) for c in r] for r in before if not is_value_rule(r, link.claim)]
                cleaned_values = clean_group_values(values, limits[Limit.GROUP_SSO_VALUES_MAX])
                rules = kept + [[(link.claim, v)] for v in cleaned_values]
            cleaned = clean_rules(rules or [], limits[Limit.GROUP_SSO_VALUES_MAX], limits[Limit.GROUP_SSO_RULES_MAX])
            await self._groups.set_group_sso_rules(slug, name, link, cleaned)
            await uow.audit.append("group.sso_set", resource=name, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "added": len(set(cleaned) - set(before)),
                                           "removed": len(set(before) - set(cleaned))})
        return _group_sso(link, cleaned, limits)

    async def _sso_link(self, uow: PlatformUnit) -> tuple[str, SsoLink | None]:
        """Kurumun kısa adı ve canlı SSO bağlantısı (uygulamada canlı ve Keycloak'ta kurulu)."""
        slug, cfg = (await current_tenant(uow.tenants)).slug, await uow.sso.get()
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

    async def _tree_members(self, slug: str, tree: list[TenantGroup]) -> list[str]:
        """Ağacın (grup + alt grupları) doğrudan üyelerinin birleşimi."""
        out: set[str] = set()
        for g in tree:
            out.update(await self._groups.group_members(slug, g.name))
        return sorted(out)

    @staticmethod
    async def _refuse_sole_use(uow: PlatformUnit, name: str) -> None:
        """Kullanır listesi yalnızca bu ağacın gruplarından oluşan kaynak: temizlik listeyi boşaltır, boş liste
        kurumdaki herkes demektir — silme erişimi genişletmesin; önce kaynağın erişimi değiştirilir (onayla da
        geçmez)."""
        sole = {ref.kind: await ref.sole_use(name) for ref in uow.group_references}
        if any(sole.values()):
            raise AppError("group_sole_access", 409,
                           "Grup bazı kaynakların tek erişim grubu; silinirse kaynak herkese açılır",
                           details=[{"field": f"{kind}s", "issue": str(n)} for kind, n in sole.items()])


def _group_sso(link: SsoLink | None, rules: tuple[SsoRule, ...], limits: Mapping[Limit, int]) -> GroupSso:
    claim = link.claim if link else None
    values = tuple(sorted(r[0].value for r in rules if claim and is_value_rule(r, claim)))
    return GroupSso(link is not None, claim, values, limits[Limit.GROUP_SSO_VALUES_MAX], rules,
                    limits[Limit.GROUP_SSO_RULES_MAX])
