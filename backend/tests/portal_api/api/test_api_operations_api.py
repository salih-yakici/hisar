"""ARC HTTP sözleşmesi: REST bağlantısının uçları — ekle, düzenle, sil; ayrıntı alanları, dört göz özeti, bekleyen
isteğin düşmesi, 200 araç sınırı, örnek değerin sızmaması, yetki."""
import json
import logging
from uuid import UUID

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_change_requests_api import _as, _two_admins
from .test_mcp_api import _approve

DESC = "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası."
READ = {"method": "get", "path": "/izin", "name": "izin", "description": DESC,
        "params": [{"name": "no", "in": "query", "example": "GIZLI-ORNEK"},
                   {"name": "kod", "in": "query", "type": "array", "items": "integer"}]}
WRITE = {"method": "post", "path": "/talepler", "name": "talep_ac", "description": DESC,
         "body": {"type": "object", "properties": {"gun": {"type": "integer"}}}, "body_required": True}


async def _api(client, operations=()):
    r = await client.post("/mcp/api/connections", json={
        "name": "İK REST", "base_url": "https://ik.firma.com.tr/v1", "auth": "none",
        "source": {"kind": "manual", "operations": list(operations)}}, headers=CSRF)
    assert r.status_code == 201, r.text
    return r.json()


def _put(op, **change):
    return {k: v for k, v in op.items() if k != "name"} | change


def _error(r):
    return r.status_code, r.json()["error"]["code"]


async def test_add_edit_delete_and_detail(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    c = await _api(client)                                                       # uçsuz API
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    url = f"/mcp/api/connections/{c['id']}/operations"
    r = await client.post(url, json=READ, headers=CSRF)
    assert r.status_code == 201, r.text
    op = r.json()["operation"]
    assert op["parameters"][0] == {"name": "no", "location": "query", "type": "string", "items": None,
                                   "required": False, "description": "", "example": "GIZLI-ORNEK"}
    assert (op["parameters"][1]["type"], op["parameters"][1]["items"]) == ("array", "integer")
    assert (op["params"], op["has_body"], op["health"]["status"]) == (["no", "kod"], False, "unknown")
    assert (await client.post(url, json=WRITE, headers=CSRF)).status_code == 201
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin"], "write_tools": ["talep_ac"]},
                         headers=CSRF)
    assert r.status_code == 200, r.text

    r = await client.put(f"{url}/talep_ac", json=_put(WRITE, path="/baska"), headers=CSRF)
    assert (r.status_code, r.json()["renamed_from"], r.json()["operation"]["name"]) == (200, "talep_ac", "talep_ac_2")
    assert r.json()["operation"]["body_schema"] == WRITE["body"] and r.json()["operation"]["body_required"] is True
    listed = (await client.get("/mcp/connections")).json()[0]
    assert (listed["enabled_tools"], listed["write_tools"]) == (["izin"], [])
    r = await client.delete(f"{url}/talep_ac_2", headers=CSRF)
    assert (r.status_code, r.json()) == (200, {"name": "talep_ac_2", "rules": []})
    assert _error(await client.delete(f"{url}/talep_ac_2", headers=CSRF)) == (404, "not_found")
    detail = (await client.get(f"/mcp/api/connections/{c['id']}")).json()
    assert [o["name"] for o in detail["operations"]] == ["izin"]


ODD_SPEC = {"openapi": "3.0.3", "info": {"title": "Tuhaf", "version": "1"}, "paths": {
    "/kisa": {"get": {"operationId": "kisa", "summary": "Kısa"}},
    "/uzun/" + "u" * 294: {"get": {"operationId": "uzun_yol", "description": "a" * 1500}},
    "/ara?tur=1": {"get": {"operationId": "sorgulu", "summary": "x"}},
    "/kayit/{kayit no}": {"post": {
        "operationId": "tuhaf_ad", "summary": "x",
        "parameters": [{"name": "kayit no", "in": "path", "required": True, "schema": {"type": "string"}},
                       {"name": " $filter[ad] ", "in": "query", "description": "ç" * 900,
                        "schema": {"type": "string", "enum": ["a", "b"], "default": "a"}},
                       {"name": "t", "in": "query", "schema": {"oneOf": [{"type": "string"}, {"type": "integer"}]}}],
        "requestBody": {"required": True, "content": {"application/json": {"schema": {
            "type": "object", "properties": {"gun": {"type": "integer", "default": 1}}}}}}}},
    "/cok": {"get": {"operationId": "cok", "summary": "x", "parameters": [
        {"name": f"p{i}", "in": "query", "description": "d" * 280, "schema": {"type": "integer"}}
        for i in range(120)]}}}}


async def test_openapi_operation_read_and_saved_as_is(client, idp, world):
    """Ayrıntıyı oku, aynen kaydet: uzun parametre açıklaması, kısa açıklama, en uzun yol, formun gösteremediği şema ve
    çok parametre kaydı engellemez; ad ve modele giden şema değişmez."""
    await _setup(client, idp, world)
    r = await client.post("/mcp/api/connections", json={
        "name": "Tuhaf API", "base_url": "https://ik.firma.com.tr/v1", "auth": "none",
        "source": {"kind": "openapi", "spec_text": json.dumps(ODD_SPEC)}}, headers=CSRF)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    before = list(world.api_connections[UUID(cid)]["ops"])
    detail = (await client.get(f"/mcp/api/connections/{cid}")).json()
    assert len(detail["operations"]) == len(ODD_SPEC["paths"])
    for op in detail["operations"]:
        r = await client.put(f"/mcp/api/connections/{cid}/operations/{op['name']}", json={
            "method": op["method"], "path": op["path"], "description": op["description"], "kind": op["kind"],
            "params": op["parameters"], "body": op["body_schema"], "body_required": op["body_required"]}, headers=CSRF)
        assert r.status_code == 200, (op["name"], r.text[:300])
        assert r.json()["renamed_from"] is None and r.json()["operation"] == op
    after = world.api_connections[UUID(cid)]["ops"]
    assert [o.input_schema() for o in after] == [o.input_schema() for o in before]
    r = await client.put(f"/mcp/api/connections/{cid}/operations/kisa",       # değişen açıklama kurala uyar
                         json={"method": "get", "path": "/kisa", "description": "Başka"}, headers=CSRF)
    assert _error(r) == (422, "api_spec_invalid")


async def test_example_never_leaks(client, idp, world, mcp_gw, resolver, caplog):
    """G-T12: örnek değer araç listesine, denetim kaydına, loga ve 422 yanıtına girmez."""
    caplog.set_level(logging.DEBUG)
    t = await _setup(client, idp, world)
    c = await _api(client, [READ])
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    url = f"/mcp/api/connections/{c['id']}/operations"
    assert "GIZLI" not in (await client.get(f"/mcp/connections/{c['id']}/tools")).text
    for bad in ({"GIZLI": 1}, "GIZLI" * 60):
        r = await client.put(f"{url}/izin", json=_put(READ, params=[{"name": "no", "in": "query", "example": bad}]),
                             headers=CSRF)
        assert r.status_code == 422 and "GIZLI" not in r.text
    r = await client.put(f"{url}/izin", json=_put(READ, params=[
        {"name": "no", "in": "query", "type": "integer", "example": "GIZLI"}]), headers=CSRF)
    assert _error(r) == (422, "api_spec_invalid") and "GIZLI" not in r.text
    assert (await client.put(f"{url}/izin", json=_put(READ, description=DESC + " Yeni."), headers=CSRF)
            ).status_code == 200
    assert "GIZLI" not in str(world.audit) and "GIZLI" not in caplog.text


async def test_repeated_add_opens_one_operation(client, idp, world):
    await _setup(client, idp, world)
    c = await _api(client, [READ])
    url, key = f"/mcp/api/connections/{c['id']}/operations", CSRF | {"Idempotency-Key": "anahtar-1"}
    assert _error(await client.post(url, json={**READ, "path": "/../x"}, headers=key)) == (422, "api_spec_invalid")
    first, again = [await client.post(url, json=READ, headers=key) for _ in range(2)]   # reddedilen anahtar serbest
    assert (first.status_code, again.status_code, first.json()) == (201, 201, again.json())
    assert first.json()["operation"]["name"] == "izin_2"
    assert [o.name for o in world.api_connections[UUID(c["id"])]["ops"]] == ["izin", "izin_2"]
    assert "GIZLI" not in str(world.idempotency)
    assert _error(await client.post(url, json={**READ, "path": "/baska"}, headers=key)) == (
        422, "idempotency_key_reused")
    await client.delete(f"{url}/izin_2", headers=CSRF)
    assert _error(await client.post(url, json=READ, headers=key)) == (404, "not_found")


async def test_paths_stay_under_the_base(client, idp, world):
    await _setup(client, idp, world)
    c = await _api(client, [READ])
    url = f"/mcp/api/connections/{c['id']}/operations"
    for path in ("/../admin", "/a/./b", "/%2e%2e/admin"):
        assert _error(await client.post(url, json={**READ, "path": path}, headers=CSRF)) == (422, "api_spec_invalid")
        assert _error(await client.put(f"{url}/izin", json=_put(READ, path=path), headers=CSRF)) == (
            422, "api_spec_invalid")


async def test_pending_opening_names_the_request_and_dies_with_the_old_name(client, idp, world, mcp_gw, resolver):
    """G-K10, D-E9: onaylayan yöntemi ve yolu görür; istek beklerken uç değişirse onay 409, hiçbir şey açılmaz."""
    t = await _two_admins(client, idp, world)
    c = await _api(client, [WRITE])
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": [], "write_tools": ["talep_ac"]},
                         headers=CSRF)
    assert r.status_code == 202, r.text
    request = r.json()["change_request"]
    assert "talep_ac (POST /talepler)" in [s["after"] for s in request["summary"]]
    r = await client.put(f"/mcp/api/connections/{c['id']}/operations/talep_ac", json=_put(WRITE, path="/sil"),
                         headers=CSRF)
    assert r.json()["operation"]["name"] == "talep_ac_2"
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{request['id']}/approve", headers=CSRF)
    assert _error(r) == (409, "change_request_stale")
    assert world.mcp[UUID(c["id"])][1].write_tools == ()


async def test_two_hundred_tools_can_be_opened(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    world.api_ops_max = 201
    names = [f"uc_{i}" for i in range(200)]
    c = await _api(client, [{**READ, "name": n} for n in names])
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    r = await client.post(f"/mcp/api/connections/{c['id']}/operations", json={**READ, "name": "uc_200"}, headers=CSRF)
    assert r.status_code == 201, r.text
    for count in (51, 200):
        r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": names[:count]}, headers=CSRF)
        assert r.status_code == 200 and len(r.json()["enabled_tools"]) == count
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": [*names, "uc_200"]}, headers=CSRF)
    assert _error(r) == (422, "validation_error")


async def test_member_and_other_tenant(client, idp, world):
    t = await _setup(client, idp, world)
    c = await _api(client, [READ])
    url = f"/mcp/api/connections/{c['id']}/operations"

    async def refused(expected):
        assert _error(await client.post(url, json=READ, headers=CSRF)) == expected
        assert _error(await client.put(f"{url}/izin", json=_put(READ), headers=CSRF)) == expected
        assert _error(await client.delete(f"{url}/izin", headers=CSRF)) == expected
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    await refused((403, "forbidden"))
    await _setup(client, idp, world, slug="globex")
    await refused((404, "not_found"))
