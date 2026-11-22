"""MP adım 3 HTTP sözleşmesi: katalog ve kurulumlar yalnızca owner/admin; kurulumun çağrı kimliği `agent:<kısa ad>`;
yanıtta mühürlü içerik yok (yalnızca kart, şema, kurumun değerleri); hata kodları."""
from hisar_core.identity import Role
from hisar_core.limits import Limit
from tests.contracts.platform.fakes import claims
from tests.modules.marketplace.test_catalog import Store, _row

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup


def _publish(store: Store) -> None:
    row = _row("ornek")
    store.rows["ornek"], store.schemas[("ornek", 1)] = row, row.card.config_schema


async def test_catalog_and_installation_lifecycle(client, idp, world, market):
    await _setup(client, idp, world)
    _publish(market[0])
    listed = (await client.get("/marketplace/packages")).json()
    assert [p["slug"] for p in listed] == ["ornek"] and "sealed_content" not in listed[0]
    assert listed[0]["config_schema"]["fields"][0]["key"] == "ton"
    r = await client.post("/marketplace/installations", json={"package": "ornek", "slug": "ornek", "config": {}},
                          headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "config_invalid")
    r = await client.post("/marketplace/installations",
                          json={"package": "ornek", "slug": "destek", "config": {"ton": "resmi"}}, headers=CSRF)
    assert r.status_code == 201 and r.json()["assistant_id"] == "agent:destek" and r.json()["version"] == 1
    r = await client.post("/marketplace/installations",
                          json={"package": "ornek", "slug": "destek", "config": {"ton": "resmi"}}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "installation_exists")
    r = await client.put("/marketplace/installations/destek/config", json={"config": {"ton": "samimi"}}, headers=CSRF)
    assert r.json()["config"] == {"ton": "samimi"}
    assert (await client.post("/marketplace/installations/destek/upgrade", json={}, headers=CSRF)).json()["version"] == 1
    assert (await client.delete("/marketplace/installations/destek", headers=CSRF)).status_code == 204
    assert (await client.get("/marketplace/installations/destek")).status_code == 404


async def test_member_forbidden_and_closed_marketplace_hides(client, idp, world, market):
    t = await _setup(client, idp, world)
    _publish(market[0])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/marketplace/packages")).json()["error"]["code"] == "forbidden"
    await _setup(client, idp, world, slug="globex")
    market[1].values[Limit.MARKETPLACE_ENABLED] = 0
    assert (await client.get("/marketplace/packages")).json() == []
    assert (await client.get("/marketplace/packages/ornek")).status_code == 404
