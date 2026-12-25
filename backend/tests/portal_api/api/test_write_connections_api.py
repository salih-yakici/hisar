"""HTTP sözleşmesi (ARC adım 5, ADR-040 eki): asistanda sistem başına yazma izni `mcp_write_connections` — alanı bilmeyen
istemci kayıtlı listeyi bozmaz, eklenen sistem kapalı başlar, kapanan sistemin araçları API otomatik listesinden düşer,
yazmanın genişlemesi dört göze takılır, geri yükleme saklı değeri aynen getirir."""
from dataclasses import replace
from uuid import UUID

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_mcp_api import CUSTOM, _approve, _connect

BASE = {"model": "strong", "system_prompt": "İK asistanı.", "tools": [], "mcp": ["ik-sistemi"], "mcp_write": True}
BOTH = ["ik-sistemi", "crm"]


async def _systems(client, idp, world, mcp_gw, resolver):
    """İki onaylı sistem, her birinde ayrı adlı açık yazma aracı; asistanı eski istemci (listesiz) kurar."""
    t = await _setup(client, idp, world)
    for body, tool in ((CUSTOM, "izin_talebi_olustur"), ({**CUSTOM, "name": "CRM"}, "musteri_ekle")):
        c = await _connect(client, body)
        await _approve(client, world, mcp_gw, resolver, t, c["id"])
        tenant, stored = world.mcp[UUID(c["id"])]
        world.mcp[UUID(c["id"])] = (tenant, replace(stored, write_tools=(tool,)))
    r = await client.post("/assistants", json={"name": "İK", "definition": BASE}, headers=CSRF)
    assert r.status_code == 201, r.text
    return t, r.json()


async def _put(client, a, **over):
    r = await client.put(f"/assistants/{a['id']}", json={"name": "İK", "definition": BASE | over, "collection_ids": []},
                         headers=CSRF)
    assert r.status_code == 200, r.text
    return _write(r.json())


def _write(assistant):
    d = assistant["definition"]
    return d["mcp_write"], d["mcp_write_connections"]


async def test_old_client_cannot_widen_or_erase_the_list(client, idp, world, mcp_gw, resolver):
    _, a = await _systems(client, idp, world, mcp_gw, resolver)
    assert _write(a) == (True, None)
    assert await _put(client, a) == (True, None)                                           # seçim aynı: eski kural
    assert await _put(client, a, mcp=BOTH) == (True, ["ik-sistemi"])                        # eklenen sistem kapalı
    assert await _put(client, a, mcp=BOTH, mcp_write_connections=None) == (True, ["ik-sistemi"])    # null = "alan yok"
    assert await _put(client, a, mcp=BOTH, mcp_write=False, mcp_write_connections=["crm"]) == (True, ["crm"])
    assert await _put(client, a, mcp=BOTH, mcp_write=False) == (False, [])
    assert await _put(client, a, mcp=BOTH) == (False, [])                                   # boş liste "hepsi" olmaz
    assert _write((await client.get(f"/assistants/{a['id']}")).json()) == (False, [])
    # Kopya: kaynak tanım listesiyle gider; olduğu gibi kurulur
    r = await client.post("/assistants", json={"name": "Kopya", "definition": BASE | {
        "mcp": BOTH, "mcp_write_connections": ["crm"]}}, headers=CSRF)
    assert _write(r.json()) == (True, ["crm"])


async def test_auto_tools_follow_the_writable_systems(client, idp, world, mcp_gw, resolver):
    _, a = await _systems(client, idp, world, mcp_gw, resolver)
    auto = {"mcp": BOTH, "api_write": "auto", "api_auto_tools": ["izin_talebi_olustur", "musteri_ekle"]}
    await _put(client, a, **auto, mcp_write_connections=BOTH)
    await _put(client, a, **auto, mcp_write_connections=["crm"])                            # kapanan sistemin aracı düşer
    d = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (d["api_write"], d["api_auto_tools"]) == ("auto", ["musteri_ekle"])
    r = await client.put(f"/assistants/{a['id']}", json={"name": "İK", "collection_ids": [], "definition": BASE | auto | {
        "mcp_write_connections": ["crm"]}}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")          # yazması kapalı sistemin aracı
    await _put(client, a, **auto | {"api_auto_tools": ["musteri_ekle"]}, mcp_write_connections=["ik-sistemi"])
    d = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (d["api_write"], d["api_auto_tools"]) == ("approve", [])                         # araç kalmadı: onaya döner


async def test_four_eyes_asks_for_new_writable_system_only(client, idp, world, mcp_gw, resolver):
    t, a = await _systems(client, idp, world, mcp_gw, resolver)
    publish = f"/assistants/{a['id']}/publish"
    assert (await client.post(publish, json={"note": "v1"}, headers=CSRF)).status_code == 200
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    await client.put("/tenants/me/publish-rules", json={"four_eyes_write": True}, headers=CSRF)
    await _put(client, a, mcp=BOTH)
    r = await client.post(publish, json={"note": "Sistem eklendi, yazması kapalı"}, headers=CSRF)
    assert r.status_code == 200, r.text
    await _put(client, a, mcp=BOTH, mcp_write_connections=BOTH)
    assert (await client.get(f"/assistants/{a['id']}/publish-check")).json()["needs_approval"] is True
    r = await client.post(publish, json={"note": "CRM yazması"}, headers=CSRF)
    assert r.status_code == 202, r.text
    row = next(s for s in r.json()["change_request"]["summary"] if s["field"] == "mcp_write_connections")
    assert (row["before"], row["after"]) == ('["ik-sistemi"]', '["ik-sistemi", "crm"]')
    # Acil geri yükleme onay istemez ve saklı değeri aynen getirir (alan yok → eski kural)
    r = await client.post(f"/assistants/{a['id']}/versions/1/restore", json={"note": "acil"}, headers=CSRF)
    assert r.status_code == 200 and _write(r.json()) == (True, None)


async def test_member_and_other_tenant_cannot_change_the_list(client, idp, world, mcp_gw, resolver):
    t, a = await _systems(client, idp, world, mcp_gw, resolver)
    body = {"name": "İK", "definition": BASE | {"mcp_write_connections": []}, "collection_ids": []}
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    await _setup(client, idp, world, "rakip")
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found")
