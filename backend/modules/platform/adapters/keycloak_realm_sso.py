"""SsoIdentityAdmin'in kurum realm'i uygulaması (YT1, ADR-034 + ADR-092): kurumun kimlik sağlayıcısı kendi realm'inde.

Alan adına göre yönlendirmeyi portal yapar (`kc_idp_hint`, göç 0100). Sağlayıcı `hideOnLogin`;
parola / davetle giren üyeler sürer. Yönetim kimliği realm'i açan `hisar-provisioner` (KeycloakRealms).
İlk sağlayıcı girişi realm'de hesap açar; kuruma üyelik portalda alan adı ve kısıt denetimiyle verilir
(TenantMembership); varsayılan rol `rol:member`. Grup eşlemesi grup başına IdP eşleyicisinde (YT2 K7; portal yazar,
`RealmGroupOps`); onay sağlayıcıyı yeniden kurarken onları yeni protokol / grup talebiyle yeniden yazar.
"""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.platform.adapters.keycloak_realm_users import realm_of
from modules.platform.adapters.keycloak_realms import KeycloakRealms
from modules.platform.domain.sso import GROUP_CLAIM_KEY, idp_alias
from modules.platform.domain.sso_groups import (
    SsoLink,
    SsoRule,
    group_mappers,
    group_rules,
    is_group_mapper,
    relink,
    sso_link,
    value_rules,
)


class KeycloakRealmSso:
    def __init__(self, realms: KeycloakRealms) -> None:
        self._realms = realms

    async def _call(self, slug: str, method: str, path: str, ok: tuple[int, ...] = (200, 201, 204), **kw):
        realm = realm_of(slug)
        return await self._realms._admin(realm, method, f"/realms/{realm}{path}", ok, **kw)

    async def import_idp_config(self, slug: str, protocol: str, metadata_url: str) -> dict[str, str]:
        r = await self._call(slug, "POST", "/identity-provider/import-config", ok=(200, 400, 500),
                             json={"providerId": protocol, "fromUrl": metadata_url})
        body = r.json() if r.status_code == 200 else None  # noqa: PLR2004 DZ2 taban (ADR-094)
        if not isinstance(body, dict) or not body:
            raise AppError("sso_metadata_unreadable", 422,
                           "Sağlayıcının meta veri adresi okunamadı; adresi ve erişimi kontrol et")
        return {k: str(v) for k, v in body.items()}

    async def ensure_idp(self, slug: str, representation: dict, mappers: list[dict]) -> None:
        """`slug` = kurumun kısa adı (realm). Var olan sağlayıcı güncellenir, eşleyiciler yeniden yazılır: `mappers`
        ve var olan grup eşlemesi (kurumun Ayarlar › Gruplar'da yazdığı) yeni protokol ve grup talebiyle."""
        alias = representation["alias"]
        path = f"/identity-provider/instances/{alias}"
        current = await self._call(slug, "GET", path, ok=(200, 404))
        if current.status_code == 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
            await self._call(slug, "PUT", path, json={**current.json(), **representation,
                                                      "config": representation["config"]})
        else:
            await self._call(slug, "POST", "/identity-provider/instances", json=representation)
        existing = (await self._call(slug, "GET", f"{path}/mappers")).json()
        link = sso_link(representation)
        before = sso_link(current.json()) if current.status_code == 200 else None  # noqa: PLR2004 DZ2 taban (ADR-094)
        # Grup talebi değiştiyse onun koşulları yeni talebe geçer; başka özniteliklerin koşulları aynen (YT3 K5)
        rules = {g: relink(r, before.claim if before else None, link.claim)
                 for g, r in group_rules(existing).items()} if link else {}
        for m in existing:
            await self._call(slug, "DELETE", f"{path}/mappers/{m['id']}", ok=(204, 404))
        for m in mappers + (group_mappers(alias, link, rules) if link else []):
            await self._call(slug, "POST", f"{path}/mappers", json=m)

    async def migrate_group_map(self, slug: str, link: SsoLink, legacy: dict[str, str]) -> list[str]:
        """Geçiş (ANAYASA §15.30): YT2 öncesi canlı sağlayıcı — onaylı grup talebi kaydı eklenir, eski `idp_groups`
        özniteliğine yazan eşleyici kalkar, uygulamadaki eşleme (`legacy`: sağlayıcı değeri → grup) grup başına IdP
        eşleyicisine taşınır (grup yoksa açılır). Yeniden uygulanabilir; rapor sayı taşır, değer değil."""
        path = f"/identity-provider/instances/{idp_alias(slug)}"
        current = await self._call(slug, "GET", path, ok=(200, 404))
        if current.status_code == 404:  # noqa: PLR2004 DZ2 taban (ADR-094)
            return []
        changes, idp = [], current.json()
        if not (idp.get("config") or {}).get(GROUP_CLAIM_KEY):
            idp["config"] = {**(idp.get("config") or {}), GROUP_CLAIM_KEY: link.claim}
            await self._call(slug, "PUT", path, json=idp)
            changes.append("SSO: grup talebi kaydı")
        link = sso_link(idp) or link
        mappers = (await self._call(slug, "GET", f"{path}/mappers")).json()
        for m in mappers:
            if (m.get("config") or {}).get("user.attribute") == "idp_groups":
                await self._call(slug, "DELETE", f"{path}/mappers/{m['id']}", ok=(204, 404))
                changes.append("SSO: eski grup özniteliği eşleyicisi kalktı")
        rules = group_rules([m for m in mappers if is_group_mapper(m)])
        wanted: dict[str, set[SsoRule]] = {}
        added = 0
        for value, group in legacy.items():
            (rule,) = value_rules(link.claim, (value,))
            if rule not in rules.get(group, ()):
                wanted.setdefault(group, set(rules.get(group, ()))).add(rule)
                added += 1
        existing = {g.name for g in await self._realms.list_groups(slug)}
        for group, group_rules_ in sorted(wanted.items()):
            if group not in existing:
                await self._realms.create_group(slug, group)
                changes.append(f"grup açıldı: {group}")
            await self._realms.set_group_sso_rules(slug, group, link, tuple(sorted(group_rules_)))
        if added:
            changes.append(f"SSO grup eşlemesi taşındı: {added} değer")
        return changes

    async def remove_idp(self, slug: str, idp_alias: str) -> None:
        await self._call(slug, "DELETE", f"/identity-provider/instances/{idp_alias}", ok=(204, 404))
