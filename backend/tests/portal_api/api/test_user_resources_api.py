"""YT3 adım 8: kişinin Erişim sekmesi › Kaynaklar — `GET /users/{id}/access` `resources`: grup üzerinden (üst grup alt
gruba iner) en yüksek kademe ve onu veren gruplar; herkese açık kayıt ve grubu geçmeyen kayıt listede yok."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup
from .test_documents_api import _collection


async def test_access_lists_resources_reached_through_groups(client, idp, world):
    t = await _setup(client, idp, world)
    budget = await _create(client, [], name="Bütçe")
    await _create(client, [], name="Herkese açık")
    r = await client.put(f"/assistants/{budget['id']}/access",
                         json={"allowed_groups": ["departman/finans"], "edit_groups": ["departman"]}, headers=CSRF)
    assert r.status_code == 200, r.text
    contracts = await _collection(client, "Sözleşmeler", groups=["departman/finans"])
    await _collection(client, "İK", groups=["ik"])
    member = world.add_user(t, "u-fin", role=Role.MEMBER)
    assert (await client.post("/settings/groups", json={"name": "departman"}, headers=CSRF)).status_code == 201
    await client.post("/settings/groups", json={"name": "finans", "parent": "departman"}, headers=CSRF)
    r = await client.put(f"/settings/groups/departman/finans/members/{member.id}", headers=CSRF)
    assert r.status_code == 200, r.text
    access = (await client.get(f"/users/{member.id}/access")).json()
    assert sorted(access["resources"], key=lambda x: x["kind"]) == [
        {"kind": "assistant", "id": budget["id"], "name": "Bütçe", "level": "edit", "via": ["departman"]},
        {"kind": "collection", "id": contracts["id"], "name": "Sözleşmeler", "level": "use",
         "via": ["departman/finans"]}]


async def test_access_without_groups_has_no_resources(client, idp, world):
    t = await _setup(client, idp, world)
    await _create(client, [], name="Herkese açık")
    member = world.add_user(t, "u-yeni", role=Role.MEMBER)
    assert (await client.get(f"/users/{member.id}/access")).json()["resources"] == []
    await sign_in(client, idp, claims("u-yeni"))
    assert (await client.get(f"/users/{member.id}/access")).status_code == 403
