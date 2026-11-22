"""YT3 adım 5 — silme (K12, K13) HTTP'de: koleksiyon arşivi (arama / sohbet / yükleme yok, yalnızca düzenleyen
görür, geri alınır), etki ekranı, kalıcı silme yalnızca arşivden ve sahip izni ya da `siler` kademesiyle;
`düzenler` kalıcı silemez; kurumda dört göz açıkken kaynak düzeyindeki silme onaya düşer, onaylanınca uygulanır;
asistanın kalıcı silmesi de `siler` kademesine açık."""
from dataclasses import replace
from uuid import UUID

from hisar_core.identity import Role
from modules.knowledge.contract import DocumentStatus
from modules.platform.contract import ApprovalRules
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_archive_api import _owner
from .test_assistants_api import _create, _setup
from .test_documents_api import PDF


async def _as(client, idp, world, t, subject, groups=(), role=Role.MEMBER):
    if subject not in world.users[t.id]:
        world.add_user(t, subject, role=role, groups=groups)
    await sign_in(client, idp, claims(subject))


def _ready(world):
    for i, d in list(world.documents.items()):
        world.documents[i] = replace(d, status=DocumentStatus.READY)


def _four_eyes(world, t):
    world.__dict__.setdefault("approvals", {}).setdefault("rules", {})[t.id] = ApprovalRules(publish=True)


async def _collection(client, **groups):
    r = await client.post("/collections", json={"name": "Arşivlik", **groups}, headers=CSRF)
    assert r.status_code == 201, r.text
    col = r.json()
    assert (await client.post(f"/collections/{col['id']}/documents", files={"file": ("a.pdf", PDF)},
                              headers=CSRF)).status_code == 202
    return col


async def test_archive_hides_blocks_use_and_unarchive_restores(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client)
    url = f"/collections/{col['id']}"
    r = await client.post(f"{url}/archive", headers=CSRF)                      # alım sürüyor: arşivlenmez
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_busy")
    _ready(world)
    assistant = await _create(client, [col["id"]], name="Arşiv Asistanı")
    impact = (await client.get(f"{url}/archive-impact")).json()
    assert impact == {"assistants": ["Arşiv Asistanı"], "documents": 1, "busy_documents": 0, "trashed_documents": 0,
                      "searches_30d": None}
    assert (await client.post(f"{url}/archive", headers=CSRF)).status_code == 204
    assert (await client.get("/collections")).json()[0]["archived_at"] is not None     # düzenleyen görür
    r = await client.post(f"{url}/documents", files={"file": ("b.pdf", PDF)}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_archived")
    r = await client.post(f"{url}/search", json={"query": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_archived")
    r = await client.post(f"{url}/chat", json={"messages": [{"role": "user", "content": "x"}]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_archived")
    assert any(a == "collection.archived" for tid, a, _, _ in world.audit if tid == t.id)

    await _as(client, idp, world, t, "u-uye")                                   # kullanır: arşivdekini görmez
    assert (await client.get("/collections")).json() == []

    await sign_in(client, idp, claims("u-acme"))
    r = await client.delete(url, headers=CSRF)                                   # yönetici: kalıcı silme yok
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    assert (await client.post(f"{url}/unarchive", headers=CSRF)).status_code == 204
    await _as(client, idp, world, t, "u-uye")
    assert [c["id"] for c in (await client.get("/collections")).json()] == [col["id"]]

    await _owner(client, idp, world, t)
    r = await client.delete(url, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_not_archived")
    await client.post(f"{url}/archive", headers=CSRF)
    assert (await client.delete(url, headers=CSRF)).status_code == 204          # sahip: modül izni, dört göz yok
    assert UUID(col["id"]) not in world.collections
    detail = next(d for tid, a, _, d in world.audit if tid == t.id and a == "collection.deleted")
    assert detail["via"] == "module" and detail["assistants"] == [assistant["name"]] and detail["documents"] == 1


async def test_delete_level_needs_approval_when_four_eyes_on_and_edit_level_cannot(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, edit_groups=["bilgi"], delete_groups=["kurul"])
    url = f"/collections/{col['id']}"
    _ready(world)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)                              # onaylayan
    await _as(client, idp, world, t, "u-bilgi", ("bilgi",))                     # düzenler: arşivler, kalıcı silemez
    assert (await client.post(f"{url}/archive", headers=CSRF)).status_code == 204
    r = await client.delete(url, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")

    _four_eyes(world, t)
    await _as(client, idp, world, t, "u-kurul", ("kurul/baskan",))              # siler grubunun alt grubu
    r = await client.delete(url, headers=CSRF)
    assert r.status_code == 202, r.text
    cr = r.json()["change_request"]
    assert cr["kind"] == "resource_delete" and cr["target_label"] == "Arşivlik"
    assert UUID(col["id"]) in world.collections                                 # uygulanmadı

    await sign_in(client, idp, claims("u-ikinci"))
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "approved", r.text
    assert UUID(col["id"]) not in world.collections
    detail = next(d for tid, a, _, d in world.audit if tid == t.id and a == "collection.deleted")
    assert detail["via"] == "resource" and detail["requested_by"] == "u-kurul" and detail["by"] == "u-ikinci"


async def test_delete_level_deletes_directly_when_four_eyes_off_and_outsider_gets_404(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, allowed_groups=["kurul"], delete_groups=["kurul"])
    url = f"/collections/{col['id']}"
    _ready(world)
    await client.post(f"{url}/archive", headers=CSRF)
    await _as(client, idp, world, t, "u-disari", ("satis",))
    assert (await client.delete(url, headers=CSRF)).status_code == 404          # varlık sızmaz
    await _as(client, idp, world, t, "u-kurul", ("kurul",))
    assert (await client.delete(url, headers=CSRF)).status_code == 204


async def test_assistant_delete_opens_to_delete_level(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    await client.post(f"/assistants/{a['id']}/archive", json={}, headers=CSRF)
    aid = UUID(a["id"])
    tid, record = world.assistants[aid]
    world.assistants[aid] = (tid, replace(record, allowed_groups=("ik",), delete_groups=("ik/kurul",)))
    await _as(client, idp, world, t, "u-disari", ("satis",))
    assert (await client.delete(f"/assistants/{a['id']}", headers=CSRF)).status_code == 404
    await _as(client, idp, world, t, "u-ik", ("ik",))
    r = await client.delete(f"/assistants/{a['id']}", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")    # kullanır: silemez
    _four_eyes(world, t)
    await _as(client, idp, world, t, "u-kurul", ("ik/kurul",))
    r = await client.delete(f"/assistants/{a['id']}", headers=CSRF)
    assert r.status_code == 202 and r.json()["change_request"]["kind"] == "resource_delete"
    world.__dict__["approvals"]["rules"][t.id] = ApprovalRules()
    world.__dict__["approvals"]["requests"].clear()
    assert (await client.delete(f"/assistants/{a['id']}", headers=CSRF)).status_code == 204
    detail = next(d for x, act, _, d in world.audit if x == t.id and act == "assistant.deleted")
    assert detail["via"] == "resource"
