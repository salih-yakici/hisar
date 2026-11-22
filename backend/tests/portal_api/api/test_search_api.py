"""HTTP sözleşmesi: koleksiyonda arama denemesi (docs/03 › Koleksiyonlar ve dokümanlar)."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_documents_api import _admin, _collection


async def test_admin_searches_with_collection_groups(client, idp, world, search, gateway):
    t = await _admin(client, idp, world, groups=("yonetim",))
    world.team_ids[t.id] = "team-acme"
    col = await _collection(client, "İK", ["ik"])
    r = await client.post(f"/collections/{col['id']}/search", json={"query": "yıllık izin"}, headers=CSRF)
    assert r.status_code == 200, r.text
    chunk = r.json()["chunks"][0]
    assert chunk["filename"] == "izin.md" and chunk["heading_path"] == ["İzin", "Madde 3"]
    call = search.calls[0]
    assert [str(c) for c in call["collection_ids"]] == [col["id"]] and call["top_k"] == 8
    assert call["caller_key"].startswith("sk-")       # M2 adım 5 (K7a): kurumun çağrı anahtarı, sistem anahtarı değil
    # SG F0: kurum ve gruplar istekte değil anahtarda; yönetici koleksiyonun tümünü görür
    assert gateway.chat_secrets[call["caller_key"]][1] == ("yonetim", "ik")
    assert "tenant_id" not in call and "groups" not in call


async def test_member_searches_with_own_groups_and_hidden_is_404(client, idp, world, search, gateway):
    t = await _admin(client, idp, world)
    world.team_ids[t.id] = "team-acme"
    gizli = await _collection(client, "Hukuk", ["hukuk"])
    genel = await _collection(client, "Genel")
    world.add_user(t, "u-uye", role=Role.MEMBER, groups=("ik",))
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post(f"/collections/{gizli['id']}/search", json={"query": "fesih"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    r = await client.post(f"/collections/{genel['id']}/search", json={"query": "fesih"}, headers=CSRF)
    assert r.status_code == 200 and gateway.chat_secrets[search.calls[-1]["caller_key"]][1] == ("ik",)
    assert len(search.calls) == 1                                         # gizli koleksiyon rag'e hiç gitmedi


async def test_cross_tenant_collection_is_404(client, idp, world, search):
    await _admin(client, idp, world, "acme")
    col = await _collection(client)
    await _admin(client, idp, world, "rakip")
    r = await client.post(f"/collections/{col['id']}/search", json={"query": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found") and search.calls == []


async def test_rate_limit_validation_and_unavailable(client, idp, world, search, limiter):
    t = await _admin(client, idp, world)
    world.team_ids[t.id] = "team-acme"
    col = await _collection(client)
    url = f"/collections/{col['id']}/search"
    for body in ({"query": ""}, {"query": "x" * 501}, {"query": "x", "top_k": 21}):
        assert (await client.post(url, json=body, headers=CSRF)).json()["error"]["code"] == "validation_error"
    search.down = True
    r = await client.post(url, json={"query": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "search_unavailable")
    search.down = False
    limiter.counts[f"search:{next(iter(world.tenants))}"] = 60
    r = await client.post(url, json={"query": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (429, "rate_limited")


async def test_search_requires_csrf(client, idp, world):
    await _admin(client, idp, world)
    col = await _collection(client)
    r = await client.post(f"/collections/{col['id']}/search", json={"query": "x"})
    assert r.json()["error"]["code"] == "csrf_required"
