"""HTTP sözleşmesi: kurum SSO sihirbazı (ADR-034) — sahibi kurar, yöneticisi görür, üye göremez; sır hiç dönmez."""
from hisar_core.identity import Role

from ..fakes import claims
from .conftest import CSRF, sign_in

BODY = {"protocol": "oidc", "provider": "entra",
        "metadata_url": "https://login.microsoftonline.com/abc/v2.0/.well-known/openid-configuration",
        "client_id": "app-1", "client_secret": "cok-gizli", "domain": "acme.com.tr"}


async def test_wizard_flow_and_roles(client, idp, world, txt):
    t = world.add_tenant("acme")
    world.add_user(t, "sahip", role=Role.OWNER)
    world.add_user(t, "yon", role=Role.ADMIN)
    world.add_user(t, "uye", role=Role.MEMBER)

    await sign_in(client, idp, claims("uye", "acme"))
    assert (await client.get("/tenants/me/sso")).status_code == 403

    await sign_in(client, idp, claims("yon", "acme"))
    r = await client.get("/tenants/me/sso")
    assert r.status_code == 200 and r.json()["status"] == "none"
    assert r.json()["service_provider"]["redirect_uri"].endswith("/realms/hisar/broker/sso-acme/endpoint")
    assert r.json()["claim_defaults"]["saml/adfs"]["group"].endswith("/Group")
    assert (await client.put("/tenants/me/sso", json=BODY, headers=CSRF)).status_code == 403   # yalnızca sahip

    await sign_in(client, idp, claims("sahip", "acme"))
    assert (await client.put("/tenants/me/sso", json=BODY)).status_code == 403                  # CSRF
    r = await client.put("/tenants/me/sso", json=BODY, headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "cok-gizli" not in r.text and body["config"]["has_secret"] and body["status"] == "draft"
    assert body["dns_name"] == "_hisar-sso.acme.com.tr" and body["dns_value"].startswith("hisar-sso=")

    r = await client.post("/tenants/me/sso/verify-domain", headers=CSRF)
    assert r.status_code == 409 and r.json()["error"]["code"] == "sso_dns_not_found"
    txt.records[body["dns_name"]] = [body["dns_value"]]
    assert (await client.post("/tenants/me/sso/verify-domain", headers=CSRF)).json()["config"]["domain_verified"]
    r = await client.post("/tenants/me/sso/submit", headers=CSRF)
    assert r.json()["status"] == "submitted"

    await sign_in(client, idp, claims("yon", "acme"))
    r = await client.put("/tenants/me/sso/groups", json={"group_map": {"Finans": "finans"}}, headers=CSRF)
    assert r.status_code == 200 and r.json()["config"]["group_map"] == {"Finans": "finans"}
    r = await client.put("/tenants/me/sso/enabled", json={"enabled": False}, headers=CSRF)
    assert r.status_code == 403                                                                   # yalnızca sahip

    await sign_in(client, idp, claims("sahip", "acme"))
    r = await client.put("/tenants/me/sso/enabled", json={"enabled": False}, headers=CSRF)
    assert r.json()["error"]["code"] == "sso_not_live"
    assert (await client.delete("/tenants/me/sso", headers=CSRF)).status_code == 204
    assert (await client.get("/tenants/me/sso")).json()["status"] == "none"
    assert {a for _, a, _, _ in world.audit} >= {"sso.saved", "sso.domain_verified", "sso.submitted",
                                                  "sso.groups_changed", "sso.withdrawn"}
