"""YT3 adım 2 uçtan uca: grup ağacı gerçek Keycloak'ta (alt grup, `full.path=true` belirteçte), etkin grupların
açılması (alt grup üyesi üst gruba açılan koleksiyonu görür, kardeş grubunkini görmez), silmede tek erişim grubu
koruması ve kayıtlardaki yolların temizliği. Çalışan portal-api (Traefik), temizlik `provisioned_tenant`."""
import secrets

import pytest

from .conftest import PASSWORD
from .keycloak_helpers import realm_subject, set_password
from .test_roles_groups_live import CSRF, _sign_in

pytestmark = pytest.mark.live


async def _ids(client) -> dict[str, list[str]]:
    return {c["name"]: c["allowed_groups"] for c in (await client.get("/collections")).json()}


async def test_subgroup_member_reaches_parent_resource_and_delete_cleans_paths(provisioned_tenant):
    t = provisioned_tenant
    async with _sign_in(t["email"]) as owner:
        for body in ({"name": "canli-dep"}, {"name": "finans", "parent": "canli-dep"}, {"name": "canli-dis"}):
            r = await owner.post("/settings/groups", json=body, headers=CSRF)
            assert r.status_code == 201, r.text
        assert r.json() == {"name": "canli-dis", "parent": None, "roles": []}
        names = [g["name"] for g in (await owner.get("/settings/groups")).json()]
        assert {"canli-dep", "canli-dep/finans", "canli-dis"} <= set(names)
        open_, closed = f"ust-{secrets.token_hex(2)}", f"kardes-{secrets.token_hex(2)}"
        r = await owner.post("/collections", json={"name": open_, "allowed_groups": ["canli-dep"]}, headers=CSRF)
        assert r.status_code == 201, r.text
        open_id = r.json()["id"]
        r = await owner.post("/collections", json={"name": closed, "allowed_groups": ["canli-dis"]}, headers=CSRF)
        assert r.status_code == 201, r.text

        email = f"agac-{secrets.token_hex(3)}@canli.test"
        r = await owner.post("/users", json={"email": email, "role": "member"}, headers=CSRF)
        assert r.status_code == 201, r.text
        member_id = r.json()["id"]
        await set_password(t["slug"], await realm_subject(t["slug"], email), email, PASSWORD)
        r = await owner.put(f"/settings/groups/canli-dep/finans/members/{member_id}", headers=CSRF)
        assert r.status_code == 200 and r.json()["groups"] == ["canli-dep/finans"], r.text

    async with _sign_in(email) as member:                     # yeni belirteç: tam yol, üst yollarıyla açılır
        visible = await _ids(member)
        assert open_ in visible and closed not in visible

    async with _sign_in(t["email"]) as owner:
        r = await owner.delete("/settings/groups/canli-dep", params={"force": "true"}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (409, "group_sole_access"), r.text
        r = await owner.patch(f"/collections/{open_id}", json={"allowed_groups": ["canli-dep/finans", "canli-dis"]},
                              headers=CSRF)
        assert r.status_code == 200, r.text
        r = await owner.delete("/settings/groups/canli-dep", headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (409, "group_in_use"), r.text
        details = {d["field"]: d["issue"] for d in r.json()["error"]["details"]}
        assert (details["subgroups"], details["members"], details["collections"]) == ("1", "1", "1")
        r = await owner.delete("/settings/groups/canli-dep", params={"force": "true"}, headers=CSRF)
        assert r.status_code == 204, r.text
        names = [g["name"] for g in (await owner.get("/settings/groups")).json()]
        assert not [n for n in names if n.startswith("canli-dep")]
        assert (await _ids(owner))[open_] == ["canli-dis"]
        users = {u["id"]: u for u in (await owner.get("/users")).json()}
        assert users[member_id]["groups"] == []
