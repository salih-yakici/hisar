"""Keycloak yönetim API'si adaptörleri: organizasyonlar (operatör) ve kullanıcılar (web)."""
import time
from uuid import UUID

import httpx

from hisar_core.errors import AppError

_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")
_TENANT_ATTR = "hisar_tenant_id"   # organizasyonun hangi kuruma ait olduğu (Ö2)


class _ServiceAccount:
    """Keycloak yönetim API'si için client_credentials token'ı (önbellekli) + çağrı."""

    def __init__(self, client: httpx.AsyncClient, *, internal_url: str, realm: str,
                 client_id: str, client_secret: str) -> None:
        self._client = client
        self._token_url = f"{internal_url}/realms/{realm}/protocol/openid-connect/token"
        self._admin = f"{internal_url}/admin/realms/{realm}"
        self._client_id, self._client_secret = client_id, client_secret
        self._token: str | None = None
        self._token_exp = 0.0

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


class KeycloakAdmin(_ServiceAccount):
    """OrganizationAdmin — hisar-admin (manage-realm). YALNIZCA operatör aracı (ADR-015)."""

    async def ensure_org(self, alias: str, name: str, tenant_id: UUID, known: str | None) -> str:
        existing = await self._find_org_rep(alias)
        if existing:
            mine = existing.get("attributes", {}).get(_TENANT_ATTR) == [str(tenant_id)]
            if existing["id"] != known and not mine:     # başka kurumun ya da elle açılmış organizasyon (Ö2)
                raise AppError("identity_conflict", 409, f"Organizasyon başka bir kayda ait: {alias}")
            return existing["id"]
        # Keycloak organizasyon adını da benzersiz tutar; aynı adlı iki kurum çakışmasın
        r = await self._call("POST", "/organizations", json={"name": f"{name} ({alias})", "alias": alias,
                                                              "attributes": {_TENANT_ATTR: [str(tenant_id)]}})
        if r.status_code not in (201, 409):
            raise AppError(*_UNAVAILABLE)
        created = await self._find_org_rep(alias)
        if created is None or created.get("attributes", {}).get(_TENANT_ATTR) != [str(tenant_id)]:
            raise AppError("identity_conflict", 409, f"Organizasyon oluşturulamadı: {alias}")
        return created["id"]

    async def ensure_member(self, org_id: str, user_id: str) -> None:
        r = await self._call("POST", f"/organizations/{org_id}/members", json=user_id)
        if r.status_code not in (201, 409):     # 409: zaten üye
            raise AppError(*_UNAVAILABLE)

    # --- kurum SSO'su (ADR-034): SsoIdentityAdmin — manage-identity-providers + manage-realm -------------

    async def import_idp_config(self, protocol: str, metadata_url: str) -> dict[str, str]:
        r = await self._call("POST", "/identity-provider/import-config",
                             json={"providerId": protocol, "fromUrl": metadata_url})
        if r.status_code != 200 or not isinstance(r.json(), dict) or not r.json():
            raise AppError("sso_metadata_unreadable", 422,
                           "Sağlayıcının meta veri adresi okunamadı; adresi ve erişimi kontrol et")
        return {k: str(v) for k, v in r.json().items()}

    async def ensure_idp(self, org_alias: str, representation: dict, mappers: list[dict], domain: str) -> None:
        org_id = await self._require_org(org_alias)
        await self._allow_idp_attributes()
        await self._set_org_domain(org_id, domain, add=True)
        alias = representation["alias"]
        path = f"/identity-provider/instances/{alias}"
        current = await self._call("GET", path)
        if current.status_code == 200:
            r = await self._call("PUT", path, json={**current.json(), **representation,
                                                    "config": representation["config"]})
            ok = r.status_code == 204
        else:
            r = await self._call("POST", "/identity-provider/instances", json=representation)
            ok = r.status_code == 201
        if not ok:
            raise AppError("identity_conflict", 409, f"Kimlik sağlayıcı kaydedilemedi ({r.status_code})")
        existing = await self._call("GET", f"{path}/mappers")
        if existing.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        for m in existing.json():                 # eşleyiciler her onayda yeniden yazılır (talep adı değişmiş olabilir)
            await self._call("DELETE", f"{path}/mappers/{m['id']}")
        for m in mappers:
            if (await self._call("POST", f"{path}/mappers", json=m)).status_code != 201:
                raise AppError(*_UNAVAILABLE)
        r = await self._call("POST", f"/organizations/{org_id}/identity-providers", json=alias)
        if r.status_code not in (204, 201, 409):  # 409: zaten bağlı
            raise AppError("identity_conflict", 409, f"Sağlayıcı organizasyona bağlanamadı ({r.status_code})")

    async def remove_idp(self, org_alias: str, idp_alias: str, domain: str) -> None:
        org_id = await self._require_org(org_alias)
        r = await self._call("DELETE", f"/organizations/{org_id}/identity-providers/{idp_alias}")
        if r.status_code not in (204, 404, 400):
            raise AppError(*_UNAVAILABLE)
        r = await self._call("DELETE", f"/identity-provider/instances/{idp_alias}")
        if r.status_code not in (204, 404):
            raise AppError(*_UNAVAILABLE)
        await self._set_org_domain(org_id, domain, add=False)

    async def _allow_idp_attributes(self) -> None:
        """Bildirimsel kullanıcı profili tanımsız öznitelikleri atar; sağlayıcıdan gelen `idp_groups` saklansın diye
        tanımsız öznitelikler yalnızca yöneticiye görünür (ADMIN_VIEW) — kullanıcı kendi grubunu değiştiremez."""
        r = await self._call("GET", "/users/profile")
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        profile = r.json()
        if profile.get("unmanagedAttributePolicy"):
            return
        r = await self._call("PUT", "/users/profile", json={**profile, "unmanagedAttributePolicy": "ADMIN_VIEW"})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)

    async def _require_org(self, alias: str) -> str:
        org_id = await self._find_org(alias)
        if org_id is None:
            raise AppError("identity_conflict", 409, f"Kurumun organizasyonu yok: {alias}")
        return org_id

    async def _set_org_domain(self, org_id: str, domain: str, *, add: bool) -> None:
        r = await self._call("GET", f"/organizations/{org_id}")
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        org = r.json()
        domains = [d for d in org.get("domains") or [] if d.get("name") != domain]
        if add:
            domains.append({"name": domain, "verified": True})   # DNS TXT ile kanıtlandı (ADR-034)
        elif len(domains) == len(org.get("domains") or []):
            return
        r = await self._call("PUT", f"/organizations/{org_id}", json={**org, "domains": domains})
        if r.status_code == 409:
            raise AppError("sso_domain_taken", 409, "Bu alan adı Keycloak'ta başka bir organizasyonda")
        if r.status_code != 204:
            raise AppError(*_UNAVAILABLE)

    async def _find_org(self, alias: str) -> str | None:
        rep = await self._find_org_rep(alias)
        return rep["id"] if rep else None

    async def _find_org_rep(self, alias: str) -> dict | None:
        # search ada göre çalışır (exact=true ad eşleşmesi ister); ad "<kurum> (<alias>)"
        # biçiminde olduğu için alt dizeyle aranır, kısa ad istemcide birebir süzülür.
        r = await self._call("GET", "/organizations",
                             params={"search": alias, "max": 100, "briefRepresentation": "false"})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return next((o for o in r.json() if o.get("alias") == alias), None)


class KeycloakUserAdmin(_ServiceAccount):
    """IdentityUsers — hisar-users (yalnızca manage-users), portal-api web süreci (ADR-015)."""

    def __init__(self, client: httpx.AsyncClient, *, portal_client_id: str, redirect_uri: str, **kw) -> None:
        super().__init__(client, **kw)
        self._portal_client_id, self._redirect_uri = portal_client_id, redirect_uri

    async def ensure_user(self, email: str) -> tuple[str, bool]:
        """(keycloak_id, kurulum_e-postası_gereksin_mi).

        Doğrulanmamış var olan hesap olduğu gibi BAĞLANMAZ (security Y1): herkes kayıt
        olabildiği için saldırgan kurbanın adresiyle önceden hesap açıp parolasını
        belirlemiş olabilir. Parola silinir, oturumlar kapatılır, hesap gerçek sahibine
        kurulum e-postasıyla devredilir.
        """
        existing = await self._find(email)
        if existing and existing.get("emailVerified"):
            return existing["id"], False
        if existing:
            await self._reclaim(existing["id"])
            return existing["id"], True
        r = await self._call("POST", "/users", json={
            "username": email, "email": email, "enabled": True, "emailVerified": False,
            "requiredActions": ["VERIFY_EMAIL", "UPDATE_PASSWORD"],
        })
        if r.status_code not in (201, 409):     # 409: eşzamanlı oluşturuldu
            raise AppError(*_UNAVAILABLE)
        found = await self._find(email)
        if found is None:
            raise AppError(*_UNAVAILABLE)
        return found["id"], True

    async def send_setup_email(self, user_id: str) -> None:
        r = await self._call(
            "PUT", f"/users/{user_id}/execute-actions-email",
            params={"client_id": self._portal_client_id, "redirect_uri": self._redirect_uri, "lifespan": 72 * 3600},
            json=["VERIFY_EMAIL", "UPDATE_PASSWORD"],
        )
        if r.status_code != 204:
            raise AppError(*_UNAVAILABLE)

    async def _reclaim(self, user_id: str) -> None:
        """Doğrulanmamış hesabı sıfırla: kimlik bilgileri silinir, oturumlar kapanır."""
        r = await self._call("GET", f"/users/{user_id}/credentials")
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        for cred in r.json():
            d = await self._call("DELETE", f"/users/{user_id}/credentials/{cred['id']}")
            if d.status_code not in (204, 404):
                raise AppError(*_UNAVAILABLE)
        if (await self._call("POST", f"/users/{user_id}/logout")).status_code not in (204, 404):
            raise AppError(*_UNAVAILABLE)
        r = await self._call("PUT", f"/users/{user_id}", json={
            "emailVerified": False, "requiredActions": ["VERIFY_EMAIL", "UPDATE_PASSWORD"],
        })
        if r.status_code != 204:
            raise AppError(*_UNAVAILABLE)

    async def _find(self, email: str) -> dict | None:
        r = await self._call("GET", "/users", params={"email": email, "exact": "true"})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return next((u for u in r.json() if (u.get("email") or "").lower() == email), None)
