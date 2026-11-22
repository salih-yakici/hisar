"""EG adım 2 — GET /settings/access-history: rol ve yetki olayları yeniden eskiye; kişi / rol / grup süzgeci, imleç;
yalnızca rol / yetki olayları; roles.view kapısı; başka kurumun kaydı görünmez."""
import pytest

from hisar_core.identity import Role
from hisar_core.permissions import Perm
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in


@pytest.fixture
def acme(world, identities):
    t = world.add_tenant("acme")
    for sub, role in (("kc-owner", Role.OWNER), ("kc-member", Role.MEMBER)):
        world.add_user(t, sub, role=role)
        identities.roles[sub] = role.value
    return t


async def test_history_lists_grants_with_gained_permissions_and_filters(client, idp, world, identities, acme):
    await sign_in(client, idp, claims("kc-owner"))
    body = {"key": "tasarim", "display_name": "Tasarım", "permissions": [Perm.ASSISTANTS_MANAGE.value]}
    assert (await client.post("/settings/roles", json=body, headers=CSRF)).status_code == 201
    member, owner = world.users[acme.id]["kc-member"], world.users[acme.id]["kc-owner"]
    assert (await client.put(f"/settings/roles/tasarim/users/{member.id}", headers=CSRF)).status_code == 200
    world.audit.append((acme.id, "api_key.created", None, {}))          # rol / yetki dışı: dönmez

    events = (await client.get("/settings/access-history")).json()
    assert [e["action"] for e in events][:3] == ["role.granted", "user.access_changed", "role.created"]
    granted, changed = events[0], events[1]
    assert granted["target"] == {"id": str(member.id), "email": "kc-member@test"} and granted["via"] == "rol:k-tasarim"
    assert granted["actor"]["email"] == "kc-owner@test"
    assert changed["cause"] == "role.granted" and Perm.ASSISTANTS_MANAGE.value in changed["permissions_added"]
    assert changed["target"]["id"] == str(member.id) and changed["actor"]["id"] == str(owner.id)

    mine = (await client.get("/settings/access-history", params={"user": str(member.id)})).json()
    assert {e["action"] for e in mine} == {"role.granted", "user.access_changed"}
    by_role = (await client.get("/settings/access-history", params={"role": "tasarim"})).json()
    assert {e["action"] for e in by_role} == {"role.granted", "user.access_changed", "role.created"}
    page = (await client.get("/settings/access-history", params={"limit": 1})).json()
    rest = (await client.get("/settings/access-history", params={"before": page[0]["id"]})).json()
    assert len(page) == 1 and rest[0]["id"] < page[0]["id"]


async def test_history_needs_roles_view_and_is_tenant_scoped(client, idp, world, identities, acme):
    await sign_in(client, idp, claims("kc-member"))
    r = await client.get("/settings/access-history")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    other = world.add_tenant("globex")
    world.add_user(other, "kc-g-owner", role=Role.OWNER)
    identities.roles["kc-g-owner"] = "owner"
    world.audit.append((acme.id, "role.created", "rol:k-gizli", {"by": "kc-owner"}))
    await sign_in(client, idp, claims("kc-g-owner"))
    assert all(e["via"] != "rol:k-gizli" for e in (await client.get("/settings/access-history")).json())
