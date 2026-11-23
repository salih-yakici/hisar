"""Portalın kurum realm'i yönetim kimliği (YT1, ADR-092): `hisar-realm-admin` servis hesabı, yalnızca kurumun kendi
realm'inde; kullanıcı, sistem rolü (`RealmUserOps`), kurum rolü (`RealmRoleOps`) ve grup (`RealmGroupOps`) işlemleri
tek istemciyle (YT2). İstemci kimliği kasada imzalı JWT (private_key_jwt, `portal-client` anahtarı); saklanan sır yok.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from http import HTTPStatus

import httpx

from hisar_core.errors import AppError, Shared
from modules.platform.adapters.keycloak_realm_groups import RealmGroupOps
from modules.platform.adapters.keycloak_realm_roles import RealmRoleOps

log = logging.getLogger(__name__)


class KeycloakRealmUsers(RealmRoleOps, RealmGroupOps):
    """IdentityUsers, RealmRoles, RealmGroups — portal, kurum realm'inin `hisar-realm-admin` servis hesabı (realm
    başına belirteç önbelleği)."""

    CLIENT = "hisar-realm-admin"

    def __init__(self, client: httpx.AsyncClient, *, internal_url: str, public_url: str, portal_url: str,
                 sign_assertion: Callable[[dict], Awaitable[str]] | None) -> None:
        self._http, self._base, self._public = client, internal_url.rstrip("/"), public_url.rstrip("/")
        self._portal, self._sign = portal_url.rstrip("/"), sign_assertion
        self._tokens: dict[str, tuple[str, float]] = {}

    async def _token(self, realm: str) -> str:
        cached = self._tokens.get(realm)
        if cached and time.monotonic() < cached[1] - 30:
            return cached[0]
        if self._sign is None:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE,
                                  "Kurum realm'i yönetimi kasa ister (portal-client anahtarı)")
        now = int(time.time())
        assertion = await self._sign({"iss": self.CLIENT, "sub": self.CLIENT, "aud": f"{self._public}/realms/{realm}",
                                      "jti": str(uuid.uuid4()), "iat": now, "exp": now + 60})
        try:
            r = await self._http.post(f"{self._base}/realms/{realm}/protocol/openid-connect/token", data={
                "grant_type": "client_credentials", "client_id": self.CLIENT,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": assertion})
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE) from exc
        if r.status_code != HTTPStatus.OK:
            log.warning("keycloak.realm_admin_token_failed", extra={"realm": realm, "status": r.status_code})
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        body = r.json()
        self._tokens[realm] = (body["access_token"], time.monotonic() + float(body.get("expires_in", 60)))
        return body["access_token"]

    async def _admin(self, realm: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204),
                     **kw) -> httpx.Response:
        headers = {"Authorization": f"Bearer {await self._token(realm)}"}
        try:
            r = await self._http.request(method, f"{self._base}/admin{path}", headers=headers, **kw)
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE) from exc
        if r.status_code not in ok:
            log.warning("keycloak.realm_user_call_failed", extra={"method": method, "path": path.split("?")[0],
                                                                   "status": r.status_code})
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        return r
