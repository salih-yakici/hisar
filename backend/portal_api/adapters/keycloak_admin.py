"""OrganizationAdmin'in Keycloak uygulaması — hisar-admin servis hesabıyla (ADR-013)."""
import time

import httpx

from hisar_core.errors import AppError

_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")


class KeycloakAdmin:
    def __init__(self, client: httpx.AsyncClient, *, internal_url: str, realm: str,
                 client_id: str, client_secret: str) -> None:
        self._client = client
        self._token_url = f"{internal_url}/realms/{realm}/protocol/openid-connect/token"
        self._admin = f"{internal_url}/admin/realms/{realm}"
        self._client_id, self._client_secret = client_id, client_secret
        self._token: str | None = None
        self._token_exp = 0.0

    async def ensure_org(self, alias: str, name: str) -> str:
        existing = await self._find_org(alias)
        if existing:
            return existing
        # Keycloak organizasyon adını da benzersiz tutar; aynı adlı iki kurum çakışmasın
        r = await self._call("POST", "/organizations", json={"name": f"{name} ({alias})", "alias": alias})
        if r.status_code not in (201, 409):
            raise AppError(*_UNAVAILABLE)
        org_id = await self._find_org(alias)
        if org_id is None:
            raise AppError("identity_conflict", 409, f"Organizasyon oluşturulamadı: {alias}")
        return org_id

    async def ensure_member(self, org_id: str, user_id: str) -> None:
        r = await self._call("POST", f"/organizations/{org_id}/members", json=user_id)
        if r.status_code not in (201, 409):     # 409: zaten üye
            raise AppError(*_UNAVAILABLE)

    async def _find_org(self, alias: str) -> str | None:
        # search ada göre çalışır (exact=true ad eşleşmesi ister); ad "<kurum> (<alias>)"
        # biçiminde olduğu için alt dizeyle aranır, kısa ad istemcide birebir süzülür.
        r = await self._call("GET", "/organizations", params={"search": alias, "max": 100})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return next((o["id"] for o in r.json() if o.get("alias") == alias), None)

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        headers = {"Authorization": f"Bearer {await self._access_token()}"}
        try:
            return await self._client.request(method, f"{self._admin}{path}", headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc

    async def _access_token(self) -> str:
        if self._token and time.monotonic() < self._token_exp:
            return self._token
        try:
            r = await self._client.post(self._token_url, data={
                "grant_type": "client_credentials",
                "client_id": self._client_id, "client_secret": self._client_secret,
            })
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        body = r.json()
        self._token, self._token_exp = body["access_token"], time.monotonic() + body["expires_in"] - 30
        return self._token
