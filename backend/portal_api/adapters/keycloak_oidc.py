"""IdentityProvider'ın Keycloak uygulaması (ADR-013): authorization code + PKCE."""
from urllib.parse import urlencode

import httpx
import jwt

from hisar_core.errors import AppError
from portal_api.domain.login import IdentityClaims, LoginState

_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")
_INVALID = ("invalid_login_state", 400, "Giriş doğrulanamadı; yeniden dene")
_ALGORITHMS = ["RS256"]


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
    ) -> None:
        self._client = client
        self._issuer = f"{public_url}/realms/{realm}"
        self._oidc_public = f"{self._issuer}/protocol/openid-connect"
        self._oidc_internal = f"{internal_url}/realms/{realm}/protocol/openid-connect"
        self._client_id, self._client_secret = client_id, client_secret
        self._redirect_uri, self._post_logout_uri = redirect_uri, post_logout_uri
        self._jwks: jwt.PyJWKSet | None = None

    def authorization_url(self, login: LoginState, register: bool) -> str:
        params = {
            "client_id": self._client_id,
            "response_type": "code",
            "scope": "openid email profile organization",
            "redirect_uri": self._redirect_uri,
            "state": login.state,
            "nonce": login.nonce,
            "code_challenge": login.code_challenge,
            "code_challenge_method": "S256",
        }
        if register:
            params["prompt"] = "create"
        return f"{self._oidc_public}/auth?{urlencode(params)}"

    def logout_url(self) -> str:
        query = urlencode({"client_id": self._client_id, "post_logout_redirect_uri": self._post_logout_uri})
        return f"{self._oidc_public}/logout?{query}"

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims:
        r = await self._post_token({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._redirect_uri,
            "code_verifier": login.code_verifier,
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        })
        if r.status_code == 400:      # invalid_grant: kod kullanılmış/süresi geçmiş/verifier yanlış
            raise AppError(*_INVALID)
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        claims = await self._verify(r.json().get("id_token", ""))
        if claims.get("nonce") != login.nonce:
            raise AppError(*_INVALID)
        return IdentityClaims(
            subject=claims["sub"],
            email=claims.get("email", ""),
            email_verified=bool(claims.get("email_verified", False)),
            org_aliases=tuple(claims.get("organization") or ()),
        )

    async def _verify(self, id_token: str) -> dict:
        """İmza (JWKS), iss, aud, exp. Bilinmeyen kid → JWKS bir kez yenilenir (anahtar dönüşümü)."""
        try:
            kid = jwt.get_unverified_header(id_token).get("kid")
            key = await self._key(kid)
            return jwt.decode(
                id_token, key, algorithms=_ALGORITHMS, audience=self._client_id, issuer=self._issuer,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise AppError(*_INVALID) from exc

    async def _key(self, kid: str | None):
        for refresh in (False, True):
            if self._jwks is None or refresh:
                self._jwks = await self._fetch_jwks()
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
