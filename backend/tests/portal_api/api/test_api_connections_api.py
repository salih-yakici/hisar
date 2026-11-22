"""H11 (ADR-051) HTTP sözleşmesi: REST API bağlantısı — önizleme (spec metni / adres / elle uç), bağlama (köprü
adresi LiteLLM'e, sır şifreli, operatör onayı bekler), ayrıntı, kimlik, deneme (yalnızca okuma), sınır, yetki."""
import json
from uuid import UUID

from hisar_core.identity import Role
from hisar_core.secretbox import SecretBox
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

SPEC = json.dumps({
    "openapi": "3.0.3", "info": {"title": "İK", "version": "1"}, "servers": [{"url": "https://ik.firma.com.tr/v1"}],
    "paths": {"/izin/{no}": {"get": {"operationId": "izinBakiyesi",
                                     "summary": "Personel numarasına göre kalan yıllık izin gününü getirir",
                                     "parameters": [{"name": "no", "in": "path", "required": True}]}},
              "/talepler": {"post": {"operationId": "talepOlustur",
                                     "summary": "Personel adına izin talebi oluşturur; gün ve personel numarasıyla",
                                     "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}}}},
              "/talepler/{id}": {"delete": {"operationId": "talepSil", "summary": "Talebi siler"}}}})
BASE = {"name": "İK REST", "base_url": "https://ik.firma.com.tr/v1", "auth": "api_key_header",
        "auth_name": "X-API-Key", "secret": "  gizli-anahtar  "}


async def test_preview_spec_url_and_manual(client, idp, world, api_bridge):
    await _setup(client, idp, world)
    r = await client.post("/mcp/api/preview", json={"kind": "openapi", "spec_text": SPEC}, headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["servers"] == ["https://ik.firma.com.tr/v1"]
    assert {o["name"]: o["kind"] for o in body["operations"]} == {
        "izinBakiyesi": "read", "talepOlustur": "write", "talepSil": "destructive"}
    api_bridge.specs["https://ik.firma.com.tr/openapi.json"] = SPEC
    r = await client.post("/mcp/api/preview", json={"kind": "openapi",
                                                    "spec_url": "https://ik.firma.com.tr/openapi.json"}, headers=CSRF)
    assert len(r.json()["operations"]) == 3
    for bad in ("https://10.0.0.1/spec", "http://ik.firma.com.tr/spec"):                 # iç adres, düz http
        r = await client.post("/mcp/api/preview", json={"kind": "openapi", "spec_url": bad}, headers=CSRF)
        assert r.status_code == 422, bad
    manual = {"kind": "manual", "operations": [{"method": "get", "path": "/stok/{kod}",
              "description": "Ürün koduna göre depodaki güncel stok miktarını getirir.",
              "params": [{"name": "kod", "in": "path"}]}]}
    r = await client.post("/mcp/api/preview", json=manual, headers=CSRF)
    assert r.json()["operations"][0]["name"] == "get_stok_kod"
    manual["operations"][0]["description"] = "kısa"
    r = await client.post("/mcp/api/preview", json=manual, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "api_spec_invalid")


async def test_connect_registers_bridge_encrypts_secret_and_waits_for_operator(client, idp, world, mcp_gw,
                                                                              api_bridge):
    t = await _setup(client, idp, world)
    r = await client.post("/mcp/api/connections", json={
        **BASE, "source": {"kind": "openapi", "spec_text": SPEC}, "selected": ["izinBakiyesi", "talepOlustur"],
        "kinds": {"izinBakiyesi": "write"}}, headers=CSRF)
    assert r.status_code == 201, r.text
    c = r.json()
    assert (c["kind"], c["status"], c["url"]) == ("api", "pending", "https://ik.firma.com.tr/v1")
    (server,) = mcp_gw.servers.values()
    assert server["url"] == f"http://api-bridge:8500/t/{t.id}/c/{c['id']}/mcp" and server["auth"] == "bearer"
    stored = world.api_connections[UUID(c["id"])]
    assert "gizli" not in stored["secret_enc"]
    assert SecretBox("t" * 40).open(stored["secret_enc"], c["id"]) == "gizli-anahtar"            # kırpıldı
    detail = (await client.get(f"/mcp/api/connections/{c['id']}")).json()
    assert {o["name"]: o["kind"] for o in detail["operations"]} == {"izinBakiyesi": "write",     # daraltıldı
                                                                     "talepOlustur": "write"}
    assert detail["auth_name"] == "X-API-Key" and "secret" not in json.dumps(detail)
    r = await client.post("/mcp/api/connections", json={
        **BASE, "name": "İK 2", "source": {"kind": "openapi", "spec_text": SPEC},
        "kinds": {"talepOlustur": "read"}}, headers=CSRF)                                         # genişletme yok
    assert (r.status_code, r.json()["error"]["code"]) == (422, "api_spec_invalid")

    # MCP kimlik ucu API bağlantısında kullanılmaz; kendi ucu sırrı yeniler
    r = await client.put(f"/mcp/connections/{c['id']}/credentials", json={"auth": "bearer", "secret": "x"},
                         headers=CSRF)
    assert r.status_code == 409
    r = await client.put(f"/mcp/api/connections/{c['id']}/credentials",
                         json={"auth": "bearer", "secret": "yeni"}, headers=CSRF)
    assert r.status_code == 200
    assert SecretBox("t" * 40).open(world.api_connections[UUID(c["id"])]["secret_enc"], c["id"]) == "yeni"


async def test_try_only_read_and_validation(client, idp, world, api_bridge):
    await _setup(client, idp, world)
    c = (await client.post("/mcp/api/connections", json={**BASE, "source": {"kind": "openapi", "spec_text": SPEC}},
                           headers=CSRF)).json()
    r = await client.post(f"/mcp/api/connections/{c['id']}/try", json={"name": "izinBakiyesi",
                                                                      "arguments": {"no": "1001"}}, headers=CSRF)
    assert r.json() == {"text": '{"kalan": 14}', "is_error": False}
    r = await client.post(f"/mcp/api/connections/{c['id']}/try", json={"name": "talepOlustur"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "api_call_invalid")
    for bad in ({**BASE, "auth": "api_key_header", "auth_name": None}, {**BASE, "auth": "basic", "secret": "x"},
                {**BASE, "base_url": "https://192.168.1.5/api"}, {**BASE, "name": "İK 9", "auth": "bearer",
                                                                 "secret": ""}):
        r = await client.post("/mcp/api/connections", json={**bad, "source": {"kind": "openapi",
                                                                             "spec_text": SPEC}}, headers=CSRF)
        assert r.status_code == 422, bad
    world.api_ops_max = 1
    r = await client.post("/mcp/api/connections", json={**BASE, "name": "Çok", "source": {
        "kind": "openapi", "spec_text": SPEC}}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "api_operation_limit_reached")


async def test_member_cannot_and_other_tenant_cannot_see(client, idp, world):
    t = await _setup(client, idp, world)
    c = (await client.post("/mcp/api/connections", json={**BASE, "source": {"kind": "openapi", "spec_text": SPEC}},
                           headers=CSRF)).json()
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/mcp/api/preview", json={"kind": "openapi", "spec_text": SPEC}, headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"
    await _setup(client, idp, world, slug="globex")
    assert (await client.get(f"/mcp/api/connections/{c['id']}")).status_code == 404
