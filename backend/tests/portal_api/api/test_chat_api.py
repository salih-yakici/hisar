"""HTTP sözleşmesi: Asistana sor (docs/03) — portal sohbet anahtarı, görünürlük, sınırlar."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_documents_api import _admin, _collection

ASK = {"messages": [{"role": "user", "content": "Yıllık izin kaç gün?"}]}


async def _setup(client, idp, world, slug="acme", groups=()):
    t = await _admin(client, idp, world, slug, groups=groups)
    world.team_ids[t.id] = f"team-{slug}"
    return t


async def test_ask_mints_tenant_chat_key_with_groups_and_reuses_it(client, idp, world, gateway, assistants):
    t = await _setup(client, idp, world, groups=("yonetim",))
    col = await _collection(client, "İK", ["ik"])
    r = await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"] == "On dört gün [1]." and body["sources"][0]["filename"] == "izin.md"
    assert body["steps"] == [{"tool": "search_documents", "arguments": {"query": "yıllık izin"}, "ok": True,
                             "error": None, "pending": False, "message": None,
                             "count": None, "empty": False, "dry_run": False, "output": None, "steps": [], "link": None,
                             "duration_ms": None, "catalog": None, "title": None, "found_titles": None}]
    call = assistants.calls[0]
    assert call["assistant"] == "assistant:document-assistant" and [str(c) for c in call["collection_ids"]] == [col["id"]]
    assert call["groups"] == ("yonetim", "ik")                               # aramadaki gruplarla aynı kural
    key_id = gateway.chat_secrets[call["key"]][0]
    assert gateway.keys[key_id].team_id == "team-acme"                       # harcama kiracıya (ADR-009)

    await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    assert len(gateway.chat_secrets) == 1 and assistants.calls[1]["key"] == call["key"]   # önbellekten
    # Sohbet anahtarı müşterinin anahtar listesinde görünmez
    assert (await client.get("/api-keys")).json() == []
    assert t is not None


async def test_dropped_key_is_replaced_once_and_old_deleted(client, idp, world, gateway, assistants, chat_keys):
    await _setup(client, idp, world)
    col = await _collection(client)
    await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    old_secret = assistants.calls[0]["key"]
    old_id = gateway.chat_secrets[old_secret][0]
    gateway.keys.pop(old_id)                                                 # LiteLLM'de süresi doldu
    r = await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    assert r.status_code == 200 and assistants.calls[-1]["key"] != old_secret


async def test_member_hidden_collection_and_cross_tenant_are_404(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    gizli = await _collection(client, "Hukuk", ["hukuk"])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post(f"/collections/{gizli['id']}/chat", json=ASK, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    await _setup(client, idp, world, "rakip")
    r = await client.post(f"/collections/{gizli['id']}/chat", json=ASK, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert assistants.calls == []


async def test_validation_rate_limit_and_unavailable(client, idp, world, assistants, limiter):
    t = await _setup(client, idp, world)
    col = await _collection(client)
    url = f"/collections/{col['id']}/chat"
    for body in ({"messages": []}, {"messages": [{"role": "system", "content": "x"}]},
                 {"messages": [{"role": "user", "content": "x" * 60001}]},      # kurum sınırı + 1 (GSA)
                 {"messages": [{"role": "user", "content": "x" * 100001}]},     # şema tavanı + 1
                 {"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]},
                 {"messages": [{"role": "user", "content": "   "}]}):
        r = await client.post(url, json=body, headers=CSRF)
        assert r.json()["error"]["code"] == "validation_error", body
    assistants.down = True
    r = await client.post(url, json=ASK, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "assistant_unavailable")
    assistants.down = False
    limiter.counts[f"agent:{t.id}"] = 30
    r = await client.post(url, json=ASK, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (429, "rate_limited")


async def test_tenant_without_team_cannot_chat(client, idp, world):
    await _admin(client, idp, world)
    col = await _collection(client)
    r = await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    assert r.json()["error"]["code"] == "tenant_not_active"


async def test_expired_cache_mints_new_key_and_deletes_previous(client, idp, world, gateway, assistants, chat_keys):
    await _setup(client, idp, world)
    col = await _collection(client)
    await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    old_id = gateway.chat_secrets[assistants.calls[0]["key"]][0]
    chat_keys.secrets.clear()                                                # Redis'teki ham anahtar düştü
    await client.post(f"/collections/{col['id']}/chat", json=ASK, headers=CSRF)
    assert old_id not in gateway.keys and len([k for k in gateway.keys.values() if k.purpose]) == 1
