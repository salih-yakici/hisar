"""Kurum realm'inin grupları (YT2 K1, ADR-092): grupların kaynağı Keycloak realm grupları (üst düzey, ad realm'de
tekil). Grup aç / sil, üyelik, gruba kurum rolü, grubun etkin izinleri, SSO grup eşlemesi (K7: kurum sağlayıcısının
Keycloak IdP eşleyicileri, biçim `domain/sso.py`). `users.groups` bunun izdüşümüdür (servis ve giriş yazar); kurallar
(YT2 K4) servis katmanında.
"""
from __future__ import annotations

from hisar_core.errors import AppError
from hisar_core.permissions import ALL
from modules.platform.adapters.keycloak_realm_users import PORTAL_CLIENT, RealmUserOps, realm_of
from modules.platform.domain.roles import TenantGroup, is_role
from modules.platform.domain.sso import (
    SsoLink,
    group_mappers,
    group_rules,
    idp_alias,
    is_group_mapper,
    mapper_group,
    sso_link,
)

PAGE = 200
GROUP_NOT_FOUND = ("group_not_found", 404, "Grup bulunamadı")


class RealmGroupOps(RealmUserOps):
    """Grup işlemleri; `_admin` alt sınıftan (portalda `hisar-realm-admin`, operatörde `hisar-provisioner`)."""

    async def _find_group(self, realm: str, name: str) -> dict | None:
        found = (await self._admin(realm, "GET", f"/realms/{realm}/groups", params={
            "search": name, "exact": "true", "briefRepresentation": "false"})).json()
        return next((g for g in found if g["name"] == name), None)

    async def _group_id(self, realm: str, name: str) -> str:
        group = await self._find_group(realm, name)
        if group is None:
            raise AppError(*GROUP_NOT_FOUND)
        return group["id"]

    async def list_groups(self, slug: str) -> list[TenantGroup]:
        realm, out, first = realm_of(slug), [], 0
        while True:
            page = (await self._admin(realm, "GET", f"/realms/{realm}/groups", params={
                "first": first, "max": PAGE, "briefRepresentation": "false"})).json()
            out += [_group(g) for g in page]
            if len(page) < PAGE:
                return sorted(out, key=lambda g: g.name)
            first += PAGE

    async def group(self, slug: str, name: str) -> TenantGroup | None:
        found = await self._find_group(realm_of(slug), name)
        return _group(found) if found else None

    async def create_group(self, slug: str, name: str) -> None:
        realm = realm_of(slug)
        created = await self._admin(realm, "POST", f"/realms/{realm}/groups", ok=(201, 409), json={"name": name})
        if created.status_code == 409:
            raise AppError("group_exists", 409, "Bu adla bir grup zaten var")

    async def delete_group(self, slug: str, name: str) -> None:
        realm = realm_of(slug)
        group = await self._find_group(realm, name)
        if group is not None:
            await self._admin(realm, "DELETE", f"/realms/{realm}/groups/{group['id']}", ok=(204, 404))

    async def group_members(self, slug: str, name: str) -> list[str]:
        """Üyelerin `sub`'ları."""
        realm, out, first = realm_of(slug), [], 0
        gid = await self._group_id(realm, name)
        while True:
            page = (await self._admin(realm, "GET", f"/realms/{realm}/groups/{gid}/members", params={
                "first": first, "max": PAGE, "briefRepresentation": "true"})).json()
            out += [u["id"] for u in page]
            if len(page) < PAGE:
                return out
            first += PAGE

    async def add_member(self, slug: str, name: str, subject: str) -> None:
        realm = realm_of(slug)
        gid = await self._group_id(realm, name)
        await self._admin(realm, "PUT", f"/realms/{realm}/users/{subject}/groups/{gid}")

    async def remove_member(self, slug: str, name: str, subject: str) -> None:
        realm = realm_of(slug)
        gid = await self._group_id(realm, name)
        await self._admin(realm, "DELETE", f"/realms/{realm}/users/{subject}/groups/{gid}", ok=(204, 404))

    async def user_groups(self, slug: str, subject: str) -> tuple[str, ...]:
        realm = realm_of(slug)
        found = (await self._admin(realm, "GET", f"/realms/{realm}/users/{subject}/groups",
                                   params={"briefRepresentation": "true"})).json()
        return tuple(sorted(g["name"] for g in found))

    async def set_group_roles(self, slug: str, name: str, roles: tuple[str, ...]) -> None:
        """Grubun bileşik rolleri tam olarak `roles` olur; grubun başka istemci rollerine dokunulmaz."""
        realm = realm_of(slug)
        gid, cid = await self._group_id(realm, name), await self._portal_client(realm)
        path = f"/realms/{realm}/groups/{gid}/role-mappings/clients/{cid}"
        have = {r["name"]: r for r in (await self._admin(realm, "GET", path)).json() if is_role(r["name"])}
        listing = (await self._admin(realm, "GET", f"/realms/{realm}/clients/{cid}/roles")).json()
        available = {r["name"]: r for r in listing}
        add = [available[n] for n in roles if n not in have and n in available]
        drop = [rep for n, rep in have.items() if n not in roles]
        if add:
            await self._admin(realm, "POST", path, json=add)
        if drop:
            await self._admin(realm, "DELETE", path, json=drop)

    async def group_permissions(self, slug: str, name: str) -> frozenset[str]:
        """Grubun etkin izinleri (rollerinin içeriği; Keycloak çözer)."""
        realm = realm_of(slug)
        gid, cid = await self._group_id(realm, name), await self._portal_client(realm)
        found = (await self._admin(realm, "GET",
                                   f"/realms/{realm}/groups/{gid}/role-mappings/clients/{cid}/composite")).json()
        return frozenset(r["name"] for r in found) & ALL

    # --- SSO grup eşlemesi (K7) -------------------------------------------------------------------------------
    def _idp_path(self, slug: str) -> str:
        return f"/realms/{realm_of(slug)}/identity-provider/instances/{idp_alias(slug)}"

    async def sso_link(self, slug: str) -> SsoLink | None:
        """Kurum sağlayıcısı Keycloak'ta değilse ya da onaylı grup talebi kaydı yoksa None."""
        r = await self._admin(realm_of(slug), "GET", self._idp_path(slug), ok=(200, 404))
        return sso_link(r.json()) if r.status_code == 200 else None

    async def _idp_mappers(self, slug: str) -> list[dict] | None:
        r = await self._admin(realm_of(slug), "GET", f"{self._idp_path(slug)}/mappers", ok=(200, 404))
        return r.json() if r.status_code == 200 else None

    async def group_sso_values(self, slug: str, name: str) -> tuple[str, ...]:
        return group_rules(await self._idp_mappers(slug) or []).get(name, ())

    async def set_group_sso_values(self, slug: str, name: str, link: SsoLink | None,
                                   values: tuple[str, ...]) -> None:
        """Grubun eşleyicileri tam olarak `values` olur; başka grupların ve sağlayıcının kendi eşleyicilerine
        dokunulmaz. Sağlayıcı yoksa yalnızca boşaltma (grup silinirken) sessizce geçer."""
        mappers = await self._idp_mappers(slug)
        if values and (mappers is None or link is None):
            raise AppError("sso_not_live", 409, "Kurumun etkin SSO bağlantısı yok")
        if mappers is None:
            return
        realm, path = realm_of(slug), f"{self._idp_path(slug)}/mappers"
        for m in mappers:
            if is_group_mapper(m) and mapper_group(m) == name:
                await self._admin(realm, "DELETE", f"{path}/{m['id']}", ok=(204, 404))
        for m in group_mappers(idp_alias(slug), link, {name: values}) if link and values else ():
            await self._admin(realm, "POST", path, json=m)


def _group(rep: dict) -> TenantGroup:
    roles = (rep.get("clientRoles") or {}).get(PORTAL_CLIENT) or []
    return TenantGroup(rep["name"], tuple(sorted(r for r in roles if is_role(r))))
