"""Kurum realm'inin kullanıcıları (YT1, ADR-092): davet, sistem rolü, kurulum e-postası, çıkarma.

`KeycloakRealmUserOps` iki kimlikle aynı işlemleri yapar: kurulumda realm'i açan `hisar-provisioner` (ops,
`KeycloakRealms`) ve portalda kurumun kendi realm'indeki `hisar-realm-admin`
(`keycloak_realm_admin.KeycloakRealmUsers`; yalnızca o realm). Kurum rolleri ve gruplar (YT2)
`keycloak_realm_roles`, `keycloak_realm_groups`'ta, bu sınıfın üstünde.
Portalın istemci kimliği kasada imzalı JWT (private_key_jwt, `portal-client` anahtarı); saklanan sır yok. Kurum
realm'inde kendi kendine kayıt kapalı: hesabı yalnızca kurulum ve davet açar.
"""
from __future__ import annotations

from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.errors import AppError, Shared
from hisar_core.org_token import REQUESTER, realm_of_slug
from hisar_core.permissions import ALL
from modules.platform.domain.roles import SYSTEM_ROLE_NAMES

PORTAL_CLIENT = REQUESTER         # kurum realm'indeki portal istemcisi (tek tanım: hisar_core.org_token)
SYSTEM_ROLE_PREFIX = "rol:"
KEYCLOAK_PAGE = 200               # Keycloak yönetim API'sinde sayfa boyu (first / max)
SETUP_LIFESPAN_S = 7 * 86400


realm_of = realm_of_slug       # kurumun realm adı (tek tanım: hisar_core.org_token)


class KeycloakRealmUserOps:
    """Kurum realm'inde kullanıcı işlemleri. Alt sınıf `_admin(realm, method, path, ok, **kw)` sağlar (yönetim API'si,
    yol `/realms/...`)."""

    _portal: str

    async def _admin(self, realm: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204),
                     **kw: Any) -> httpx.Response:
        raise NotImplementedError

    async def _portal_client(self, realm: str) -> str:
        found: list[dict[str, Any]] = (await self._admin(realm, "GET", f"/realms/{realm}/clients",
                                                         params={"clientId": PORTAL_CLIENT})).json()
        if not found:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        return found[0]["id"]

    async def _find(self, realm: str, email: str) -> dict[str, Any] | None:
        found: list[dict[str, Any]] = (await self._admin(realm, "GET", f"/realms/{realm}/users",
                                   params={"email": email, "exact": "true"})).json()
        return next((u for u in found if (u.get("email") or "").lower() == email), None)

    async def ensure_user(self, slug: str, email: str, roles: tuple[str, ...] = (),
                          *, verified: bool = True) -> tuple[str, bool]:
        """E-postayla bulur, yoksa açar; verilen rolleri ekler. (`sub`, parolası yok mu → kurulum e-postası)."""
        realm, email = realm_of(slug), email.strip().lower()
        user = await self._find(realm, email)
        if user is None:
            await self._admin(realm, "POST", f"/realms/{realm}/users", ok=(201, 409), json={
                "username": email, "email": email, "emailVerified": verified, "enabled": True})
            user = await self._find(realm, email)
            if user is None:
                raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        subject: str = user["id"]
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
        drop = [r for r in have if r["name"] in SYSTEM_ROLE_NAMES and r["name"] != wanted]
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
        names: set[str] = {r["name"] for r in page.json()} if page.status_code == HTTPStatus.OK else set()
        return frozenset(names & ALL)

    async def logout(self, slug: str, subject: str) -> None:
        realm = realm_of(slug)
        await self._admin(realm, "POST", f"/realms/{realm}/users/{subject}/logout", ok=(204, 404))

    async def send_setup_email(self, slug: str, subject: str) -> None:
        """E-posta doğrulama ve parola belirleme bağlantısı, kurum realm'inin teması ve SMTP'siyle. Keycloak 26.8
        adresi yalnızca `VERIFY_EMAIL` eylemiyle doğrulanmış sayar; yoksa kişiye ikinci bir e-posta gider."""
        realm = realm_of(slug)
        await self._admin(realm, "PUT", f"/realms/{realm}/users/{subject}/execute-actions-email",
                          params={"client_id": PORTAL_CLIENT, "redirect_uri": f"{self._portal}/api/auth/login",
                                  "lifespan": str(SETUP_LIFESPAN_S)}, json=["VERIFY_EMAIL", "UPDATE_PASSWORD"])

    async def system_roles(self, slug: str, roles: tuple[str, ...]) -> dict[str, str]:
        """Kurum realm'inde sistem rolü olan hesaplar: `sub` → rol (`owner`, ...). Birden fazlaysa listede önce gelen
        (en yetkili) kazanır."""
        realm = realm_of(slug)
        out: dict[str, str] = {}
        cid = await self._portal_client(realm)
        for role in reversed(roles):            # en yetkili en son yazılır
            first = 0
            while True:
                page = (await self._admin(realm, "GET",
                                          f"/realms/{realm}/clients/{cid}/roles/{SYSTEM_ROLE_PREFIX}{role}/users",
                                          ok=(200, 404), params={"first": first, "max": KEYCLOAK_PAGE,
                                                                 "briefRepresentation": "true"}))
                users: list[dict[str, Any]] = page.json() if page.status_code == HTTPStatus.OK else []
                out.update({u["id"]: role for u in users})
                if len(users) < KEYCLOAK_PAGE:
                    break
                first += KEYCLOAK_PAGE
        return out

    async def has_user(self, slug: str, subject: str) -> bool:
        realm = realm_of(slug)
        r = await self._admin(realm, "GET", f"/realms/{realm}/users/{subject}", ok=(200, 404))
        return r.status_code == HTTPStatus.OK

    async def remove(self, slug: str, subject: str) -> None:
        """Kurumdan çıkarma: hesap yalnızca bu kurumun realm'inde olduğu için silinir (oturumlar da kapanır)."""
        realm = realm_of(slug)
        await self._admin(realm, "DELETE", f"/realms/{realm}/users/{subject}", ok=(204, 404))
