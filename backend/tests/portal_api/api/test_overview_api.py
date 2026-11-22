"""Panel uçları: servis durumu ve son etkinlikler (yalnızca eylem/zaman; kurum içi)."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import sign_in
from .test_assistants_api import _create, _setup


async def test_status_lists_services_without_details(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/status")
    assert r.status_code == 200
    assert {s["name"]: (s["ok"], s["queue"]) for s in r.json()} == {
        "gateway": (True, None), "search": (True, None), "agent": (False, None), "ingest": (True, 2)}


async def test_activity_is_tenant_scoped_manager_only_and_hides_auth(client, idp, world):
    t = await _setup(client, idp, world)
    await _create(client, [])
    r = await client.get("/activity")
    actions = [a["action"] for a in r.json()]
    assert "assistant.created" in actions and not [a for a in actions if a.startswith(("auth.", "tenant."))]
    assert set(r.json()[0]) == {"action", "at"}                         # kim/ne ayrıntısı yok
    await _setup(client, idp, world, "rakip")
    assert (await client.get("/activity")).json() == []                  # başka kurumun olayı görünmez
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/activity")).json()["error"]["code"] == "forbidden"
