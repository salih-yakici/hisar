"""YT3 adım 4 — koleksiyon kademeleri HTTP'de: kullanır / görür / düzenler / siler; erişimi yalnızca modül izni
değiştirir; kullanamayan 404 (varlık sızmaz), kademesi yetmeyen 403; alt grup üyesi üst grubun kademesini alır."""
from dataclasses import replace

from hisar_core.identity import Role
from hisar_core.permissions import permissions_for_role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_documents_api import PDF, _admin


async def _as(client, idp, world, tenant, subject, groups=()):
    world.add_user(tenant, subject, role=Role.MEMBER, groups=groups)
    await sign_in(client, idp, claims(subject))


async def _levels(client):
    r = await client.post("/collections", json={
        "name": "Bütçe", "allowed_groups": ["finans"], "view_groups": ["denetim"],
        "edit_groups": ["finans/yonetim"], "delete_groups": []}, headers=CSRF)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["access"] == "edit"                                     # yönetici: modül izni → düzenler
    assert (body["view_groups"], body["edit_groups"], body["delete_groups"]) == (["denetim"], ["finans/yonetim"], [])
    doc = await client.post(f"/collections/{body['id']}/documents", files={"file": ("plan.pdf", PDF)}, headers=CSRF)
    assert doc.status_code == 202
    return body, doc.json()["document"]


async def test_levels_gate_each_endpoint(client, idp, world, store):
    t = await _admin(client, idp, world)
    col, doc = await _levels(client)
    url = f"/collections/{col['id']}"

    await _as(client, idp, world, t, "u-disari", ("satis",))           # grup dışı: varlık sızmaz
    assert (await client.get("/collections")).json() == []
    for method, path, kw in [("get", f"{url}/documents", {}), ("patch", url, {"json": {"name": "x"}}),
                             ("get", f"/documents/{doc['id']}/content", {}),
                             ("delete", f"/documents/{doc['id']}", {})]:
        r = await getattr(client, method)(path, **({"headers": CSRF} | kw if method != "get" else kw))
        assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found"), path

    await _as(client, idp, world, t, "u-finans", ("finans",))          # kullanır: arar, tanımı görmez
    listed = (await client.get("/collections")).json()
    assert [(c["access"], c["view_groups"], c["edit_groups"]) for c in listed] == [("use", None, None)]
    for method, path, kw in [("get", f"{url}/documents", {}), ("get", f"/documents/{doc['id']}/content", {}),
                             ("patch", url, {"json": {"name": "x"}}), ("delete", f"/documents/{doc['id']}", {})]:
        r = await getattr(client, method)(path, **({"headers": CSRF} | kw if method != "get" else kw))
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), path
    r = await client.post(f"{url}/documents", files={"file": ("b.pdf", PDF)}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")

    await _as(client, idp, world, t, "u-denetci", ("denetim",))        # görür: doküman listesi, yükleyemez
    assert (await client.get("/collections")).json()[0]["access"] == "view"
    assert (await client.get(f"{url}/documents")).status_code == 200
    r = await client.post(f"{url}/documents", files={"file": ("b.pdf", PDF)}, headers=CSRF)
    assert r.status_code == 403

    await _as(client, idp, world, t, "u-butce", ("finans/yonetim/butce",))   # düzenler grubunun alt grubu
    assert (await client.get("/collections")).json()[0]["access"] == "edit"
    r = await client.post(f"{url}/documents", files={"file": ("b.pdf", PDF)}, headers=CSRF)
    assert r.status_code == 202, r.text
    r = await client.patch(url, json={"name": "Bütçe 2027", "allowed_groups": ["finans"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["name"] == "Bütçe 2027"   # aynı erişimle form: düzenleyen kaydeder
    assert r.json()["view_groups"] is None                              # kademe grupları yalnızca modül iznine
    for change in ({"allowed_groups": []}, {"view_groups": ["satis"]}, {"delete_groups": ["finans/yonetim"]},
                   {"api_access": True}):
        r = await client.patch(url, json=change, headers=CSRF)          # kimse kendini genişletemez (K2/K4)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), change
    r = await client.post("/collections", json={"name": "Yeni"}, headers=CSRF)
    assert r.status_code == 403                                         # oluşturma modül izninde


async def test_level_lists_are_bounded_and_audited(client, idp, world):
    t = await _admin(client, idp, world)
    world.resource_groups_max = 2
    r = await client.post("/collections", json={"name": "X", "view_groups": ["a", "b", "c"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    col = (await client.post("/collections", json={"name": "X", "view_groups": ["a"]}, headers=CSRF)).json()
    r = await client.patch(f"/collections/{col['id']}", json={"edit_groups": ["a", "b", "c"]}, headers=CSRF)
    assert r.status_code == 422
    r = await client.patch(f"/collections/{col['id']}", json={"edit_groups": ["b"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["edit_groups"] == ["b"]
    updated = [d for tid, a, _, d in world.audit if tid == t.id and a == "collection.updated"][-1]
    assert updated["old_edit_groups"] == [] and updated["edit_groups"] == ["b"] and "view_groups" not in updated


async def test_delete_permission_alone_cannot_edit_but_purges_archived(client, idp, world):
    """Karar 10 (TL 2026-11-21): silme izni düzenleme vermez; bütün koleksiyonları ve arşivdekini görür, kalıcı siler."""
    t = await _admin(client, idp, world)
    r = await client.post("/collections", json={"name": "Eski", "allowed_groups": ["finans"]}, headers=CSRF)
    url = f"/collections/{r.json()['id']}"
    assert (await client.post(f"{url}/archive", headers=CSRF)).status_code == 204
    u = world.add_user(t, "u-silici", role=Role.MEMBER, groups=("satis",))
    world.users[t.id]["u-silici"] = replace(u, permissions=permissions_for_role("member") | {"knowledge.collections.delete"})
    await sign_in(client, idp, claims("u-silici"))
    [got] = (await client.get("/collections")).json()
    assert got["access"] == "view" and got["archived_at"]                # arşivdekini görür
    for method, path, kw in [("patch", url, {"json": {"name": "x"}}), ("post", f"{url}/unarchive", {})]:
        r = await getattr(client, method)(path, headers=CSRF, **kw)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), path
    assert (await client.delete(url, headers=CSRF)).status_code == 204
    assert (await client.get("/collections")).json() == []


async def test_view_level_sees_archived_collection_like_assistant(client, idp, world):
    """Denetim bulgusu 5 (TL 2026-11-21): arşivdeki koleksiyon görür ve üstüne listelenir (asistanla aynı kural);
    kullanır kademesi arşivdekini görmez."""
    t = await _admin(client, idp, world)
    r = await client.post("/collections", json={"name": "Arşiv", "allowed_groups": ["finans"],
                                                "view_groups": ["denetim"]}, headers=CSRF)
    url = f"/collections/{r.json()['id']}"
    assert (await client.post(f"{url}/archive", headers=CSRF)).status_code == 204
    await _as(client, idp, world, t, "u-goren", ("denetim",))
    [got] = (await client.get("/collections")).json()
    assert got["access"] == "view" and got["archived_at"]
    await _as(client, idp, world, t, "u-kullanan", ("finans",))
    assert (await client.get("/collections")).json() == []
