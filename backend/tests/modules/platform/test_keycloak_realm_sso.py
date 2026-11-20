"""YT2 K7: kurum sağlayıcısının onayı grup eşlemesini korur ve YT2 öncesi eşleme Keycloak'a taşınır (MockTransport,
Keycloak yönetim API'sinin biçimiyle; sahte Keycloak `test_keycloak_realm_access.FakeKeycloak`)."""
import json

import httpx
import pytest

from modules.platform.adapters.keycloak_realm_sso import KeycloakRealmSso
from modules.platform.adapters.keycloak_realms import KeycloakRealms
from modules.platform.domain.sso import Protocol, Provider, SsoConfig, SsoStatus, idp_mappers, idp_representation
from modules.platform.domain.sso_groups import SsoCondition, SsoLink, value_rules
from tests.modules.platform.test_keycloak_realm_access import FakeKeycloak
from tests.modules.platform.test_keycloak_realms import TEMPLATE


@pytest.fixture
def kc():
    return FakeKeycloak()


@pytest.fixture
def sso(kc):
    async def sign(claims):
        return "imzali"
    realms = KeycloakRealms(httpx.AsyncClient(transport=httpx.MockTransport(kc)), internal_url="http://kc:8080",
                            public_url="http://kc.test", template=TEMPLATE, sign_assertion=sign,
                            portal_jwks=lambda: {"keys": []}, portal_url="https://portal.test",
                            backchannel_logout="http://portal-api/bl")
    return KeycloakRealmSso(realms)


def _cfg(protocol: Protocol, claim: str) -> SsoConfig:
    return SsoConfig(protocol, Provider.OTHER, "https://idp.example.com/meta", "app" if protocol == "oidc" else None,
                     False, "acme.com.tr", "tok", None, "email", claim, SsoStatus.SUBMITTED)


def _group_mappers(kc) -> list[dict]:
    return sorted((m for m in kc.idp_mappers.values() if m["name"] != "email"), key=lambda m: m["name"])


async def test_reapproval_rewrites_group_mappers_with_new_protocol_and_claim(sso, kc):
    cfg = _cfg(Protocol.OIDC, "groups")
    await sso.ensure_idp("acme", idp_representation("acme", "Acme", cfg, {}, "s"), idp_mappers("acme", cfg))
    assert kc.idp["config"]["hisar.groupClaim"] == "groups"
    await sso._realms.set_group_sso_rules("acme", "finans", SsoLink(Protocol.OIDC, "groups"), (
        (SsoCondition("groups", "Finans"),), (SsoCondition("department", "Fin*"), SsoCondition("groups", "x"))))
    # kurum SAML'a geçti, grup özniteliği değişti; operatör yeniden onayladı
    cfg = _cfg(Protocol.SAML, "http://schemas.xmlsoap.org/claims/Group")
    await sso.ensure_idp("acme", idp_representation("acme", "Acme", cfg, {}, None), idp_mappers("acme", cfg))
    # grup talebinin koşulları yeni özniteliğe geçer, başka özniteliğin koşulu (department) aynen kalır
    group = "http://schemas.xmlsoap.org/claims/Group"
    attr, m = sorted(_group_mappers(kc), key=lambda x: len(json.loads(x["config"]["attributes"])), reverse=True)
    assert m["identityProviderMapper"] == "saml-advanced-group-idp-mapper" and m["config"]["group"] == "/finans"
    assert json.loads(m["config"]["attributes"]) == [{"key": group, "value": "Finans"}]
    assert json.loads(attr["config"]["attributes"]) == [{"key": "department", "value": "Fin.*"},
                                                        {"key": group, "value": "x"}]
    assert attr["config"]["are.attribute.values.regex"] == "true"
    assert [x["name"] for x in kc.idp_mappers.values()].count("email") == 1


async def test_legacy_group_map_moves_to_keycloak_and_is_rerunnable(sso, kc):
    """YT2 öncesi canlı sağlayıcı: grup talebi kaydı yok, `idp_groups` özniteliği eşleyicisi var, eşleme uygulamada."""
    kc.idp = {"alias": "sso-acme", "providerId": "oidc", "config": {"clientId": "app"}}
    kc.idp_mappers["old"] = {"id": "old", "name": "groups", "identityProviderMapper": "oidc-user-attribute-idp-mapper",
                             "config": {"claim": "grp", "user.attribute": "idp_groups"}}
    link = SsoLink(Protocol.OIDC, "grp")
    changes = await sso.migrate_group_map("acme", link, {"Finans": "finans", "HR": "ik", "Fin-2": "finans"})
    assert changes == ["SSO: grup talebi kaydı", "SSO: eski grup özniteliği eşleyicisi kalktı", "grup açıldı: finans",
                       "grup açıldı: ik", "SSO grup eşlemesi taşındı: 3 değer"]
    assert kc.idp["config"] == {"clientId": "app", "hisar.groupClaim": "grp"}
    assert "old" not in kc.idp_mappers
    assert await sso._realms.group_sso_rules("acme", "finans") == value_rules("grp", ("Fin-2", "Finans"))
    assert await sso.migrate_group_map("acme", link, {"Finans": "finans"}) == []
    kc.idp = None
    assert await sso.migrate_group_map("acme", link, {"Finans": "finans"}) == []      # sağlayıcı Keycloak'ta yok
