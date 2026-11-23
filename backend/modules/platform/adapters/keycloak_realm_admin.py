"""Portalın kurum realm'i yönetim kimliği (YT1, ADR-092): `hisar-realm-admin` servis hesabı, yalnızca kurumun kendi
realm'inde; kullanıcı, sistem rolü (`KeycloakRealmUserOps`), kurum rolü (`KeycloakRealmRoleOps`) ve grup
(`KeycloakRealmGroupOps`) işlemleri tek istemciyle (YT2). İstemci kimliği kasada imzalı JWT (private_key_jwt,
`portal-client` anahtarı); saklanan sır yok.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from modules.platform.adapters.keycloak_admin import ADMIN_OK, KeycloakAdmin
from modules.platform.adapters.keycloak_realm_groups import KeycloakRealmGroupOps
from modules.platform.adapters.keycloak_realm_roles import KeycloakRealmRoleOps


class KeycloakRealmUsers(KeycloakRealmRoleOps, KeycloakRealmGroupOps):
    """IdentityUsers, RealmRoles, RealmGroups — portal, kurum realm'inin `hisar-realm-admin` servis hesabı (realm
    başına belirteç önbelleği)."""

    CLIENT = "hisar-realm-admin"

    def __init__(self, client: httpx.AsyncClient, *, internal_url: str, public_url: str, portal_url: str,
                 sign_assertion: Callable[[dict[str, Any]], Awaitable[str]] | None) -> None:
        self._portal = portal_url.rstrip("/")
        self._admin_api = KeycloakAdmin(client, internal_url=internal_url, public_url=public_url, client_id=self.CLIENT,
                                        sign_assertion=sign_assertion)

    async def _admin(self, realm: str, method: str, path: str, ok: tuple[int, ...] = ADMIN_OK,
                     **kw: Any) -> httpx.Response:
        return await self._admin_api.call(realm, method, path, ok, **kw)
