"""HTTP sözleşmesi: projenin hazır prompt'ları (PPY, ADR-110 Ek 1) — mutlu yol, girdi 422, projeyi görmeyen (kurum
yöneticisi ve başka kurum) 404, kurumda kapalıysa 403, oturumsuz 401."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


async def _project(client, name="Bütçe") -> str:
    r = await client.post("/projects", json={"name": name}, headers=CSRF)
    assert r.status_code == 201, r.text
    return f"/projects/{r.json()['id']}/prompts"


async def test_lifecycle(client, idp, world):
    await _setup(client, idp, world)
    url = await _project(client)
    r = await client.post(url, json={"name": "Özet", "body": "Üç maddede özetle."}, headers=CSRF)
    assert r.status_code == 201, r.text
    prompt = r.json()
    assert set(prompt) == {"id", "name", "body", "created_at", "updated_at", "version"}
    assert (await client.get(url)).json() == [prompt]
    r = await client.patch(f"{url}/{prompt['id']}", json={"name": "Kısa özet"}, headers=CSRF)
    assert (r.status_code, r.json()["name"], r.json()["body"]) == (200, "Kısa özet", "Üç maddede özetle.")
    assert (await client.delete(f"{url}/{prompt['id']}", headers=CSRF)).status_code == 204
    assert (await client.get(url)).json() == []
    r = await client.delete(f"{url}/{prompt['id']}", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "project_prompt_not_found")


async def test_admin_and_other_tenant_cannot_see(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    url = await _project(client)
    pid = (await client.post(url, json={"name": "Özet", "body": "Metin"}, headers=CSRF)).json()["id"]
    await _setup(client, idp, world, slug="globex")
    for who in ("u-acme", "u-globex"):
        await sign_in(client, idp, claims(who))
        for r in (await client.get(url), await client.post(url, json={"name": "x", "body": "x"}, headers=CSRF),
                  await client.patch(f"{url}/{pid}", json={"name": "x"}, headers=CSRF),
                  await client.delete(f"{url}/{pid}", headers=CSRF)):
            assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")


async def test_invalid_input_disabled_and_unauthenticated(client, idp, world):
    await _setup(client, idp, world)
    url = await _project(client)
    for body in ({"name": "", "body": "x"}, {"name": "x" * 81, "body": "x"}, {"name": "A", "body": ""}, {"name": "A"},
                 {"name": "A", "body": "x" * 100_001}, {"name": "A", "body": "x" * 60_001}):
        r = await client.post(url, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), len(body.get("body", ""))
    pid = (await client.post(url, json={"name": "A", "body": "x"}, headers=CSRF)).json()["id"]
    r = await client.patch(f"{url}/{pid}", json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    world.projects_per_user = 0
    r = await client.get(url)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "projects_disabled")
    client.cookies.clear()
    assert (await client.get(url)).status_code == 401
