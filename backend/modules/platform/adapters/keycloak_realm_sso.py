"""SsoIdentityAdmin'in kurum realm'i uygulaması (YT1, ADR-034 + ADR-092): kurumun kimlik sağlayıcısı kendi realm'inde.

Organizasyon yok: alan adına göre yönlendirmeyi portal yapar (`kc_idp_hint`, göç 0100). Sağlayıcı `hideOnLogin`;
parola / davetle giren üyeler sürer. Yönetim kimliği realm'i açan `hisar-provisioner` (KeycloakRealms).
İlk sağlayıcı girişi realm'de hesap açar; kuruma üyelik portalda alan adı ve kısıt denetimiyle verilir
(TenantMembership); varsayılan rol `rol:member`.
"""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.platform.adapters.keycloak_realm_users import realm_of
from modules.platform.adapters.keycloak_realms import KeycloakRealms


class KeycloakRealmSso:
    def __init__(self, realms: KeycloakRealms) -> None:
        self._realms = realms

    async def _call(self, slug: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204), **kw):
        realm = realm_of(slug)
        return await self._realms._admin(realm, method, f"/realms/{realm}{path}", ok, **kw)

    async def import_idp_config(self, slug: str, protocol: str, metadata_url: str) -> dict[str, str]:
        r = await self._call(slug, "POST", "/identity-provider/import-config", ok=(200, 400, 500),
                             json={"providerId": protocol, "fromUrl": metadata_url})
        body = r.json() if r.status_code == 200 else None
        if not isinstance(body, dict) or not body:
            raise AppError("sso_metadata_unreadable", 422,
                           "Sağlayıcının meta veri adresi okunamadı; adresi ve erişimi kontrol et")
        return {k: str(v) for k, v in body.items()}

    async def ensure_idp(self, org_alias: str, representation: dict, mappers: list[dict], domain: str) -> None:
        """`org_alias` = kurumun kısa adı (realm). Var olan sağlayıcı güncellenir, eşleyiciler yeniden yazılır."""
        slug, alias = org_alias, representation["alias"]
        path = f"/identity-provider/instances/{alias}"
        current = await self._call(slug, "GET", path, ok=(200, 404))
        if current.status_code == 200:
            await self._call(slug, "PUT", path, json={**current.json(), **representation,
                                                      "config": representation["config"]})
        else:
            await self._call(slug, "POST", "/identity-provider/instances", json=representation)
        for m in (await self._call(slug, "GET", f"{path}/mappers")).json():
            await self._call(slug, "DELETE", f"{path}/mappers/{m['id']}", ok=(204, 404))
        for m in mappers:
            await self._call(slug, "POST", f"{path}/mappers", json=m)

    async def remove_idp(self, org_alias: str, idp_alias: str, domain: str) -> None:
        await self._call(org_alias, "DELETE", f"/identity-provider/instances/{idp_alias}", ok=(204, 404))
