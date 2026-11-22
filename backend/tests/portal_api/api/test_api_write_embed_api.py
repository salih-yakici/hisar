"""HTTP sözleşmesi (ADR-046): asistanın API'de yazma kipleri, gömülü pencerede onaylı yazma (ziyaretçi kimliği),
pencerede onay iletimi ve üretilen dosyayı indirme."""
from uuid import uuid4

from modules.conversations.contract import ChatAnswer, ChatFile, ChatUsage, PendingActionInfo
from tests.contracts.core.fakes import now

from .conftest import CSRF
from .test_assistants_api import _setup
from .test_embed_api import ORIGIN, _session
from .test_mcp_api import _approve, _connect

DEF = {"model": "strong", "system_prompt": "İK asistanı.", "tools": [], "mcp": ["ik-sistemi"], "mcp_write": True}


async def _write_assistant(client, idp, world, mcp_gw, resolver, **over):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    await client.put(f"/mcp/connections/{c['id']}/tools",
                     json={"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"]}, headers=CSRF)
    r = await client.post("/assistants", json={"name": "İK yazma", "definition": DEF | over}, headers=CSRF)
    return t, r


async def test_api_write_modes_validate_auto_list(client, idp, world, mcp_gw, resolver):
    _, r = await _write_assistant(client, idp, world, mcp_gw, resolver, api_write="auto",
                                  api_auto_tools=["baska_arac"])
    assert r.json()["error"]["code"] == "validation_error"                    # listede tanınmayan araç
    r = await client.post("/assistants", json={"name": "İK yazma 2", "definition": DEF | {
        "api_write": "auto", "api_auto_tools": ["izin_talebi_olustur"]}}, headers=CSRF)
    assert r.status_code == 201, r.text
    d = r.json()["definition"]
    assert (d["api_write"], d["api_auto_tools"]) == ("auto", ["izin_talebi_olustur"])
    r = await client.post("/assistants", json={"name": "İK yazma 3", "definition": DEF | {
        "mcp_write": False, "api_write": "approve"}}, headers=CSRF)
    assert r.json()["definition"]["api_write"] == "off"                       # onaylı yazma kapalıysa API'de de yok


async def test_embed_write_needs_assistant_write_and_visitor(client, idp, world, mcp_gw, resolver, gateway,
                                                             assistants, sandbox_files):
    t, r = await _write_assistant(client, idp, world, mcp_gw, resolver)
    a = r.json()
    await client.post(f"/assistants/{a['id']}/publish", json={"note": "İlk"}, headers=CSRF)
    url = f"/assistants/{a['id']}/embed"
    r = await client.put(url, json={"enabled": True, "allowed_origins": [ORIGIN], "write_enabled": True}, headers=CSRF)
    assert r.status_code == 200 and r.json()["write_enabled"] is True
    key = (await client.post("/api-keys", json={"name": "ik-uygulamasi"}, headers=CSRF)).json()["key"]
    bad = await _session(client, key, a["slug"], user={"id": "boşluk var"})
    assert bad.json()["error"]["code"] == "validation_error"
    anon = (await _session(client, key, a["slug"])).json()["token"]
    named = (await _session(client, key, a["slug"], user={"id": "P-1002", "name": "Ayşe"})).json()["token"]

    await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "izin aç"}]},
                      headers={"Authorization": f"Bearer {anon}"})
    meta = assistants.calls[-1]["metadata"]
    assert "hisar_embed_write" not in meta and "hisar_embed_user" not in meta and meta["hisar_embed_session"]

    aid = uuid4()
    assistants.next_answers = [ChatAnswer("Onayın gerekiyor.", (), (), ChatUsage(1, 1), pending_action=PendingActionInfo(
        aid, "İK sistemi", "izin_talebi_olustur", {"gun": 3}, now()))]
    r = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "izin aç"}]},
                          headers={"Authorization": f"Bearer {named}"})
    meta = assistants.calls[-1]["metadata"]
    assert meta["hisar_embed_write"] is True and meta["hisar_embed_user"] == "P-1002"
    assert r.json()["pending_action"]["tool"] == "izin_talebi_olustur"
    await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "izin aç"}],
                                              "action": {"id": str(aid), "decision": "approve"}},
                      headers={"Authorization": f"Bearer {named}"})
    assert assistants.calls[-1]["metadata"]["hisar_action"] == {"id": str(aid), "decision": "approve"}

    # Asistanda onaylı yazma kapatılınca pencerede yazma açılamaz
    r = await client.post("/assistants", json={"name": "Okuma", "definition": DEF | {"mcp_write": False}},
                          headers=CSRF)
    b = r.json()
    await client.post(f"/assistants/{b['id']}/publish", json={"note": "İlk"}, headers=CSRF)
    r = await client.put(f"/assistants/{b['id']}/embed",
                         json={"enabled": True, "allowed_origins": [ORIGIN], "write_enabled": True}, headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"


async def test_embed_file_download_only_for_its_session_or_visitor(client, idp, world, mcp_gw, resolver, gateway,
                                                                    assistants, sandbox_files):
    from apps.portal_api.views.embed import token_digest
    from modules.harness.contract import GeneratedFile
    t, r = await _write_assistant(client, idp, world, mcp_gw, resolver)
    a = r.json()
    await client.post(f"/assistants/{a['id']}/publish", json={"note": "İlk"}, headers=CSRF)
    await client.put(f"/assistants/{a['id']}/embed", json={"enabled": True, "allowed_origins": [ORIGIN]}, headers=CSRF)
    key = (await client.post("/api-keys", json={"name": "app"}, headers=CSRF)).json()["key"]
    token = (await _session(client, key, a["slug"])).json()["token"]
    other = (await _session(client, key, a["slug"])).json()["token"]
    sid = (token_digest(token) or "")[:16]
    from datetime import timedelta
    fid = uuid4()
    f = GeneratedFile(fid, f"embedsess:{sid}", a["slug"], "rapor.xlsx", 4,
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"generated/{t.id}/{fid}",
                      now(), now() + timedelta(days=7))
    world.__dict__.setdefault("generated_files", {})[fid] = (t.id, f)
    sandbox_files.generated[f.object_key] = b"XLSX"
    r = await client.get(f"/embed/v1/files/{fid}", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.content == b"XLSX" and r.headers["content-disposition"].startswith("attachment")
    r = await client.get(f"/embed/v1/files/{fid}", headers={"Authorization": f"Bearer {other}"})
    assert r.json()["error"]["code"] == "file_not_found"                     # başka oturum
    # Pencere yanıtında dosya kartı
    assistants.next_answers = [ChatAnswer("Hazır.", (), (), ChatUsage(1, 1),
                                          files=(ChatFile(fid, "rapor.xlsx", 4, "application/x"),))]
    r = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "rapor"}]},
                          headers={"Authorization": f"Bearer {token}"})
    assert r.json()["files"] == [{"id": str(fid), "name": "rapor.xlsx", "size": 4}]
