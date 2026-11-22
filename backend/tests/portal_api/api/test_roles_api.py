"""YT2 adım 5: /settings/roles, /settings/groups, /settings/permissions, /users/{id}/access — erişim haritası,
şemalar, çapraz kurum 404."""
import uuid

import pytest

from hisar_core.identity import Role
from hisar_core.permissions import Perm
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in


@pytest.fixture
def acme(world, identities):
    t = world.add_tenant("acme")
    for sub, role in (("kc-owner", Role.OWNER), ("kc-admin", Role.ADMIN), ("kc-member", Role.MEMBER)):
        world.add_user(t, sub, role=role)
        identities.roles[sub] = role.value
    return t


@pytest.fixture
def globex(world, identities):
    t = world.add_tenant("globex")
    world.add_user(t, "kc-g-owner", role=Role.OWNER)
    identities.roles["kc-g-owner"] = "owner"
    return t


async def test_permission_catalog_and_roles(client, idp, acme):
    await sign_in(client, idp, claims("kc-admin"))
    catalog = (await client.get("/settings/permissions")).json()
    chat = next(p for p in catalog if p["name"] == Perm.CHAT_USE.value)
    assert chat["module"] == "conversations" and chat["description"] and "member" in chat["system_roles"]
    roles = (await client.get("/settings/roles")).json()
    assert [r["key"] for r in roles] == ["owner", "admin", "member"] and all(r["system"] for r in roles)


async def test_owner_defines_updates_and_deletes_role(client, idp, world, acme):
    await sign_in(client, idp, claims("kc-owner"))
    body = {"key": "okur", "display_name": "Okur", "description": "Sohbet eder",
            "permissions": [Perm.CHAT_USE.value]}
    r = await client.post("/settings/roles", json=body, headers=CSRF)
    assert r.status_code == 201 and r.json() | {"permissions": None} == {
        "key": "okur", "name": "rol:k-okur", "display_name": "Okur", "description": "Sohbet eder", "system": False,
        "permissions": None}
    assert (await client.post("/settings/roles", json=body, headers=CSRF)).json()["error"]["code"] == "role_exists"
    r = await client.put("/settings/roles/okur", json={"display_name": "Okur 2", "permissions": []}, headers=CSRF)
    assert r.status_code == 200 and r.json()["permissions"] == []
    member = world.users[acme.id]["kc-member"]
    assert (await client.put(f"/settings/roles/okur/users/{member.id}", headers=CSRF)).status_code == 200
    r = await client.delete("/settings/roles/okur", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "role_in_use")
    assigned = (await client.get("/settings/roles/okur/assignments")).json()
    assert [u["email"] for u in assigned["users"]] == ["kc-member@test"] and assigned["groups"] == []
    assert (await client.delete("/settings/roles/okur", params={"force": "true"}, headers=CSRF)).status_code == 204
    r = await client.put("/settings/roles/admin", json={"display_name": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "system_role_locked")


@pytest.mark.parametrize("body", [{"key": "Büyük", "display_name": "x"}, {"key": "a", "display_name": ""},
                                  {"key": "a", "display_name": "x", "permissions": ["rol:admin"]}])
async def test_role_validation(client, idp, acme, body):
    await sign_in(client, idp, claims("kc-owner"))
    r = await client.post("/settings/roles", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")


async def test_admin_cannot_define_and_member_cannot_view(client, idp, acme):
    await sign_in(client, idp, claims("kc-admin"))
    r = await client.post("/settings/roles", json={"key": "a", "display_name": "A"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    await sign_in(client, idp, claims("kc-member"))
    for path in ("/settings/roles", "/settings/permissions", "/settings/groups"):
        assert (await client.get(path)).status_code == 403


async def test_groups_members_roles_and_access(client, idp, world, acme):
    await sign_in(client, idp, claims("kc-owner"))
    await client.post("/settings/roles", json={"key": "analiz", "display_name": "Analiz",
                                                "permissions": [Perm.ANALYTICS_VIEW.value]}, headers=CSRF)
    await sign_in(client, idp, claims("kc-admin"))
    assert (await client.post("/settings/groups", json={"name": "finans"}, headers=CSRF)).status_code == 201
    r = await client.put("/settings/groups/finans/roles", json={"roles": ["analiz"]}, headers=CSRF)
    assert r.json() == {"name": "finans", "parent": None, "roles": ["analiz"]}
    member = world.users[acme.id]["kc-member"]
    r = await client.put(f"/settings/groups/finans/members/{member.id}", headers=CSRF)
    assert r.status_code == 200 and r.json()["groups"] == ["finans"]
    assert Perm.ANALYTICS_VIEW.value in r.json()["permissions"]
    assert [u["email"] for u in (await client.get("/settings/groups/finans/members")).json()] == ["kc-member@test"]
    assert (await client.get("/settings/groups")).json() == [{"name": "finans", "parent": None, "roles": ["analiz"]}]
    access = (await client.get(f"/users/{member.id}/access")).json()
    assert {"role": "rol:k-analiz", "key": "analiz", "group": "finans", "default": False} in access["roles"]
    analytics = next(p for p in access["permissions"] if p["name"] == Perm.ANALYTICS_VIEW.value)
    assert analytics["sources"] == [{"role": "rol:k-analiz", "group": "finans", "default": False,
                                     "implied_by": None}]
    r = await client.delete("/settings/groups/finans", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "group_in_use")
    r = await client.delete(f"/settings/groups/finans/members/{member.id}", headers=CSRF)
    assert r.json()["groups"] == []
    assert (await client.delete("/settings/groups/finans", params={"force": "true"}, headers=CSRF)).status_code == 204


async def test_subgroup_paths_route_to_group_endpoints(client, idp, world, acme):
    """YT3 K4: grup adresi yol (`/settings/groups/departman/finans/...`); eylem uçları genel silmeden önce eşleşir."""
    await sign_in(client, idp, claims("kc-admin"))
    assert (await client.post("/settings/groups", json={"name": "departman"}, headers=CSRF)).status_code == 201
    r = await client.post("/settings/groups", json={"name": "finans", "parent": "departman"}, headers=CSRF)
    assert (r.status_code, r.json()) == (201, {"name": "departman/finans", "parent": "departman", "roles": []})
    r = await client.post("/settings/groups", json={"name": "a/b"}, headers=CSRF)
    assert r.status_code == 422
    member = world.users[acme.id]["kc-member"]
    r = await client.put(f"/settings/groups/departman/finans/members/{member.id}", headers=CSRF)
    assert r.json()["groups"] == ["departman/finans"]
    members = (await client.get("/settings/groups/departman/finans/members")).json()
    assert [u["email"] for u in members] == ["kc-member@test"]
    assert (await client.get("/settings/groups/departman/members")).json() == []
    assert (await client.put("/settings/groups/departman/finans/roles", json={"roles": []},
                             headers=CSRF)).json()["name"] == "departman/finans"
    r = await client.delete("/settings/groups/departman", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "group_in_use")
    details = {d["field"]: d["issue"] for d in r.json()["error"]["details"]}
    assert (details["subgroups"], details["members"]) == ("1", "1")
    assert (await client.delete("/settings/groups/departman", params={"force": "true"},
                                headers=CSRF)).status_code == 204
    assert (await client.get("/settings/groups")).json() == []
    assert world.users[acme.id]["kc-member"].groups == ()


async def test_group_writes_require_csrf(client, idp, acme):
    await sign_in(client, idp, claims("kc-admin"))
    r = await client.post("/settings/groups", json={"name": "finans"})
    assert r.json()["error"]["code"] == "csrf_required"


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/users/{id}/access"), ("PUT", "/settings/roles/okur/users/{id}"),
    ("DELETE", "/settings/roles/okur/users/{id}"), ("PUT", "/settings/groups/finans/members/{id}"),
    ("DELETE", "/settings/groups/finans/members/{id}")])
async def test_cross_tenant_user_is_404(client, idp, world, identities, acme, globex, method, path):
    """Kurum A'nın oturumuyla B'nin kullanıcısı: 404 (403 varlığı sızdırır); rol ve grup A'nın realm'inde var."""
    await sign_in(client, idp, claims("kc-owner"))
    await client.post("/settings/roles", json={"key": "okur", "display_name": "Okur"}, headers=CSRF)
    await client.post("/settings/groups", json={"name": "finans"}, headers=CSRF)
    target = world.users[globex.id]["kc-g-owner"]
    r = await client.request(method, path.format(id=target.id), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert await identities.user_groups("globex", "kc-g-owner") == ()


async def test_unknown_user_role_and_group_are_404(client, idp, acme):
    await sign_in(client, idp, claims("kc-owner"))
    assert (await client.get(f"/users/{uuid.uuid4()}/access")).status_code == 404
    assert (await client.get("/settings/roles/yok/assignments")).status_code == 404
    assert (await client.get("/settings/groups/yok/members")).json()["error"]["code"] == "group_not_found"


async def test_group_sso_mapping(client, idp, world, identities, acme):
    """YT2 K7: grubun SSO eşlemesi — canlı SSO yokken okunur ama yazılamaz; yazınca Keycloak'a (sahte) gider; üye
    göremez."""
    from modules.platform.domain.sso import Protocol, Provider, SsoConfig, SsoStatus
    from modules.platform.domain.sso_groups import SsoLink
    await sign_in(client, idp, claims("kc-admin"))
    await client.post("/settings/groups", json={"name": "finans"}, headers=CSRF)
    assert (await client.get("/settings/groups/finans/sso")).json() == {"available": False, "claim": None,
                                                                        "values": [], "max_values": 20,
                                                                        "rules": [], "max_conditions": 5}
    r = await client.put("/settings/groups/finans/sso", json={"values": ["Finans"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "sso_not_live")
    world.sso[acme.id] = (SsoConfig(Protocol.OIDC, Provider.ENTRA, "https://login.example.com", "app", False,
                                    "acme.com.tr", "tok", None, "email", "groups", SsoStatus.APPROVED, live=True), None)
    identities.sso_links["acme"] = SsoLink(Protocol.OIDC, "groups")
    r = await client.put("/settings/groups/finans/sso", json={"values": ["Finans", "abc"]}, headers=CSRF)
    as_rules = [{"conditions": [{"claim": "groups", "value": v}]} for v in ("Finans", "abc")]
    assert r.status_code == 200 and r.json() == {"available": True, "claim": "groups", "values": ["Finans", "abc"],
                                                 "max_values": 20, "rules": as_rules, "max_conditions": 5}
    # YT3 K5: öznitelik kuralı (VE, joker); `values` onu silmez
    rule = {"conditions": [{"claim": "department", "value": "Finans*"}, {"claim": "office", "value": "İstanbul"}]}
    r = await client.put("/settings/groups/finans/sso", json={"rules": [rule]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["rules"] == [rule] and r.json()["values"] == []
    r = await client.put("/settings/groups/finans/sso", json={"values": ["abc"]}, headers=CSRF)
    assert r.json()["rules"] == [rule, as_rules[1]]
    r = await client.put("/settings/groups/finans/sso", json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    assert (await client.put("/settings/groups/finans/sso", json={"values": ["x"]})).status_code == 403   # CSRF
    assert (await client.get("/settings/groups/yok/sso")).json()["error"]["code"] == "group_not_found"
    await sign_in(client, idp, claims("kc-member"))
    assert (await client.get("/settings/groups/finans/sso")).status_code == 403
