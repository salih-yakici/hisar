"""IdentityProvider'ın Keycloak uygulaması (ADR-013): authorization code + PKCE.

Kurum başına realm (YT1, ADR-092): `RealmIdentityProviders` realm başına bir sağlayıcı tutar (JWKS önbelleği realm
başına). Kurum realm'lerinde istemci kimliği kasada imzalı JWT'dir (private_key_jwt; saklanan sır yok), başvuru
realm'inde istemci sırrı. Kurum realm'inin belirteci kurumu (`tenant_id`) ve izin rollerini taşır.
"""
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from urllib.parse import urlencode

import httpx
import jwt

from hisar_core.errors import AppError
from modules.platform.domain.login import IdentityClaims, LoginState, LogoutClaims

_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")
_INVALID = ("invalid_login_state", 400, "Giriş doğrulanamadı; yeniden dene")
_SESSION_ENDED = ("not_authenticated", 401, "Oturumun süresi doldu; yeniden giriş yap")
_ALGORITHMS = ["RS256"]
_JWKS_MIN_REFRESH_S = 30.0     # bilinmeyen kid ile Keycloak'a yük bindirilmesin (security Y6)
_BACKCHANNEL_EVENT = "http://schemas.openid.net/event/backchannel-logout"


class KeycloakOIDC:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        public_url: str,
        internal_url: str,
        realm: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        post_logout_uri: str,
        scope: str = "openid email profile organization",
        prompt: str | None = None,
        client_assertion: Callable[[dict], Awaitable[str]] | None = None,
    ) -> None:
        """`client_assertion` verilirse istemci kimliği kasada imzalı JWT (kurum realm'leri); yoksa istemci sırrı."""
        self._client = client
        self._assertion = client_assertion
        self.realm = realm
        self._issuer = f"{public_url}/realms/{realm}"
        self._oidc_public = f"{self._issuer}/protocol/openid-connect"
        self._oidc_internal = f"{internal_url}/realms/{realm}/protocol/openid-connect"
        self._client_id, self._client_secret = client_id, client_secret
        self._redirect_uri, self._post_logout_uri = redirect_uri, post_logout_uri
        self._scope, self._prompt = scope, prompt     # prompt="login": SSO çereziyle değil, her girişte yeniden
        self._jwks: jwt.PyJWKSet | None = None
        self._jwks_fetched_at = 0.0

    def authorization_url(self, login: LoginState, register: bool, lang: str = "tr",
                          login_hint: str | None = None, idp_hint: str | None = None) -> str:
        params = {
            "client_id": self._client_id,
            "response_type": "code",
            "scope": self._scope,
            "redirect_uri": self._redirect_uri,
            "state": login.state,
            "nonce": login.nonce,
            "code_challenge": login.code_challenge,
            "code_challenge_method": "S256",
            # Portalda seçilen dil (ADR-023); Keycloak tarayıcı diline düşmesin (docs/10 kural 7)
            "ui_locales": lang if lang in ("tr", "en") else "tr",
        }
        if login_hint:
            params["login_hint"] = login_hint
        if idp_hint:
            params["kc_idp_hint"] = idp_hint
        if register:
            params["prompt"] = "create"
        elif self._prompt:
            params["prompt"] = self._prompt
        return f"{self._oidc_public}/auth?{urlencode(params)}"

    def logout_url(self, id_token_hint: str | None) -> str:
        """id_token_hint varsa Keycloak onay sormadan kendi oturumunu da kapatır (security Z3)."""
        params = {"client_id": self._client_id, "post_logout_redirect_uri": self._post_logout_uri}
        if id_token_hint:
            params["id_token_hint"] = id_token_hint
        return f"{self._oidc_public}/logout?{urlencode(params)}"

    async def verify_logout_token(self, token: str) -> LogoutClaims:
        """OIDC Back-Channel Logout 1.0 §2.6: imza, iss, aud, iat, events; nonce OLMAMALI."""
        claims = await self._verify(token, require=("iat", "iss", "aud"))
        if _BACKCHANNEL_EVENT not in (claims.get("events") or {}) or "nonce" in claims:
            raise AppError(*_INVALID)
        if not claims.get("sid") and not claims.get("sub"):
            raise AppError(*_INVALID)
        return LogoutClaims(subject=claims.get("sub"), idp_session_id=claims.get("sid"))

    async def _client_auth(self) -> dict:
        if self._assertion is None:
            return {"client_id": self._client_id, "client_secret": self._client_secret}
        now = int(time.time())
        token = await self._assertion({"iss": self._client_id, "sub": self._client_id, "aud": self._issuer,
                                       "jti": str(uuid.uuid4()), "iat": now, "exp": now + 60})
        return {"client_id": self._client_id,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": token}

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims:
        r = await self._post_token({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._redirect_uri,
            "code_verifier": login.code_verifier,
            **(await self._client_auth()),
        })
        if r.status_code == 400:      # invalid_grant: kod kullanılmış/süresi geçmiş/verifier yanlış
            raise AppError(*_INVALID)
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        body = r.json()
        id_token = body.get("id_token", "")
        claims = await self._verify(id_token)
        if claims.get("nonce") != login.nonce:
            raise AppError(*_INVALID)
        aud = claims.get("aud")
        if isinstance(aud, list) and len(aud) > 1 and claims.get("azp") != self._client_id:   # OIDC Core 3.1.3.7
            raise AppError(*_INVALID)
        return IdentityClaims(
            subject=claims["sub"],
            email=claims.get("email", ""),
            email_verified=bool(claims.get("email_verified", False)),
            org_aliases=tuple(claims.get("organization") or ()),
            idp_session_id=claims.get("sid"),
            id_token=id_token,
            roles=tuple((claims.get("realm_access") or {}).get("roles") or ()),
            amr=tuple(claims.get("amr") or ()),
            idp_alias=claims.get("identity_provider") or None,
            idp_groups=_strings(claims.get("idp_groups")),
            realm=self.realm,
            tenant_id=claims.get("tenant_id") or None,
            permissions=await self._permissions(body.get("access_token", "")),
            refresh_token=body.get("refresh_token", "") if self._assertion is not None else "",
        )

    async def org_token(self, refresh_token: str, audience: str) -> tuple[str, int, str]:
        """Kurum belirteci (SG F2, ölçüldü): yenileme → erişim belirteci → standart belirteç değişimi (RFC 8693) ile
        `audience` hedef kitleli belirteç. Döner: belirteç, ömrü (sn), Keycloak'ın verdiği yeni yenileme belirteci
        (her kullanımda yenilenir). Keycloak oturumu bitmişse 401 (yeniden giriş)."""
        if self._assertion is None or not refresh_token:
            raise AppError(*_SESSION_ENDED)
        r = await self._post_token({"grant_type": "refresh_token", "refresh_token": refresh_token,
                                    **(await self._client_auth())})
        if r.status_code in (400, 401):       # invalid_grant: oturum kapandı, kullanıcı çıkarıldı / devre dışı
            raise AppError(*_SESSION_ENDED)
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        body = r.json()
        r = await self._post_token({
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "subject_token": body.get("access_token", ""),
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "requested_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "audience": audience, **(await self._client_auth())})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        exchanged = r.json()
        return (exchanged["access_token"], int(exchanged.get("expires_in") or 300),
                body.get("refresh_token") or refresh_token)

    async def _permissions(self, access_token: str) -> tuple[str, ...]:
        """Erişim belirtecindeki hisar-portal istemci rolleri (bileşikler açılmış; YT1). İmza ve yayımcı doğrulanır,
        istemci bu portal olmalı (azp); izin rolü olmayan (rol:*) adlar elenir."""
        if self._assertion is None or not access_token:
            return ()
        try:
            key = await self._key(jwt.get_unverified_header(access_token).get("kid"))
            claims = jwt.decode(access_token, key, algorithms=_ALGORITHMS, issuer=self._issuer,
                                options={"verify_aud": False, "require": ["exp", "iss"]})
        except jwt.PyJWTError as exc:
            raise AppError(*_INVALID) from exc
        if claims.get("azp") != self._client_id:
            raise AppError(*_INVALID)
        roles = (claims.get("resource_access", {}).get(self._client_id) or {}).get("roles") or []
        return tuple(sorted(r for r in roles if isinstance(r, str) and not r.startswith("rol:")))

    async def _verify(self, token: str, require: tuple[str, ...] = ("exp", "iat", "sub", "iss", "aud")) -> dict:
        """İmza (JWKS), iss, aud, exp. Bilinmeyen kid → JWKS bir kez yenilenir (anahtar dönüşümü)."""
        try:
            kid = jwt.get_unverified_header(token).get("kid")
            key = await self._key(kid)
            return jwt.decode(
                token, key, algorithms=_ALGORITHMS, audience=self._client_id, issuer=self._issuer,
                options={"require": list(require)},
            )
        except jwt.PyJWTError as exc:
            raise AppError(*_INVALID) from exc

    async def _key(self, kid: str | None):
        for refresh in (False, True):
            if refresh and time.monotonic() - self._jwks_fetched_at < _JWKS_MIN_REFRESH_S:
                break                     # yakın zamanda yenilendi: bilinmeyen kid → geçersiz
            if self._jwks is None or refresh:
                self._jwks = await self._fetch_jwks()
                self._jwks_fetched_at = time.monotonic()
            for k in self._jwks.keys:
                if k.key_id == kid:
                    return k.key
        raise AppError(*_INVALID)

    async def _fetch_jwks(self) -> jwt.PyJWKSet:
        try:
            r = await self._client.get(f"{self._oidc_internal}/certs")
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return jwt.PyJWKSet.from_dict(r.json())

    async def _post_token(self, form: dict) -> httpx.Response:
        try:
            return await self._client.post(f"{self._oidc_internal}/token", data=form)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc


def _strings(value) -> tuple[str, ...]:
    """Tek değerli öznitelik dize, çok değerli liste gelir (Keycloak eşleyicisi)."""
    if isinstance(value, str):
        return (value,)
    return tuple(v for v in value if isinstance(v, str)) if isinstance(value, list) else ()


_TENANT_REALM = re.compile(r"^t-[a-z0-9][a-z0-9-]{1,62}$")


class RealmIdentityProviders:
    """Realm başına sağlayıcı (YT1): başvuru realm'i (istemci sırrı) + kurum realm'leri (kasada imzalı istemci
    kimliği). Sağlayıcılar önbellekte (JWKS realm başına korunur). İzinli realm: başvuru realm'i ya da `t-<kısa ad>`."""

    def __init__(self, base: KeycloakOIDC, factory: Callable[[str], KeycloakOIDC]) -> None:
        self.base_realm = base.realm
        self._base, self._factory = base, factory
        self._cache: dict[str, KeycloakOIDC] = {}

    def allowed(self, realm: str) -> bool:
        return realm == self.base_realm or bool(_TENANT_REALM.match(realm))

    def for_realm(self, realm: str) -> KeycloakOIDC:
        if not realm or realm == self.base_realm:
            return self._base
        if not self.allowed(realm):
            raise AppError(*_INVALID)
        if realm not in self._cache:
            self._cache[realm] = self._factory(realm)
        return self._cache[realm]

    def realm_of_token(self, token: str) -> str:
        try:
            iss = jwt.decode(token, options={"verify_signature": False}).get("iss") or ""
        except jwt.PyJWTError as exc:
            raise AppError(*_INVALID) from exc
        realm = iss.rstrip("/").rsplit("/realms/", 1)[-1] if "/realms/" in iss else ""
        if not self.allowed(realm):
            raise AppError(*_INVALID)
        return realm

