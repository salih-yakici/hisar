"""HTTP sözleşmesi: proje paylaşımı (PPY, ADR-110 Ek 1) — paylaşım listesi yalnızca sahibe, `version` zorunlu; sabit
yollar `/projects/{id}` kalıbına düşmez; başka kurum ve yetkisiz 404 / 403; arama metni adres satırında değil; paylaşılan
projede sohbet açılır, erişim kalkınca sohbet `project_lost` ile gelir."""
from uuid import uuid4

import pytest

from apps.portal_api.wiring import guard as wiring
from hisar_core.identity import Role
from tests.contracts.conversations.fakes import FakeGuardChecks
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


@pytest.fixture
async def project(client, idp, world):
    """acme: sahip (yönetici) oturumu açık, iki üye, bir proje."""
    client._transport.app.dependency_overrides[wiring.get_guard_checks] = lambda: FakeGuardChecks()
    t = await _setup(client, idp, world)
    for who in ("u-ayse", "u-can"):
        world.add_user(t, who, role=Role.MEMBER)
    ids = {who: world.users[t.id][who].id for who in ("u-ayse", "u-can")}
    r = await client.post("/projects", json={"name": "Bütçe", "instructions": "İlk satır\nİkinci"}, headers=CSRF)
    assert r.status_code == 201, r.text
    return {**r.json(), "users": ids}


async def _put(client, project_id, version, **shares):
    return await client.put(f"/projects/{project_id}/shares", json={"version": version, **shares}, headers=CSRF)


def _error(r) -> tuple[int, str]:
    return r.status_code, r.json()["error"]["code"]


async def test_share_read_edit_and_leave(client, idp, project):
    pid, ayse = project["id"], str(project["users"]["u-ayse"])
    assert (project["access"], project["version"], project["sharing"], project["owner_email"]) == ("owner", 1, None, None)
    r = await _put(client, pid, 1, users=[{"user_id": ayse, "level": "edit"}], everyone=True)
    assert r.status_code == 200, r.text
    listed = r.json()
    assert set(listed) == {"version", "users", "groups", "everyone"}
    assert set(listed["users"][0]) == {"user_id", "email", "level"}
    assert (listed["version"], listed["everyone"], listed["groups"]) == (2, True, [])
    assert (await client.get(f"/projects/{pid}/shares")).json() == listed
    await sign_in(client, idp, claims("u-ayse"))
    seen = (await client.get(f"/projects/{pid}")).json()
    assert (seen["access"], seen["can_leave"], seen["sharing"]) == (
        "edit", True, {"users": 1, "groups": 0, "everyone": True})
    assert seen["owner_email"]
    for scope in ("shared", "org"):
        cards = (await client.get("/projects/shared", params={"scope": scope})).json()
        assert cards["truncated"] is False and [c["id"] for c in cards["items"]] == [pid]
        assert set(cards["items"][0]) == {"id", "name", "summary", "owner_email", "access", "can_leave", "updated_at"}
        assert cards["items"][0]["summary"] == "İlk satır"
    assert (await client.get("/projects")).json() == []
    r = await client.patch(f"/projects/{pid}", json={"instructions": "Yeni", "version": 1}, headers=CSRF)
    assert _error(r) == (409, "project_conflict")
    r = await client.patch(f"/projects/{pid}", json={"instructions": "Yeni", "version": 2}, headers=CSRF)
    assert (r.status_code, r.json()["version"]) == (200, 3)
    for r in (await client.get(f"/projects/{pid}/shares"), await _put(client, pid, 3),
              await client.delete(f"/projects/{pid}", headers=CSRF)):
        assert _error(r) == (403, "forbidden")
    assert (await client.delete(f"/projects/{pid}/shares/me", headers=CSRF)).status_code == 204
    left = (await client.get(f"/projects/{pid}")).json()                          # bütün kuruma açık: görüntüleme sürer
    assert (left["access"], left["can_leave"]) == ("view", False)


async def test_chat_in_a_shared_project(client, idp, project, assistants):
    pid, ayse = project["id"], str(project["users"]["u-ayse"])
    await _put(client, pid, 1, users=[{"user_id": ayse, "level": "view"}])
    await sign_in(client, idp, claims("u-ayse"))
    r = await client.post("/chat", json={"message": "Selam", "project_id": pid}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert assistants.calls[-1]["metadata"]["hisar_project"] == {"instructions": "İlk satır\nİkinci", "shared": True}
    cid = r.json()["conversation_id"]

    async def seen() -> tuple:
        [listed] = (await client.get("/conversations")).json()
        one = (await client.get(f"/conversations/{cid}")).json()["conversation"]
        fields = (one["project_id"], one["project_name"], one["project_lost"])
        assert (listed["project_id"], listed["project_name"], listed["project_lost"]) == fields
        return fields
    assert await seen() == (pid, "Bütçe", False)
    assert (await client.delete(f"/projects/{pid}/shares/me", headers=CSRF)).status_code == 204
    assert await seen() == (None, None, True)
    r = await client.post("/chat", json={"message": "Devam", "conversation_id": cid}, headers=CSRF)
    assert r.status_code == 200 and "hisar_project" not in assistants.calls[-1]["metadata"]
    r = await client.post("/chat", json={"message": "x", "project_id": pid}, headers=CSRF)
    assert _error(r) == (404, "project_not_found")


async def test_strangers_get_404_and_input_is_validated(client, idp, world, project):
    pid = project["id"]
    for body in ({}, {"version": 1, "users": [{"user_id": "x", "level": "view"}]},
                 {"version": 1, "users": [{"user_id": str(uuid4()), "level": "owner"}]},
                 {"version": 1, "groups": [{"path": "", "level": "view"}]},
                 {"version": 1, "users": [{"user_id": str(uuid4()), "level": "view"}] * 201}):
        r = await client.put(f"/projects/{pid}/shares", json=body, headers=CSRF)
        assert _error(r) == (422, "validation_error"), body
    assert _error(await client.get("/projects/shared")) == (422, "validation_error")
    assert _error(await client.get("/projects/shared", params={"scope": "mine"})) == (422, "validation_error")
    globex = await _setup(client, idp, world, slug="globex")
    stranger = world.users[globex.id]["u-globex"].id
    for who in ("u-ayse", "u-globex"):
        await sign_in(client, idp, claims(who))
        for r in (await client.get(f"/projects/{pid}/shares"), await _put(client, pid, 1),
                  await client.delete(f"/projects/{pid}/shares/me", headers=CSRF)):
            assert _error(r) == (404, "project_not_found")
    await sign_in(client, idp, claims("u-acme"))
    r = await _put(client, pid, 1, users=[{"user_id": str(stranger), "level": "view"}])
    assert _error(r) == (422, "validation_error")
    assert {"field": "users.0", "issue": "not_found"} in r.json()["error"]["details"]
    client.cookies.clear()
    assert (await client.get(f"/projects/{pid}/shares")).status_code == 401


async def test_member_cannot_open_to_the_org(client, idp, project):
    await sign_in(client, idp, claims("u-can"))
    mine = (await client.post("/projects", json={"name": "Benim"}, headers=CSRF)).json()
    assert _error(await _put(client, mine["id"], mine["version"], everyone=True)) == (403, "forbidden")
    assert (await client.get(f"/projects/{mine['id']}/shares")).json()["everyone"] is False


async def test_candidates_search(client, idp, world, project):
    async def search(query):
        return await client.post("/projects/share-candidates", json={"query": query}, headers=CSRF)
    for query in ("a", "  a  ", "x" * 101):
        assert _error(await search(query)) == (422, "validation_error")
    found = (await search("ayse")).json()
    assert set(found) == {"people", "groups"}
    assert [set(p) for p in found["people"]] == [{"user_id", "email"}]
    assert found["people"][0]["user_id"] == str(project["users"]["u-ayse"])
    assert (await search("%_")).json() == {"people": [], "groups": []}              # joker karakter değil
    world.project_share_search_per_minute = 2                                      # iki arama yapıldı
    assert _error(await search("ayse")) == (429, "rate_limited")
    world.project_shares_max = 0
    for r in (await search("ayse"), await client.get("/projects/shared", params={"scope": "org"}),
              await client.get(f"/projects/{uuid4()}/shares")):
        assert _error(r) == (403, "project_sharing_disabled")
