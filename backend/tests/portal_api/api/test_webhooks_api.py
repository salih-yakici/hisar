"""H8 (ADR-048) HTTP sözleşmesi: kurumun webhook ayarı — https / iç adres reddi, sır bir kez, sınır, deneme olayı,
yalnızca owner/admin, kiracı ayrımı."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

URL = "https://uygulama.firma.com/hisar"


async def test_create_validates_and_returns_secret_once(client, idp, world):
    await _setup(client, idp, world)
    for bad, code in (("http://uygulama.firma.com/x", "validation_error"), ("https://10.0.0.5/x", "url_not_public"),
                      ("https://intranet.local/x", "url_not_public"),
                      ("https://kullanici:sir@firma.com/x", "validation_error"),
                      ("https://localhost/x", "url_not_public")):
        r = await client.post("/tenants/me/webhooks", json={"url": bad, "events": ["run.completed"]}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, code), bad
    r = await client.post("/tenants/me/webhooks", json={"url": URL, "events": ["run.completed", "run.failed"]},
                          headers=CSRF)
    assert r.status_code == 201, r.text
    created = r.json()
    assert created["secret"].startswith("whsec_") and created["status"] == "active"
    listed = (await client.get("/tenants/me/webhooks")).json()
    assert listed[0]["url"] == URL and "secret" not in listed[0]
    rotated = (await client.post(f"/tenants/me/webhooks/{created['id']}/rotate", headers=CSRF)).json()
    assert rotated["secret"] != created["secret"]


async def test_limit_test_delivery_and_delete(client, idp, world, webhook_queue):
    t = await _setup(client, idp, world)
    ids = []
    for i in range(3):
        r = await client.post("/tenants/me/webhooks", json={"url": f"{URL}/{i}", "events": ["run.completed"]},
                              headers=CSRF)
        ids.append(r.json()["id"])
    r = await client.post("/tenants/me/webhooks", json={"url": URL, "events": ["run.completed"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "webhook_limit_reached")
    r = await client.post(f"/tenants/me/webhooks/{ids[0]}/test", headers=CSRF)
    assert r.status_code == 202 and r.json()["status"] == "pending"
    assert webhook_queue.jobs and webhook_queue.jobs[0][0] == t.id
    deliveries = (await client.get(f"/tenants/me/webhooks/{ids[0]}/deliveries")).json()
    assert deliveries[0]["event"] == "run.completed"
    assert (await client.delete(f"/tenants/me/webhooks/{ids[0]}", headers=CSRF)).status_code == 204
    assert len((await client.get("/tenants/me/webhooks")).json()) == 2


async def test_member_and_other_tenant_cannot_see(client, idp, world):
    t = await _setup(client, idp, world)
    r = await client.post("/tenants/me/webhooks", json={"url": URL, "events": ["run.failed"]}, headers=CSRF)
    webhook_id = r.json()["id"]
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/tenants/me/webhooks")).json()["error"]["code"] == "forbidden"
    await _setup(client, idp, world, slug="globex")
    assert (await client.get("/tenants/me/webhooks")).json() == []
    r = await client.delete(f"/tenants/me/webhooks/{webhook_id}", headers=CSRF)
    assert r.status_code == 404


async def test_create_accepts_the_call_outcome_event(client, idp, world, webhook_queue):
    """GS (ADR-100): yeni olayla adres açılır; dört olaylı liste kabul; bilinmeyen olay 422."""
    await _setup(client, idp, world)
    r = await client.post("/tenants/me/webhooks", json={"url": f"{URL}/gs", "events": ["voice.call.outcome_recorded"]},
                          headers=CSRF)
    assert r.status_code == 201 and r.json()["events"] == ["voice.call.outcome_recorded"]
    only = r.json()["id"]
    r = await client.post(f"/tenants/me/webhooks/{only}/test", headers=CSRF)      # K9: abone olduğu olay denenir
    assert r.status_code == 202
    deliveries = (await client.get(f"/tenants/me/webhooks/{only}/deliveries")).json()
    assert deliveries[0]["event"] == "voice.call.outcome_recorded"
    await client.post(f"/tenants/me/webhooks/{only}/test", headers=CSRF)
    payloads = [p for _t, w, _d, p in world.webhook_deliveries.values() if str(w) == only]
    assert [p["data"] for p in payloads] == [{"call_id": "test", "test": True}] * 2      # deneme gövdesi
    assert payloads[0]["id"] != payloads[1]["id"]                                         # kimlik her denemede farklı
    every = ["run.requires_action", "run.completed", "run.failed", "voice.call.outcome_recorded"]
    r = await client.post("/tenants/me/webhooks", json={"url": f"{URL}/gs4", "events": every}, headers=CSRF)
    assert r.status_code == 201 and r.json()["events"] == every
    r = await client.post("/tenants/me/webhooks", json={"url": f"{URL}/gsx", "events": ["voice.call.analyzed"]},
                          headers=CSRF)
    assert r.status_code == 422

