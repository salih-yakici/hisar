"""Kurum realm'leri (YT1, ADR-092): kurum başına Keycloak realm'i şablondan açılır ve eşitlenir.

Kimlik: master realm'de yalnızca `create-realm` yetkili `hisar-provisioner` servis hesabı; Keycloak realm'i açan
hesabı o realm'in yöneticisi yapar, böylece bu kimlik yalnızca kendi açtığı kurum realm'lerini yönetir (`hisar`,
`hisar-ops`, `master` 403 — ölçüldü). İstemci kimliği kasada imzalı JWT (private_key_jwt, `ops-provisioner`
anahtarı); saklanan sır yok. Şablon `infra/keycloak/tenant-realm.json`; izin rolleri ve sistem rolleri (bileşik)
`hisar_core/permissions.py` kataloğundan. Eşitleme yeniden uygulanabilir: eksik olanı ekler, katalogdan çıkan izni
sistem rollerinden çıkarır; kurumun kendi rollerine dokunmaz.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import AppError
from hisar_core.permissions import CATALOG, SYSTEM_ROLES
from modules.platform.adapters.keycloak_realm_groups import RealmGroupOps
from modules.platform.adapters.keycloak_realm_roles import RealmRoleOps
from modules.platform.adapters.keycloak_realm_users import PORTAL_CLIENT, SYSTEM_ROLE_PREFIX, realm_of
from modules.platform.domain.roles import TenantRole

log = logging.getLogger(__name__)
ADMIN_CLIENT = "hisar-realm-admin"
# Kurum yönetim istemcisinin bu realm'deki yetkisi (realm-management istemci rolleri; Keycloak 26 yönetim yetkileri):
# - manage-users: kullanıcı, grup (aç, sil, üyelik) ve rol ataması — Keycloak'ta grup yönetimi kullanıcı yönetimi
#   yetkisine bağlı; kullanıcıya / gruba rol eşlemek de (yönetim rolleri hariç: onları eşlemek için sahip olmak gerekir)
# - view-users, query-users, query-groups: kişi ve grup okuma, grup üyeleri, kişinin etkin rolleri
# - view-clients: hisar-portal istemci rollerini ve bileşik içeriklerini okuma
# - manage-clients (YT2): kurum rolü = hisar-portal'da bileşik istemci rolü; istemci rolü açma / düzenleme / silme ve
#   bileşik içeriği Keycloak'ta istemci yönetimi yetkisi ister (rol yönetimi istemcinin yapılandırmasıdır). Daha dar
#   bir yerleşik rol yok; yetki yalnızca bu realm'de, kimlik kasada imzalı JWT, kurallar (YT2 K4) portal katmanında.
# - manage-identity-providers (YT2 K7): SSO grup eşlemesi = kurum sağlayıcısında IdP eşleyicisi. Keycloak 26.7.5'te
#   eşleyici ekleme / güncelleme / silme `requireManageIdentityProviders` (IdentityProviderResource), okuma
#   `requireViewIdentityProviders`; manage rolü view'i kapsar (fgap/RealmPermissions.canViewIdentityProvidersDefault).
#   Eşleyiciye yazan daha dar bir yerleşik rol yok; ince taneli yetki (FGAP v2) kaynak türleri kullanıcı, grup,
#   istemci, rol — sağlayıcı değil. Sağlayıcının kendisini kurmak / değiştirmek yine operatör onayıyla ops-api'de
#   (`hisar-provisioner`); portal adaptörü yalnızca grup eşleyicilerine yazar (`RealmGroupOps.set_group_sso_values`).
ADMIN_CLIENT_ROLES = ("manage-users", "view-users", "query-users", "query-groups", "view-clients", "manage-clients",
                      "manage-identity-providers")
OPTIONAL_PROFILE = ("firstName", "lastName")
_UNAVAILABLE = ("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")


def system_roles() -> dict[str, list[str]]:
    """Sistem bileşik rolleri → içerdikleri izin rolleri (katalogdan)."""
    return {f"{SYSTEM_ROLE_PREFIX}{r}": sorted(p.value for p, info in CATALOG.items() if r in info.roles)
            for r in SYSTEM_ROLES}


def render(template: dict, values: dict[str, Any]) -> dict:
    """`{{ad}}` alanlarını doldurur: değerin tamamıysa türüyle (liste, sözlük), metnin içindeyse dizgi olarak."""
    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items() if not k.startswith("_")}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, str):
            for key, value in values.items():
                token = "{{" + key + "}}"
                if node == token:
                    return value
                if token in node:
                    node = node.replace(token, value if isinstance(value, str) else json.dumps(value))
        return node
    return walk(template)


class KeycloakRealms(RealmGroupOps, RealmRoleOps):
    """TenantRealms ve RealmGroupSync (grupların taşınması, YT2 §5.4), hazır rollerin açılışı (RS) —
    `hisar-provisioner` kimliğiyle."""

    def __init__(self, client: httpx.AsyncClient, *, internal_url: str, public_url: str, template: Path,
                 sign_assertion: Callable[[dict], Awaitable[str]], portal_jwks: Callable[[], dict],
                 portal_url: str, backchannel_logout: str, smtp: dict | None = None,
                 provisioner: str = "hisar-provisioner") -> None:
        self._http, self._base, self._public = client, internal_url.rstrip("/"), public_url.rstrip("/")
        self._template = json.loads(template.read_text(encoding="utf-8"))
        self._sign, self._jwks = sign_assertion, portal_jwks
        self._portal, self._logout, self._smtp, self._provisioner = portal_url.rstrip("/"), backchannel_logout, smtp, \
            provisioner
        self._token, self._expires = "", 0.0
        self._portal_jwks: str | None = None

    # --- kimlik --------------------------------------------------------------------------------------------------
    async def _access_token(self) -> str:
        if self._token and time.monotonic() < self._expires - 30:
            return self._token
        endpoint = f"{self._base}/realms/master/protocol/openid-connect/token"
        now = int(time.time())
        # aud: Keycloak'ın genel adresiyle realm yayımcısı (iç adres reddedilir — ölçüldü)
        assertion = await self._sign({"iss": self._provisioner, "sub": self._provisioner,
                                      "aud": f"{self._public}/realms/master",
                                      "jti": str(uuid.uuid4()), "iat": now, "exp": now + 60})
        try:
            r = await self._http.post(endpoint, data={
                "grant_type": "client_credentials", "client_id": self._provisioner,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": assertion})
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code != 200:
            log.warning("keycloak.provisioner_token_failed", extra={"status": r.status_code})
            raise AppError(*_UNAVAILABLE)
        body = r.json()
        self._token, self._expires = body["access_token"], time.monotonic() + float(body.get("expires_in", 60))
        return self._token

    async def _call(self, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204), **kw) -> httpx.Response:
        headers = {"Authorization": f"Bearer {await self._access_token()}"}
        try:
            r = await self._http.request(method, f"{self._base}/admin{path}", headers=headers, **kw)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code not in ok:
            log.warning("keycloak.realm_call_failed", extra={"method": method, "path": path.split("?")[0],
                                                              "status": r.status_code})
            raise AppError(*_UNAVAILABLE)
        return r

    async def _admin(self, realm: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204),
                     **kw) -> httpx.Response:
        """RealmUserOps'un yönetim çağrısı: provisioner kendi açtığı bütün kurum realm'lerini yönetir (kurulum,
        taşıma, uzlaştırma — ops)."""
        return await self._call(method, path, ok, **kw)

    # --- realm ---------------------------------------------------------------------------------------------------
    def desired(self, slug: str, tenant_id: UUID, display_name: str) -> dict:
        rep = render(self._template, {
            "realm": realm_of(slug), "display_name": display_name, "tenant_id": str(tenant_id),
            "redirect_uris": [f"{self._portal}/api/auth/callback", f"{self._portal}/api/auth/login"],
            "post_logout": f"{self._portal}/*", "backchannel_logout": self._logout,
            "portal_jwks": self._jwks_json()})
        if self._smtp:
            rep["smtpServer"] = self._smtp
        return rep

    def _jwks_json(self) -> str:
        """Portalın açık anahtarları nesne başına bir kez okunur (toplu eşitlemede realm başına kasa okuması yok)."""
        if self._portal_jwks is None:
            self._portal_jwks = json.dumps(self._jwks(), separators=(",", ":"))
        return self._portal_jwks

    async def exists(self, slug: str) -> bool:
        r = await self._call("GET", f"/realms/{realm_of(slug)}", ok=(200, 404, 403))
        return r.status_code == 200

    async def ensure(self, slug: str, tenant_id: UUID, display_name: str) -> list[str]:
        """Realm yoksa açar; her durumda eşitler. Yapılan değişikliklerin listesi döner (değer yok)."""
        rep = self.desired(slug, tenant_id, display_name)
        changes: list[str] = []
        if not await self.exists(slug):
            await self._call("POST", "/realms", json={k: v for k, v in rep.items() if k != "clients"})
            changes.append(f"realm açıldı: {rep['realm']}")
        return changes + await self._sync(rep)

    async def _sync(self, rep: dict) -> list[str]:
        realm, changes = rep["realm"], []
        # Realm öznitelikleri birleştirilir: şablondakiler yazılır, şablonda olmayanlar (ör. hazır rol işareti) kalır
        current = (await self._call("GET", f"/realms/{realm}")).json().get("attributes") or {}
        body = {k: v for k, v in rep.items() if k != "clients"}
        body["attributes"] = {**current, **rep.get("attributes", {})}
        await self._call("PUT", f"/realms/{realm}", json=body)
        clients = {c["clientId"]: c for c in (await self._call("GET", f"/realms/{realm}/clients")).json()}
        for wanted in rep["clients"]:
            current = clients.get(wanted["clientId"])
            if current is None:
                await self._call("POST", f"/realms/{realm}/clients", json=wanted)
                changes.append(f"istemci: {wanted['clientId']}")
            else:
                merged = {**current, **{k: v for k, v in wanted.items() if k != "protocolMappers"},
                          "attributes": {**current.get("attributes", {}), **wanted.get("attributes", {})}}
                await self._call("PUT", f"/realms/{realm}/clients/{current['id']}", json=merged)
                if "protocolMappers" in wanted:
                    changes += await self._sync_mappers(realm, current["id"], wanted)
        changes += await self._sync_roles(realm)
        changes += await self._sync_admin_client(realm)
        changes += await self._sync_profile(realm)
        return changes

    async def seed_roles(self, slug: str, roles: tuple[TenantRole, ...], marker: str, version: str) -> list[str]:
        """Hazır rolleri bir kez açar (RS): realm'de `marker` özniteliği varsa hiçbir şey yapmaz; yoksa kurumda adı
        olmayan rolleri açar (aynı adlı kurum rolüne dokunmaz), sonra işareti yazar. Açılan rol adları döner."""
        realm = realm_of(slug)
        attributes = (await self._call("GET", f"/realms/{realm}")).json().get("attributes") or {}
        if marker in attributes:
            return []
        existing = {r.name for r in await self.list_roles(slug)}
        created = [r.name for r in roles if r.name not in existing]
        for role in roles:
            if role.name in created:
                await self.create_role(slug, role)
        await self._call("PUT", f"/realms/{realm}",
                         json={"realm": realm, "attributes": {**attributes, marker: version}})
        return created

    async def _sync_mappers(self, realm: str, cid: str, wanted: dict) -> list[str]:
        """İstemcinin eşleyicileri şablondakiler (adla eşlenir): eksik eklenir, şablondan çıkan silinir (ör. YT2 K7'de
        `idp_groups`), türü ya da şablondaki ayarı farklı olan şablona döner (ör. YT3 K4: `groups` eşleyicisi
        `full.path=true`; şablonda olmayan ayar anahtarına dokunulmaz)."""
        path, changes = f"/realms/{realm}/clients/{cid}/protocol-mappers/models", []
        have = {m["name"]: m for m in (await self._call("GET", path)).json()}
        names = {m["name"] for m in wanted["protocolMappers"]}
        for mapper in wanted["protocolMappers"]:
            current = have.get(mapper["name"])
            if current is None:
                await self._call("POST", path, json=mapper)
                changes.append(f"eşleyici: {wanted['clientId']}/{mapper['name']}")
            elif _mapper_drift(current, mapper):
                config = {**(current.get("config") or {}), **mapper.get("config", {})}
                await self._call("PUT", f"{path}/{current['id']}", json={**mapper, "id": current["id"],
                                                                         "config": config})
                changes.append(f"eşleyici güncellendi: {wanted['clientId']}/{mapper['name']}")
        for name, mapper in have.items():
            if name not in names:
                await self._call("DELETE", f"{path}/{mapper['id']}", ok=(204, 404))
                changes.append(f"eşleyici kalktı: {wanted['clientId']}/{name}")
        return changes

    async def _sync_profile(self, realm: str) -> list[str]:
        """Ad ve soyad zorunlu değil: kurulumda ve davette yalnızca e-posta bilinir; zorunlu olunca ilk girişte
        Keycloak profil formu çıkar (ölçüldü). Tanımsız öznitelikler yalnızca yöneticiye görünür (ADMIN_VIEW): kullanıcı
        hesap konsolunda kendi özniteliklerini değiştiremez (ADR-034)."""
        path = f"/realms/{realm}/users/profile"
        config = (await self._call("GET", path)).json()
        changes = []
        if any(a.get("name") in OPTIONAL_PROFILE and a.get("required") for a in config.get("attributes", [])):
            for attr in config.get("attributes", []):
                if attr.get("name") in OPTIONAL_PROFILE:
                    attr.pop("required", None)
            changes.append("profil: ad / soyad isteğe bağlı")
        if config.get("unmanagedAttributePolicy") != "ADMIN_VIEW":
            config["unmanagedAttributePolicy"] = "ADMIN_VIEW"
            changes.append("profil: tanımsız öznitelik yalnızca yöneticiye")
        if changes:
            await self._call("PUT", path, json=config)
        return changes

    async def _client_id(self, realm: str, client_id: str) -> str:
        found = (await self._call("GET", f"/realms/{realm}/clients", params={"clientId": client_id})).json()
        if not found:
            raise AppError(*_UNAVAILABLE)
        return found[0]["id"]

    async def _sync_roles(self, realm: str) -> list[str]:
        cid, changes = await self._client_id(realm, PORTAL_CLIENT), []
        roles = {r["name"]: r for r in (await self._call("GET", f"/realms/{realm}/clients/{cid}/roles")).json()}
        for perm, info in CATALOG.items():
            if perm.value not in roles:
                await self._call("POST", f"/realms/{realm}/clients/{cid}/roles",
                                 json={"name": perm.value, "description": info.description})
                changes.append(f"izin: {perm.value}")
        for name in system_roles():
            if name not in roles:
                await self._call("POST", f"/realms/{realm}/clients/{cid}/roles",
                                 json={"name": name, "description": "Sistem rolü (Fabreon)", "composite": True})
                changes.append(f"sistem rolü: {name}")
        roles = {r["name"]: r for r in (await self._call("GET", f"/realms/{realm}/clients/{cid}/roles")).json()}
        for name, perms in system_roles().items():
            path = f"/realms/{realm}/clients/{cid}/roles/{name}/composites"
            have = {r["name"] for r in (await self._call("GET", path)).json()}
            add = [roles[p] for p in perms if p not in have]
            drop = [roles[p] for p in have - set(perms) if p in roles and not p.startswith(SYSTEM_ROLE_PREFIX)]
            if add:
                await self._call("POST", path, json=add)
            if drop:
                await self._call("DELETE", path, json=drop)
            if add or drop:
                changes.append(f"{name}: +{len(add)} -{len(drop)}")
        # Varsayılan rol (SSO'yla katılan, davetsiz gelen): ilk kurulumda rol:member; kurum kendi rolünü varsayılan
        # yaptıysa (YT2, ör. misafir) eşitleme ona dokunmaz — yalnızca hiç `rol:*` varsayılan yoksa ekler
        default = f"default-roles-{realm}"
        dpath = f"/realms/{realm}/roles/{default}/composites"
        if not any(r["name"].startswith(SYSTEM_ROLE_PREFIX) for r in (await self._call("GET", dpath)).json()):
            await self._call("POST", dpath, json=[roles[f"{SYSTEM_ROLE_PREFIX}member"]])
            changes.append("varsayılan rol: rol:member")
        return changes

    async def _sync_admin_client(self, realm: str) -> list[str]:
        cid = await self._client_id(realm, ADMIN_CLIENT)
        sa = (await self._call("GET", f"/realms/{realm}/clients/{cid}/service-account-user")).json()["id"]
        rm = await self._client_id(realm, "realm-management")
        available = {r["name"]: r for r in (await self._call("GET", f"/realms/{realm}/clients/{rm}/roles")).json()}
        path = f"/realms/{realm}/users/{sa}/role-mappings/clients/{rm}"
        have = {r["name"] for r in (await self._call("GET", path)).json()}
        add = [available[n] for n in ADMIN_CLIENT_ROLES if n not in have and n in available]
        if add:
            await self._call("POST", path, json=add)
            return [f"yönetim istemcisi: +{len(add)}"]
        return []

    async def delete(self, slug: str) -> None:
        await self._call("DELETE", f"/realms/{realm_of(slug)}", ok=(204, 404))


def _mapper_drift(current: dict, wanted: dict) -> bool:
    """Var olan eşleyici şablondakinden farklı mı: tür, protokol ya da şablondaki ayar değerlerinden biri."""
    config = current.get("config") or {}
    return (current.get("protocolMapper") != wanted.get("protocolMapper")
            or current.get("protocol") != wanted.get("protocol")
            or any(config.get(k) != v for k, v in wanted.get("config", {}).items()))
