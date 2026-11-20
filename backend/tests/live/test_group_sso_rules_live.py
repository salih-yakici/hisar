"""YT3 adım 3 canlı: SSO öznitelik kuralının Keycloak eşleyicisi gerçek Keycloak'ta kurulur, okunur, silinir. Grup
ağacı portal API'siyle (sahip oturumu), kurum sağlayıcısı master yöneticisiyle (operatör onayının yerine; kimlik
doğrulaması yapılmaz). Eşleyici biçimi `domain/sso.py` (`group_mappers` / `group_rules`): Keycloak alt grup yolunu
çözer, jokerli kuralın düzenli ifade ayarını ve VE'li çiftleri olduğu gibi saklar. Temizlik `provisioned_tenant`."""
import pytest

from hisar_core.org_token import realm_of_slug
from modules.platform.domain.sso import GROUP_CLAIM_KEY, Protocol, idp_alias
from modules.platform.domain.sso_groups import (
    SsoCondition,
    SsoLink,
    group_mappers,
    group_rules,
    is_group_mapper,
    value_rules,
)

from .keycloak_helpers import admin_client
from .test_roles_groups_live import CSRF, _sign_in

pytestmark = pytest.mark.live


async def test_attribute_rule_mapper_round_trips_in_keycloak(provisioned_tenant):
    t = provisioned_tenant
    async with _sign_in(t["email"]) as owner:
        for body in ({"name": "canli-satis"}, {"name": "istanbul", "parent": "canli-satis"}):
            assert (await owner.post("/settings/groups", json=body, headers=CSRF)).status_code == 201
    alias, link = idp_alias(t["slug"]), SsoLink(Protocol.OIDC, "groups")
    rules = {"canli-satis/istanbul": ((SsoCondition("department", "Satış"), SsoCondition("office", "İstanbul*")),
                                      *value_rules("groups", ("abc-1",)))}
    admin = await admin_client(realm_of_slug(t["slug"]))
    try:
        r = await admin.post("/identity-provider/instances", json={
            "alias": alias, "providerId": "oidc", "enabled": False,
            "config": {"clientId": "canli", "clientSecret": "canli", "authorizationUrl": "https://idp.canli.test/a",
                       "tokenUrl": "https://idp.canli.test/t", "syncMode": "FORCE", GROUP_CLAIM_KEY: link.claim}})
        assert r.status_code == 201, r.text
        path = f"/identity-provider/instances/{alias}/mappers"
        for mapper in group_mappers(alias, link, rules):
            r = await admin.post(path, json=mapper)
            assert r.status_code == 201, r.text
        stored = (await admin.get(path)).json()
        assert group_rules(stored) == rules
        wild = next(m for m in stored if "department" in m["config"]["claims"])
        assert wild["config"]["are.claim.values.regex"] == "true" and wild["config"]["group"] == "/canli-satis/istanbul"
        for m in stored:
            if is_group_mapper(m):
                assert (await admin.delete(f"{path}/{m['id']}")).status_code == 204
        assert group_rules((await admin.get(path)).json()) == {}
    finally:
        await admin.delete(f"/identity-provider/instances/{alias}")
        await admin.aclose()
