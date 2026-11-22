"""H9 (ADR-049) HTTP sözleşmesi: kurum araç kuralları — doğrulama (katalog, yazma aracı, asistan), şema uyarısı,
sıra, deneme ucu (kaydetmeden), sınır, yalnızca owner/admin, kiracı ayrımı, bağlantı silinince kurallar gider."""
from hisar_core.identity import Role
from modules.connections.contract import McpTool
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_mcp_api import _approve, _connect

SCHEMA = {"type": "object", "properties": {"gun": {"type": "integer"}, "tur": {"type": "string"}}}


async def _ready(client, idp, world, mcp_gw, resolver, write=True):
    t = await _setup(client, idp, world)
    mcp_gw.tools = [McpTool("izin_bakiyesi", "İzin bakiyesi", "Kalan izin", True),
                    McpTool("izin_talebi_olustur", "İzin talebi", "Talep oluşturur", False, input_schema=SCHEMA)]
    c = await _connect(client)
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    await client.put(f"/mcp/connections/{c['id']}/tools",
                     json={"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"] if write else []},
                     headers=CSRF)
    return t, c


def _rule(c, **kw):
    return {"name": "Uzun izin onaya", "connection": c["slug"], "tool": "izin_talebi_olustur",
            "conditions": [{"field": "gun", "op": "gte", "value": "5"}], "effect": "approve", "message": "", **kw}


async def test_create_validates_and_warns(client, idp, world, mcp_gw, resolver):
    _, c = await _ready(client, idp, world, mcp_gw, resolver)
    for bad in (_rule(c, tool="olmayan_arac"), _rule(c, tool="izin_bakiyesi"),          # okuma aracında onay yok
                _rule(c, connection="yok-boyle"), _rule(c, assistants=["bilinmeyen"]),
                _rule(c, conditions=[{"field": "gun", "op": "lte", "value": "beş"}]),
                _rule(c, conditions=[{"field": "tur", "op": "matches", "value": "(a+)+"}])):
        r = await client.post("/mcp/rules", json=bad, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "tool_rule_invalid"), bad
    r = await client.post("/mcp/rules", json=_rule(c, conditions=[{"field": "proje", "op": "exists"}]), headers=CSRF)
    assert r.status_code == 201 and r.json()["warnings"] == ["“proje” aracın girdi şemasında yok"]
    r = await client.post("/mcp/rules", json=_rule(c), headers=CSRF)
    assert r.status_code == 201 and r.json()["warnings"] == [] and r.json()["position"] == 1
    r = await client.post("/mcp/rules", json=_rule(c, tool="*", effect="deny", name="Hepsi"), headers=CSRF)
    assert r.status_code == 201                                                     # "*" + approve/deny geçerli
    assert [x["name"] for x in (await client.get("/mcp/rules")).json()] == ["Uzun izin onaya"] * 2 + ["Hepsi"]


async def test_order_test_update_delete(client, idp, world, mcp_gw, resolver):
    _, c = await _ready(client, idp, world, mcp_gw, resolver)
    deny = (await client.post("/mcp/rules", json=_rule(c, name="10+ gün yasak", effect="deny", message="İK'ya yaz",
            conditions=[{"field": "gun", "op": "gte", "value": "10"}]), headers=CSRF)).json()
    approve = (await client.post("/mcp/rules", json=_rule(c), headers=CSRF)).json()
    probe = {"connection": c["slug"], "tool": "izin_talebi_olustur", "arguments": {"gun": 12}}
    out = (await client.post("/mcp/rules/test", json=probe, headers=CSRF)).json()
    assert (out["effect"], out["rule_name"], out["message"]) == ("deny", "10+ gün yasak", "İK'ya yaz")
    out = (await client.post("/mcp/rules/test", json={**probe, "arguments": {"gun": 2}}, headers=CSRF)).json()
    assert out == {"effect": None, "rule_id": None, "rule_name": None, "message": None}

    r = await client.put("/mcp/rules/order", json={"ids": [approve["id"], deny["id"]]}, headers=CSRF)
    assert [x["id"] for x in r.json()] == [approve["id"], deny["id"]]
    assert (await client.post("/mcp/rules/test", json=probe, headers=CSRF)).json()["effect"] == "approve"
    r = await client.put("/mcp/rules/order", json={"ids": [approve["id"]]}, headers=CSRF)
    assert r.json()["error"]["code"] == "tool_rule_invalid"                         # hepsi bir kez

    # Taslak: kaydetmeden, kendi sırasında denenir
    draft = {**probe, "draft": _rule(c, effect="allow", conditions=[]), "draft_id": approve["id"]}
    assert (await client.post("/mcp/rules/test", json=draft, headers=CSRF)).json()["effect"] == "allow"
    assert (await client.get("/mcp/rules")).json()[0]["effect"] == "approve"         # kaydedilmedi

    r = await client.put(f"/mcp/rules/{approve['id']}", json=_rule(c, enabled=False), headers=CSRF)
    assert r.status_code == 200 and r.json()["enabled"] is False and r.json()["position"] == 0
    assert (await client.post("/mcp/rules/test", json=probe, headers=CSRF)).json()["effect"] == "deny"
    assert (await client.delete(f"/mcp/rules/{deny['id']}", headers=CSRF)).status_code == 204
    assert len((await client.get("/mcp/rules")).json()) == 1


async def test_limit_and_connection_delete_cascades(client, idp, world, mcp_gw, resolver):
    _, c = await _ready(client, idp, world, mcp_gw, resolver)
    world.tool_rules_max = 1
    assert (await client.post("/mcp/rules", json=_rule(c), headers=CSRF)).status_code == 201
    r = await client.post("/mcp/rules", json=_rule(c), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "tool_rule_limit_reached")
    await client.delete(f"/mcp/connections/{c['id']}", headers=CSRF)
    assert (await client.get("/mcp/rules")).json() == []


async def test_member_and_other_tenant_cannot_see(client, idp, world, mcp_gw, resolver):
    t, c = await _ready(client, idp, world, mcp_gw, resolver)
    rule_id = (await client.post("/mcp/rules", json=_rule(c), headers=CSRF)).json()["id"]
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/mcp/rules")).json()["error"]["code"] == "forbidden"
    await _setup(client, idp, world, slug="globex")
    assert (await client.get("/mcp/rules")).json() == []
    assert (await client.delete(f"/mcp/rules/{rule_id}", headers=CSRF)).status_code == 404


async def test_second_rule_needs_another_admin_and_admin_approvers(client, idp, world, mcp_gw, resolver):
    """KK-B: "İkinci kişi onaylar" kurumda en az iki yönetici ister; onaylayıcılar yönetici olmalı; denemede sonuç
    kanala göre (portal second, API deny)."""
    t, c = await _ready(client, idp, world, mcp_gw, resolver)
    r = await client.post("/mcp/rules", json=_rule(c, effect="second", name="Dört göz"), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "four_eyes_needs_two_admins")
    second = world.add_user(t, "u-ikinci", role=Role.ADMIN)
    member = world.add_user(t, "u-uye", role=Role.MEMBER)
    r = await client.post("/mcp/rules", json=_rule(c, effect="second", approvers=[str(member.id)]), headers=CSRF)
    assert r.json()["error"]["code"] == "tool_rule_invalid"                        # üye onaylayıcı olamaz
    r = await client.post("/mcp/rules", json=_rule(c, effect="second", approvers=[str(second.id)]), headers=CSRF)
    assert r.status_code == 201 and r.json()["approvers"] == [str(second.id)]
    probe = {"connection": c["slug"], "tool": "izin_talebi_olustur", "arguments": {"gun": 9}}
    assert (await client.post("/mcp/rules/test", json=probe, headers=CSRF)).json()["effect"] == "second"
    api = {**probe, "channel": "api"}
    assert (await client.post("/mcp/rules/test", json=api, headers=CSRF)).json()["effect"] == "deny"
