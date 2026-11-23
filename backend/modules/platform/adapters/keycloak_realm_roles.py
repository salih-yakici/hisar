"""Kurum realm'inin rolleri (YT2, ADR-092): kurum rolü `hisar-portal` istemcisinde bileşik istemci rolü
(`rol:k-<anahtar>`), içeriği katalog izin rolleri; görünen ad rolün özniteliğinde (`display_name`), açıklama Keycloak'ın
kendi rol açıklamasında. Kişiye rol verme / alma ve "neden yetkili" okuması (doğrudan roller, gruplar, Keycloak'ın
çözdüğü etkin roller). Kurallar (YT2 K4) burada değil, servis katmanında; bu sınıf yalnızca Keycloak'ı konuşur.
"""
from __future__ import annotations

from http import HTTPStatus
from typing import Any

from hisar_core.errors import AppError
from hisar_core.permissions import ALL
from modules.platform.adapters.keycloak_realm_users import KEYCLOAK_PAGE, KeycloakRealmUserOps, realm_of
from modules.platform.domain.roles import AccessSources, TenantGroup, TenantRole, is_role

DISPLAY_NAME = "display_name"


def _role(rep: dict[str, Any], permissions: frozenset[str]) -> TenantRole:
    attributes: dict[str, list[str]] = rep.get("attributes") or {}
    shown = attributes.get(DISPLAY_NAME) or [""]
    return TenantRole(rep["name"], shown[0], rep.get("description") or "", permissions)


def _representation(role: TenantRole) -> dict[str, Any]:
    return {"name": role.name, "description": role.description, "composite": True,
            "attributes": {DISPLAY_NAME: [role.display_name]}}


class KeycloakRealmRoleOps(KeycloakRealmUserOps):
    """Rol işlemleri; `_admin` alt sınıftan (portalda `hisar-realm-admin`, operatörde `hisar-provisioner`)."""

    async def _roles_path(self, realm: str) -> str:
        return f"/realms/{realm}/clients/{await self._portal_client(realm)}/roles"

    async def _composites(self, realm: str, roles_path: str, name: str) -> frozenset[str]:
        found = (await self._admin(realm, "GET", f"{roles_path}/{name}/composites")).json()
        return frozenset(r["name"] for r in found) & ALL

    async def list_roles(self, slug: str) -> list[TenantRole]:
        """Sistem ve kurum rolleri (izin rolleri değil), izin içerikleriyle."""
        realm = realm_of(slug)
        path = await self._roles_path(realm)
        listing = (await self._admin(realm, "GET", path, params={"briefRepresentation": "false"})).json()
        return [_role(r, await self._composites(realm, path, r["name"])) for r in listing if is_role(r["name"])]

    async def role(self, slug: str, name: str) -> TenantRole | None:
        if not is_role(name):
            return None
        realm = realm_of(slug)
        path = await self._roles_path(realm)
        found = await self._admin(realm, "GET", f"{path}/{name}", ok=(200, 404))
        if found.status_code == HTTPStatus.NOT_FOUND:
            return None
        return _role(found.json(), await self._composites(realm, path, name))

    async def create_role(self, slug: str, role: TenantRole) -> None:
        realm = realm_of(slug)
        path = await self._roles_path(realm)
        created = await self._admin(realm, "POST", path, ok=(201, 409), json=_representation(role))
        if created.status_code == HTTPStatus.CONFLICT:
            raise AppError("role_exists", 409, "Bu anahtarla bir rol zaten var")
        await self._set_composites(realm, path, role.name, role.permissions)

    async def update_role(self, slug: str, role: TenantRole) -> None:
        realm = realm_of(slug)
        path = await self._roles_path(realm)
        await self._admin(realm, "PUT", f"{path}/{role.name}", json=_representation(role))
        await self._set_composites(realm, path, role.name, role.permissions)

    async def _set_composites(self, realm: str, roles_path: str, name: str, permissions: frozenset[str]) -> None:
        available = {r["name"]: r for r in (await self._admin(realm, "GET", roles_path)).json()}
        composites = f"{roles_path}/{name}/composites"
        have = {r["name"]: r for r in (await self._admin(realm, "GET", composites)).json()}
        add = [available[p] for p in sorted(permissions) if p not in have and p in available]
        drop = [rep for n, rep in have.items() if n not in permissions]
        if add:
            await self._admin(realm, "POST", composites, json=add)
        if drop:
            await self._admin(realm, "DELETE", composites, json=drop)

    async def delete_role(self, slug: str, name: str) -> None:
        realm = realm_of(slug)
        await self._admin(realm, "DELETE", f"{await self._roles_path(realm)}/{name}", ok=(204, 404))

    async def role_holders(self, slug: str, name: str) -> tuple[list[str], list[str]]:
        """Rolü doğrudan taşıyan kişiler (`sub`) ve gruplar (ad): silmeden önce atama sayısı (K8)."""
        realm = realm_of(slug)
        path = f"{await self._roles_path(realm)}/{name}"
        users = await self._pages(realm, f"{path}/users")
        groups = await self._pages(realm, f"{path}/groups")
        return [u["id"] for u in users], [g["name"] for g in groups]

    async def _pages(self, realm: str, path: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        first = 0
        while True:
            page: list[dict[str, Any]] = (await self._admin(realm, "GET", path, params={
                "first": first, "max": KEYCLOAK_PAGE, "briefRepresentation": "true"})).json()
            out += page
            if len(page) < KEYCLOAK_PAGE:
                return out
            first += KEYCLOAK_PAGE

    async def user_roles(self, slug: str, subject: str) -> frozenset[str]:
        """Kişiye doğrudan verilmiş bileşik roller (sistem ve kurum)."""
        realm = realm_of(slug)
        return frozenset(r["name"] for r in await self._user_mappings(realm, subject) if is_role(r["name"]))

    async def _user_mappings(self, realm: str, subject: str) -> list[dict[str, Any]]:
        cid = await self._portal_client(realm)
        path = f"/realms/{realm}/users/{subject}/role-mappings/clients/{cid}"
        mappings: list[dict[str, Any]] = (await self._admin(realm, "GET", path)).json()
        return mappings

    async def grant_role(self, slug: str, subject: str, name: str) -> None:
        await self._add_roles(realm_of(slug), subject, (name,))

    async def revoke_role(self, slug: str, subject: str, name: str) -> None:
        realm = realm_of(slug)
        drop = [r for r in await self._user_mappings(realm, subject) if r["name"] == name]
        if drop:
            cid = await self._portal_client(realm)
            await self._admin(realm, "DELETE", f"/realms/{realm}/users/{subject}/role-mappings/clients/{cid}",
                              json=drop)

    async def access_sources(self, slug: str, subject: str) -> AccessSources:
        """"Neden yetkili" (YT2 §4): doğrudan roller, gruplar ve gruplarının rolleri, Keycloak'ın çözdüğü etkin roller
        (varsayılan rol dahil) ve her bileşik rolün izinleri. Önbelleksiz (yönetici ekranı, sık değil)."""
        realm = realm_of(slug)
        cid = await self._portal_client(realm)
        direct: tuple[str, ...] = tuple(sorted(r["name"] for r in await self._user_mappings(realm, subject)))
        groups: list[TenantGroup] = []
        for group in (await self._admin(realm, "GET", f"/realms/{realm}/users/{subject}/groups",
                                        params={"briefRepresentation": "true"})).json():
            mapped = (await self._admin(realm, "GET",
                                        f"/realms/{realm}/groups/{group['id']}/role-mappings/clients/{cid}")).json()
            groups.append(TenantGroup(group["name"], tuple(sorted(r["name"] for r in mapped))))
        effective: frozenset[str] = frozenset(r["name"] for r in (await self._admin(
            realm, "GET", f"/realms/{realm}/users/{subject}/role-mappings/clients/{cid}/composite")).json())
        named = {n for n in (*direct, *(r for g in groups for r in g.roles), *effective) if is_role(n)}
        path = f"/realms/{realm}/clients/{cid}/roles"
        return AccessSources(direct, tuple(groups), effective,
                             {n: await self._composites(realm, path, n) for n in sorted(named)})
