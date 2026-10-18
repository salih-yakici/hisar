"""Asistana grup erişimi (AY): koleksiyon kuralıyla aynı — boş = herkes, dolu = grubu kesişen üye, yönetici hepsi."""
from hisar_core.identity import Role

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


async def test_member_sees_only_assistants_of_their_groups(client, idp, world):
    t = await _setup(client, idp, world)
    open_ = await _create(client, [], name="Herkese açık")
    finance = await _create(client, [], name="Muhasebe")
    r = await client.put(f"/assistants/{finance['id']}/access", json={"allowed_groups": ["finans"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["allowed_groups"] == ["finans"]
    assert any(a == "assistant.access_changed" and d["after"] == ["finans"] for _, a, _, d in world.audit)

    world.add_user(t, "u-ik", role=Role.MEMBER, groups=("ik",))
    await sign_in(client, idp, claims("u-ik", "acme"))
    names = {a["name"] for a in (await client.get("/assistants")).json()}
    assert names == {"Herkese açık"}
    assert (await client.get(f"/assistants/{finance['id']}")).status_code == 404       # varlığı sızmaz
    assert (await client.get(f"/assistants/{open_['id']}")).status_code == 200

    world.add_user(t, "u-fin", role=Role.MEMBER, groups=("finans",))
    await sign_in(client, idp, claims("u-fin", "acme"))
    assert {a["name"] for a in (await client.get("/assistants")).json()} == {"Herkese açık", "Muhasebe"}


async def test_only_managers_change_access_and_groups_are_validated(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    bad = await client.put(f"/assistants/{a['id']}/access", json={"allowed_groups": ["Büyük Harf"]}, headers=CSRF)
    assert bad.status_code == 422
    cleared = await client.put(f"/assistants/{a['id']}/access", json={"allowed_groups": []}, headers=CSRF)
    assert cleared.json()["allowed_groups"] == []                                       # boş = herkes

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    r = await client.put(f"/assistants/{a['id']}/access", json={"allowed_groups": ["x"]}, headers=CSRF)
    assert r.status_code == 403
