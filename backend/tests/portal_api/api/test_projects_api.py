"""HTTP sözleşmesi: kişisel projeler (KPA, ADR-110) — yalnızca sahibi görür (kurum yöneticisi ve başka kurum 404),
`Idempotency-Key` ilk projeyi döner, kurumda kapalıysa 403, girdi şemadan ve kısıttan 422, talimat engeli
`content_blocked` (kayıt yok), oturumsuz 401."""
import pytest

from apps.portal_api.wiring import guard as wiring
from hisar_core.identity import Role
from tests.contracts.conversations.fakes import FakeGuardChecks
from tests.contracts.conversations.fakes.guard_checks import blocked
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


@pytest.fixture
def guard(client):
    fake = FakeGuardChecks()
    client._transport.app.dependency_overrides[wiring.get_guard_checks] = lambda: fake  # type: ignore[attr-defined]
    return fake


async def _create(client, body, **headers):
    r = await client.post("/projects", json=body, headers={**CSRF, **headers})
    assert r.status_code == 201, r.text
    return r.json()


async def test_lifecycle_and_idempotency(client, idp, world, guard):
    await _setup(client, idp, world)
    body = {"name": "Bütçe 2027", "instructions": "Madde madde yaz."}
    made = await _create(client, body, **{"Idempotency-Key": "proje-0001"})
    assert {k: made[k] for k in ("name", "instructions", "conversation_count")} == {**body, "conversation_count": 0}
    assert (await _create(client, body, **{"Idempotency-Key": "proje-0001"}))["id"] == made["id"]
    assert [p["id"] for p in (await client.get("/projects")).json()] == [made["id"]]
    r = await client.patch(f"/projects/{made['id']}", json={"instructions": "Kısa yaz."}, headers=CSRF)
    assert (r.status_code, r.json()["instructions"], r.json()["name"]) == (200, "Kısa yaz.", "Bütçe 2027")
    assert (await client.get(f"/projects/{made['id']}")).json()["instructions"] == "Kısa yaz."
    assert (await client.delete(f"/projects/{made['id']}", headers=CSRF)).status_code == 204
    assert (await client.get(f"/projects/{made['id']}")).status_code == 404


async def test_admin_and_other_tenant_cannot_see(client, idp, world, guard):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    pid = (await _create(client, {"name": "Özel"}))["id"]
    await _setup(client, idp, world, slug="globex")                    # başka kurumun yöneticisi
    for who in ("u-acme", "u-globex"):                                 # aynı kurumun yöneticisi dahil
        await sign_in(client, idp, claims(who))
        assert (await client.get("/projects")).json() == []
        for r in (await client.get(f"/projects/{pid}"),
                  await client.patch(f"/projects/{pid}", json={"name": "x"}, headers=CSRF),
                  await client.delete(f"/projects/{pid}", headers=CSRF)):
            assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")


async def test_invalid_input_disabled_blocked_and_unauthenticated(client, idp, world, guard):
    await _setup(client, idp, world)
    for body in ({"name": ""}, {"name": "x" * 81}, {"name": "A", "instructions": "x" * 4001}, {}):
        r = await client.post("/projects", json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), body
    pid = (await _create(client, {"name": "A"}))["id"]
    r = await client.patch(f"/projects/{pid}", json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    guard.reply = blocked("TCKN")
    r = await client.patch(f"/projects/{pid}", json={"instructions": "Kural dışı"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "content_blocked")
    assert {"field": "rule", "issue": "TCKN"} in r.json()["error"]["details"]
    assert (await client.get(f"/projects/{pid}")).json()["instructions"] == ""
    world.projects_per_user = 0
    for r in (await client.get("/projects"), await client.post("/projects", json={"name": "B"}, headers=CSRF),
              await client.get(f"/projects/{pid}")):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "projects_disabled")
    world.projects_per_user = 20
    assert (await client.get(f"/projects/{pid}")).status_code == 200          # veri silinmedi
    client.cookies.clear()
    assert (await client.get("/projects")).status_code == 401


async def test_project_chat_and_conversation_filter(client, idp, world, guard, assistants):
    """KPA adım 4: `POST /chat` `project_id` ile yeni sohbeti projeye yazar, talimatı koşu bağlamına koyar;
    `GET /conversations?project_id=` yalnızca sahibinin o projedeki sohbetleri; başkasının projesi 404."""
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    pid = (await _create(client, {"name": "Bütçe", "instructions": "Madde madde yaz."}))["id"]
    r = await client.post("/chat", json={"message": "Selam", "project_id": pid}, headers=CSRF)
    assert r.status_code == 200, r.text
    cid = r.json()["conversation_id"]
    assert assistants.calls[-1]["metadata"]["hisar_project"] == {"instructions": "Madde madde yaz."}
    r = await client.post("/chat", json={"message": "x", "conversation_id": cid, "project_id": pid}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    await client.post("/chat", json={"message": "Proje dışı"}, headers=CSRF)
    listed = (await client.get("/conversations", params={"project_id": pid})).json()
    assert [(c["id"], c["project_id"]) for c in listed] == [(cid, pid)]
    assert (await client.get(f"/projects/{pid}")).json()["conversation_count"] == 1
    r = await client.get("/conversations", params={"project_id": pid, "kind": "general"})
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    await sign_in(client, idp, claims("u-acme"))                       # kurum yöneticisi
    r = await client.post("/chat", json={"message": "x", "project_id": pid}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")
    r = await client.get("/conversations", params={"project_id": pid})
    assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")
