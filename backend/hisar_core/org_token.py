"""Kurum belirteci doğrulaması (SG F2, ADR-092): iç uçlar kurumu ve kullanıcıyı yalnızca bu belirteçten okur.

Belirteci Keycloak imzalar: portal-api kullanıcının oturumunu kurumun realm'inde (`t-<kısa ad>`) standart belirteç
değişimiyle (RFC 8693) `hisar-internal` hedef kitleli, 5 dakikalık belirtece çevirir. Doğrulama çevrimdışı: realm
başına JWKS önbellekte, istek başına Keycloak çağrısı yok. Denetlenen: imza (RS256), `iss` (izinli kurum realm'i),
`aud` = `hisar-internal`, `azp` = `hisar-portal`, `exp`, `sub`, realm'in sabit `tenant_id` talebi; veritabanı olan
servis ayrıca realm'in kurumunu dizinden doğrular (`tenant_of`), ikisi tutarsızsa belirteç reddedilir (K2).

Değişen belirteçte `resource_access` boşalır (ölçüldü); izinler `permissions` talebinde, gruplar `groups` talebinde.
Servis belirteci (çift başına, `service_token`) ayrı başlıkta kalır: ikisi birlikte zorunlu.
"""
from __future__ import annotations

import re
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

import httpx
import jwt
from fastapi import Request

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal
from hisar_core.permissions import ALL, Perm, expand

ORG_TOKEN_HEADER = "x-hisar-org-token"
AUDIENCE = "hisar-internal"
REQUESTER = "hisar-portal"
TENANT_REALM_PREFIX = "t-"
_REALM = re.compile(r"^t-[a-z0-9][a-z0-9-]{1,62}$")
_ALGORITHMS = ["RS256"]
_JWKS_MIN_REFRESH_S = 30
_INVALID = ("invalid_org_token", 401, "Kurum belirteci geçersiz")
_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamadı")


@dataclass(frozen=True)
class OrgToken:
    """Doğrulanmış kurum belirteci: kim, hangi kurumda, Keycloak'ın verdiği izin ve gruplar."""

    tenant_id: UUID
    subject: str
    realm: str
    permissions: frozenset[str]
    groups: tuple[str, ...]
    expires_at: int

    @property
    def slug(self) -> str:
        return self.realm.removeprefix(TENANT_REALM_PREFIX)

    @property
    def manager(self) -> bool:
        """Kurumdaki bütün içeriği görür (`content.view_all`)."""
        return Perm.CONTENT_VIEW_ALL.value in self.permissions

    def groups_with(self, asserted: tuple[str, ...]) -> tuple[str, ...]:
        """Erişim grupları: kişinin belirteçteki grupları. Yönetici zaten her şeyi gördüğünden portalın asistanın
        koleksiyonlarına göre genişlettiği gruplar (anahtarda) yalnızca ona eklenir; üyeye eklenmez."""
        return tuple(dict.fromkeys((*self.groups, *asserted))) if self.manager else self.groups

    def principal(self) -> Principal:
        return Principal(self.tenant_id, Actor.USER, self.subject, groups=self.groups, permissions=self.permissions)


def realm_of(token: str) -> str:
    """İmzasız okunan `iss`'ten realm (yalnızca JWKS seçmek için; imza sonra doğrulanır). İzinli değilse AppError."""
    try:
        iss = jwt.decode(token, options={"verify_signature": False}).get("iss") or ""
    except jwt.PyJWTError as exc:
        raise AppError(*_INVALID) from exc
    realm = iss.rstrip("/").rsplit("/realms/", 1)[-1] if "/realms/" in iss else ""
    if not _REALM.match(realm):
        raise AppError(*_INVALID)
    return realm


class OrgTokenVerifier:
    """`public_url`: belirteçteki `iss`'in tabanı (Keycloak'ın genel adresi); `internal_url`: JWKS'in alındığı arka
    kanal adresi. `tenant_of(kısa ad)`: veritabanı olan serviste kurum dizini (yoksa yalnızca realm'in talebi)."""

    def __init__(self, client: httpx.AsyncClient, *, public_url: str, internal_url: str,
                 tenant_of: Callable[[str], Awaitable[UUID | None]] | None = None) -> None:
        self._client, self._public, self._internal = client, public_url.rstrip("/"), internal_url.rstrip("/")
        self._tenant_of = tenant_of
        self._jwks: dict[str, tuple[jwt.PyJWKSet, float]] = {}

    async def verify(self, token: str | None) -> OrgToken:
        if not token:
            raise AppError("not_authenticated", 401, "Kurum belirteci gerekli")
        realm = realm_of(token)
        try:
            key = await self._key(realm, jwt.get_unverified_header(token).get("kid"))
            claims = jwt.decode(token, key, algorithms=_ALGORITHMS, audience=AUDIENCE,
                                issuer=f"{self._public}/realms/{realm}",
                                options={"require": ["exp", "iat", "sub", "iss", "aud", "azp", "tenant_id"]})
            tenant_id = UUID(str(claims["tenant_id"]))
        except (jwt.PyJWTError, ValueError) as exc:
            raise AppError(*_INVALID) from exc
        if claims["azp"] != REQUESTER:
            raise AppError(*_INVALID)
        if self._tenant_of is not None and await self._tenant_of(realm.removeprefix(TENANT_REALM_PREFIX)) != tenant_id:
            raise AppError(*_INVALID)
        return OrgToken(tenant_id, str(claims["sub"]), realm, expand(_strings(claims.get("permissions")) & ALL),
                        tuple(sorted(set(_strings(claims.get("groups"))))), int(claims["exp"]))

    async def _key(self, realm: str, kid: str | None):
        cached = self._jwks.get(realm)
        for refresh in (False, True):
            if refresh and cached and time.monotonic() - cached[1] < _JWKS_MIN_REFRESH_S:
                break                     # yakın zamanda yenilendi: bilinmeyen kid → geçersiz
            if cached is None or refresh:
                cached = (await self._fetch(realm), time.monotonic())
                self._jwks[realm] = cached
            for k in cached[0].keys:
                if k.key_id == kid:
                    return k.key
        raise AppError(*_INVALID)

    async def _fetch(self, realm: str) -> jwt.PyJWKSet:
        try:
            r = await self._client.get(f"{self._internal}/realms/{realm}/protocol/openid-connect/certs")
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code == 404:          # realm yok (silinmiş kurum)
            raise AppError(*_INVALID)
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return jwt.PyJWKSet.from_dict(r.json())


# Giden çağrılar (request_id_var deseni): istek bağlamında tembel kaynak; portal oturumu ya da doğrulanmış gelen
# belirteç kurar, iç servis istemcileri başlığa ekler. Arka plan işinde (oturum yok) boş kalır.
_outgoing: ContextVar[Callable[[], Awaitable[str | None]] | None] = ContextVar("hisar_org_token", default=None)


def provide_org_token(source: Callable[[], Awaitable[str | None]]) -> None:
    """Bu istek bağlamındaki giden çağrılara kurum belirteci; kaynak ilk ihtiyaçta bir kez çağrılır."""
    memo: list[str | None] = []

    async def once() -> str | None:
        if not memo:
            memo.append(await source())
        return memo[0]
    _outgoing.set(once)


async def outgoing_org_token() -> str | None:
    source = _outgoing.get()
    return await source() if source is not None else None


async def org_token_headers() -> dict[str, str]:
    token = await outgoing_org_token()
    return {ORG_TOKEN_HEADER: token} if token else {}


def org_token_dependency(verifier: Callable[[Request], OrgTokenVerifier]
                         ) -> Callable[[Request], Awaitable[OrgToken]]:
    """FastAPI bağımlılığı: başlıktaki belirteci doğrular, `request.state.org_token`'a koyar."""
    async def org_token(request: Request) -> OrgToken:
        raw = request.headers.get(ORG_TOKEN_HEADER)
        token = await verifier(request).verify(raw)
        request.state.org_token = token

        async def same() -> str | None:
            return raw
        provide_org_token(same)           # aşağı akış (rag, sandbox) aynı belirteci taşır
        return token
    return org_token


def _strings(value) -> frozenset[str]:
    if isinstance(value, str):
        return frozenset({value})
    return frozenset(v for v in value if isinstance(v, str)) if isinstance(value, list) else frozenset()
