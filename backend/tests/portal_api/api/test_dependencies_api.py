"""H9 (ADR-049) HTTP sözleşmesi: bağımlılık uyarıları — bağlantı silinince taslak ve yayındaki sürüm uyarı verir,
kurum geneli sayı, silme öncesi etkilenecek asistanlar, yalnızca owner/admin."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_mcp_api import _approve, _connect


async def _assistant(client, world, mcp_gw, resolver, t):
    c = await _connect(client)
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    definition = {"model": "strong", "system_prompt": "İK asistanı.", "tools": ["search_documents"],
                  "mcp": ["ik-sistemi"]}
    r = await client.post("/assistants", json={"template_slug": "hr-policy", "name": "İK canlı",
                                               "definition": definition}, headers=CSRF)
    a = r.json()
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "v1"}, headers=CSRF)).status_code == 200
    return c, a


async def test_connection_delete_warns_draft_and_production(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    c, a = await _assistant(client, world, mcp_gw, resolver, t)
    assert (await client.get(f"/assistants/{a['id']}/dependencies")).json() == []
    assert (await client.get("/assistants/dependency-issues")).json() == []
    affected = (await client.get("/assistants/dependency-impact", params={"connection": "ik-sistemi"})).json()
    assert [x["slug"] for x in affected] == [a["slug"]]
    assert (await client.get("/assistants/dependency-impact", params={"skill": "yok"})).json() == []
    r = await client.get("/assistants/dependency-impact")
    assert r.status_code == 422

    await client.delete(f"/mcp/connections/{c['id']}", headers=CSRF)
    issues = (await client.get(f"/assistants/{a['id']}/dependencies")).json()
    assert {(i["kind"], i["target"], i["version"]) for i in issues} == {
        ("connection_missing", "draft", None), ("connection_missing", "production", 1)}
    summary = (await client.get("/assistants/dependency-issues")).json()
    assert [(x["slug"], x["warnings"], x["infos"]) for x in summary] == [(a["slug"], 2, 0)]


async def test_member_cannot_read_and_unknown_assistant(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    _, a = await _assistant(client, world, mcp_gw, resolver, t)
    assert (await client.get("/assistants/00000000-0000-0000-0000-000000000000/dependencies")).status_code == 404
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for url in (f"/assistants/{a['id']}/dependencies", "/assistants/dependency-issues"):
        assert (await client.get(url)).json()["error"]["code"] == "forbidden"
