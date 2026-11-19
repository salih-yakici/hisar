"""Kurum realm'inin kullanıcıları (YT1, ADR-092): davet, sistem rolü, kurulum e-postası, çıkarma.

`RealmUserOps` iki kimlikle aynı işlemleri yapar: kurulumda realm'i açan `hisar-provisioner` (ops, `KeycloakRealms`)
ve portalda kurumun kendi realm'indeki `hisar-realm-admin` (`KeycloakRealmUsers`; yalnızca o realm, kullanıcı / rol).
Portalın istemci kimliği kasada imzalı JWT (private_key_jwt, `portal-client` anahtarı); saklanan sır yok. Kurum
realm'inde kendi kendine kayıt kapalı: hesabı yalnızca kurulum ve davet açar.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

import httpx

from hisar_core.errors import AppError
from hisar_core.org_token import realm_of_slug
from hisar_core.permissions import ALL

log = logging.getLogger(__name__)
PORTAL_CLIENT = "hisar-portal"
SYSTEM_ROLE_PREFIX = "rol:"
_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")
SETUP_LIFESPAN_S = 7 * 86400


realm_of = realm_of_slug       # kurumun realm adı (tek tanım: hisar_core.org_token)


class RealmUserOps:
    """Kurum realm'inde kullanıcı işlemleri. Alt sınıf `_admin(realm, method, path, ok, **kw)` sağlar (yönetim API'si,
    yol `/realms/...`)."""

    _portal: str

    async def _admin(self, realm: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204),
                     **kw) -> httpx.Response:
        raise NotImplementedError

    async def _portal_client(self, realm: str) -> str:
        found = (await self._admin(realm, "GET", f"/realms/{realm}/clients",
                                   params={"clientId": PORTAL_CLIENT})).json()
        if not found:
            raise AppError(*_UNAVAILABLE)
        return found[0]["id"]

    async def _find(self, realm: str, email: str) -> dict | None:
        found = (await self._admin(realm, "GET", f"/realms/{realm}/users",
                                   params={"email": email, "exact": "true"})).json()
        return next((u for u in found if (u.get("email") or "").lower() == email), None)

    async def ensure_user(self, slug: str, email: str, roles: tuple[str, ...] = (),
                          verified: bool = True) -> tuple[str, bool]:
        """E-postayla bulur, yoksa açar; verilen rolleri ekler. (`sub`, parolası yok mu → kurulum e-postası)."""
        realm, email = realm_of(slug), email.strip().lower()
        user = await self._find(realm, email)
        if user is None:
            await self._admin(realm, "POST", f"/realms/{realm}/users", ok=(201, 409), json={
                "username": email, "email": email, "emailVerified": verified, "enabled": True})
            user = await self._find(realm, email)
            if user is None:
                raise AppError(*_UNAVAILABLE)
        subject = user["id"]
        if roles:
            await self._add_roles(realm, subject, roles)
        credentials = (await self._admin(realm, "GET", f"/realms/{realm}/users/{subject}/credentials")).json()
        return subject, not any(c.get("type") == "password" for c in credentials)

    async def _add_roles(self, realm: str, subject: str, roles: tuple[str, ...]) -> None:
        cid = await self._portal_client(realm)
        available = {r["name"]: r for r in (await self._admin(
            realm, "GET", f"/realms/{realm}/clients/{cid}/roles")).json()}
        path = f"/realms/{realm}/users/{subject}/role-mappings/clients/{cid}"
        have = {r["name"] for r in (await self._admin(realm, "GET", path)).json()}
        add = [available[r] for r in roles if r in available and r not in have]
        if add:
            await self._admin(realm, "POST", path, json=add)

    async def set_role(self, slug: str, subject: str, role: str) -> bool:
        """Tek sistem rolü (`rol:<role>`); diğer sistem rolleri kalkar, kurumun kendi rollerine dokunmaz. Değiştiyse
        kullanıcının oturumları kapanır: izinler belirteçte, eski izinle oturum sürmesin (arka kanal çıkışı portal
        oturumunu da siler). Değişti mi döner."""
        realm, wanted = realm_of(slug), f"{SYSTEM_ROLE_PREFIX}{role}"
        cid = await self._portal_client(realm)
        path = f"/realms/{realm}/users/{subject}/role-mappings/clients/{cid}"
        have = (await self._admin(realm, "GET", path)).json()
        drop = [r for r in have if r["name"].startswith(SYSTEM_ROLE_PREFIX) and r["name"] != wanted]
        changed = bool(drop)
        if drop:
            await self._admin(realm, "DELETE", path, json=drop)
        if not any(r["name"] == wanted for r in have):
            await self._add_roles(realm, subject, (wanted,))
            changed = True
        if changed:
            await self.logout(slug, subject)
        return changed

    async def effective_permissions(self, slug: str, subject: str) -> frozenset[str]:
        """Kişinin realm'deki etkin izinleri (doğrudan, bileşik, varsayılan ve grup rolleri; Keycloak çözer). Yalnızca
        katalogdaki izinler; bileşik rol adları (`rol:*`) düşer."""
        realm = realm_of(slug)
        cid = await self._portal_client(realm)
        page = await self._admin(realm, "GET", f"/realms/{realm}/users/{subject}/role-mappings/clients/{cid}/composite",
                                 ok=(200, 404))
        names = {r["name"] for r in page.json()} if page.status_code == 200 else set()
        return frozenset(names & ALL)

    async def logout(self, slug: str, subject: str) -> None:
        realm = realm_of(slug)
        await self._admin(realm, "POST", f"/realms/{realm}/users/{subject}/logout", ok=(204, 404))

    async def send_setup_email(self, slug: str, subject: str) -> None:
        """Parola belirleme (ve e-posta doğrulama) bağlantısı, kurum realm'inin teması ve SMTP'siyle."""
        realm = realm_of(slug)
        await self._admin(realm, "PUT", f"/realms/{realm}/users/{subject}/execute-actions-email",
                          params={"client_id": PORTAL_CLIENT, "redirect_uri": f"{self._portal}/api/auth/login",
                                  "lifespan": str(SETUP_LIFESPAN_S)}, json=["UPDATE_PASSWORD"])

    async def system_roles(self, slug: str, roles: tuple[str, ...]) -> dict[str, str]:
        """Kurum realm'inde sistem rolü olan hesaplar: `sub` → rol (`owner`, ...). Birden fazlaysa listede önce gelen
        (en yetkili) kazanır."""
        realm, out = realm_of(slug), {}
        cid = await self._portal_client(realm)
        for role in reversed(roles):            # en yetkili en son yazılır
            first = 0
            while True:
                page = (await self._admin(realm, "GET",
                                          f"/realms/{realm}/clients/{cid}/roles/{SYSTEM_ROLE_PREFIX}{role}/users",
                                          ok=(200, 404), params={"first": first, "max": 200,
                                                                 "briefRepresentation": "true"}))
                users = page.json() if page.status_code == 200 else []
                out.update({u["id"]: role for u in users})
                if len(users) < 200:
                    break
                first += 200
        return out

    async def has_user(self, slug: str, subject: str) -> bool:
        realm = realm_of(slug)
        return (await self._admin(realm, "GET", f"/realms/{realm}/users/{subject}", ok=(200, 404))).status_code == 200

    async def import_user(self, slug: str, representation: dict) -> None:
        """Kimliği koruyarak içeri alma (Keycloak kısmi içe aktarma `id`'yi korur — ölçüldü); varsa hata."""
        realm = realm_of(slug)
        await self._admin(realm, "POST", f"/realms/{realm}/partialImport",
                          json={"ifResourceExists": "FAIL", "users": [representation]})

    async def identity_providers(self, slug: str) -> set[str]:
        realm = realm_of(slug)
        return {p["alias"] for p in (await self._admin(realm, "GET",
                                                       f"/realms/{realm}/identity-provider/instances")).json()}

    async def remove(self, slug: str, subject: str) -> None:
        """Kurumdan çıkarma: hesap yalnızca bu kurumun realm'inde olduğu için silinir (oturumlar da kapanır)."""
        realm = realm_of(slug)
        await self._admin(realm, "DELETE", f"/realms/{realm}/users/{subject}", ok=(204, 404))


class KeycloakRealmUsers(RealmUserOps):
    """IdentityUsers — portal, kurum realm'inin `hisar-realm-admin` servis hesabı (realm başına belirteç önbelleği)."""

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
            raise AppError("identity_unavailable", 502, "Kurum realm'i yönetimi kasa ister (portal-client anahtarı)")
        now = int(time.time())
        assertion = await self._sign({"iss": self.CLIENT, "sub": self.CLIENT, "aud": f"{self._public}/realms/{realm}",
                                      "jti": str(uuid.uuid4()), "iat": now, "exp": now + 60})
        try:
            r = await self._http.post(f"{self._base}/realms/{realm}/protocol/openid-connect/token", data={
                "grant_type": "client_credentials", "client_id": self.CLIENT,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": assertion})
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code != 200:
            log.warning("keycloak.realm_admin_token_failed", extra={"realm": realm, "status": r.status_code})
            raise AppError(*_UNAVAILABLE)
        body = r.json()
        self._tokens[realm] = (body["access_token"], time.monotonic() + float(body.get("expires_in", 60)))
        return body["access_token"]

    async def _admin(self, realm: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204),
                     **kw) -> httpx.Response:
        headers = {"Authorization": f"Bearer {await self._token(realm)}"}
        try:
            r = await self._http.request(method, f"{self._base}/admin{path}", headers=headers, **kw)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code not in ok:
            log.warning("keycloak.realm_user_call_failed", extra={"method": method, "path": path.split("?")[0],
                                                                   "status": r.status_code})
            raise AppError(*_UNAVAILABLE)
        return r
