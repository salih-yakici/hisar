"""Keycloak yönetim API'si için servis hesabı kimliği (DZ4 §F): `client_credentials` + kasada imzalı istemci JWT'si
(private_key_jwt; saklanan sır yok), belirteç realm başına önbellekte, yönetim çağrısı tek yerde.

Kullananlar: `KeycloakRealms` (`hisar-provisioner`, belirteç her zaman master realm'den) ve `KeycloakRealmUsers`
(`hisar-realm-admin`, belirteç çağrının kurum realm'inden)."""
from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.errors import AppError, Shared

log = logging.getLogger("hisar.keycloak")
TOKEN_EARLY_S = 30          # belirteç süresi bitmeden bu kadar önce yenilenir
ASSERTION_TTL_S = 60        # istemci JWT'sinin ömrü
ADMIN_OK = (200, 201, 204)


class KeycloakAdmin:
    """`token_realm`: belirtecin alındığı sabit realm (provisioner: `master`); None → çağrının realm'i.
    `sign_assertion` yoksa (kasa kurulmamış) çağrı `identity_unavailable`."""

    def __init__(self, client: httpx.AsyncClient, *, internal_url: str, public_url: str, client_id: str,
                 sign_assertion: Callable[[dict[str, Any]], Awaitable[str]] | None,
                 token_realm: str | None = None) -> None:
        self._http, self._base, self._public = client, internal_url.rstrip("/"), public_url.rstrip("/")
        self._client_id, self._sign, self._token_realm = client_id, sign_assertion, token_realm
        self._tokens: dict[str, tuple[str, float]] = {}

    async def token(self, realm: str) -> str:
        realm = self._token_realm or realm
        cached = self._tokens.get(realm)
        if cached and time.monotonic() < cached[1] - TOKEN_EARLY_S:
            return cached[0]
        if self._sign is None:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE,
                                  f"Keycloak yönetimi kasa ister ({self._client_id} istemci anahtarı)")
        now = int(time.time())
        # aud: Keycloak'ın genel adresiyle realm yayımcısı (iç adres reddedilir — ölçüldü)
        assertion = await self._sign({"iss": self._client_id, "sub": self._client_id,
                                      "aud": f"{self._public}/realms/{realm}",
                                      "jti": str(uuid.uuid4()), "iat": now, "exp": now + ASSERTION_TTL_S})
        try:
            r = await self._http.post(f"{self._base}/realms/{realm}/protocol/openid-connect/token", data={
                "grant_type": "client_credentials", "client_id": self._client_id,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": assertion})
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE) from exc
        if r.status_code != HTTPStatus.OK:
            log.warning("keycloak.admin_token_failed",
                        extra={"client": self._client_id, "realm": realm, "status": r.status_code})
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        body = r.json()
        self._tokens[realm] = (body["access_token"], time.monotonic() + float(body.get("expires_in", ASSERTION_TTL_S)))
        return body["access_token"]

    async def call(self, realm: str, method: str, path: str, ok: tuple[int, ...] = ADMIN_OK,
                   **kw: Any) -> httpx.Response:
        """`/admin{path}` çağrısı; beklenmeyen durum `identity_unavailable` (yol sorgusuz loglanır)."""
        headers = {"Authorization": f"Bearer {await self.token(realm)}"}
        try:
            r = await self._http.request(method, f"{self._base}/admin{path}", headers=headers, **kw)
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE) from exc
        if r.status_code not in ok:
            log.warning("keycloak.admin_call_failed", extra={"client": self._client_id, "method": method,
                                                             "path": path.split("?")[0], "status": r.status_code})
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        return r
