"""HTTP sözleşmesi: asistan arşivi (AR, ADR-074) — arşivle / çıkar, süren iş engeli ve iptal, etki listesi, arşivdeki
asistan sohbette çalışmaz (konuşma okunur), üye görmez, kalıcı silme yalnızca arşivden / sahip / engelsiz."""
from dataclasses import replace

from hisar_core.identity import Role
from hisar_core.permissions import permissions_for_role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


async def _owner(client, idp, world, t):
    """Rol Keycloak'ta sahibe çevrildi: izdüşüm güncellenir, yeni oturum yeni izinleri taşır (YT1)."""
    u = next(iter(world.users[t.id].values()))
    world.users[t.id][u.subject] = replace(u, role=Role.OWNER, permissions=permissions_for_role("owner"))
    await sign_in(client, idp, claims(u.subject))


async def test_archive_blocks_chat_hides_from_members_and_unarchive_restores(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    r = await client.post(f"/assistants/{a['id']}/archive", json={}, headers=CSRF)
    assert r.status_code == 204
    got = (await client.get(f"/assistants/{a['id']}")).json()
    assert got["archived_at"] is not None
    r = await client.post(f"/assistants/{a['id']}/chat", json={"messages": [{"role": "user", "content": "x"}]},
                          headers=CSRF)
    assert r.status_code == 409 and r.json()["error"]["code"] == "assistant_archived"
    assert any(act == "assistant.archived" for tid, act, _, _ in world.audit if tid == t.id)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert a["id"] not in {x["id"] for x in (await client.get("/assistants")).json()}
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.post(f"/assistants/{a['id']}/unarchive", headers=CSRF)).status_code == 204
    assert (await client.get(f"/assistants/{a['id']}")).json()["archived_at"] is None


async def test_busy_assistant_needs_cancel_and_impact_lists_dependants(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    world.busy_runs = {(t.id, a["slug"]): 2}
    impact = (await client.get(f"/assistants/{a['id']}/archive-impact")).json()
    assert impact["busy_runs"] == 2 and impact["tasks"] == 0 and impact["delegated_by"] == []
    r = await client.post(f"/assistants/{a['id']}/archive", json={}, headers=CSRF)
    assert r.status_code == 409 and r.json()["error"]["code"] == "assistant_busy"
    assert (await client.get(f"/assistants/{a['id']}")).json()["archived_at"] is None
    r = await client.post(f"/assistants/{a['id']}/archive", json={"cancel_runs": True}, headers=CSRF)
    assert r.status_code == 204 and world.busy_runs == {}
    audit = next(d for tid, act, _, d in world.audit if tid == t.id and act == "assistant.archived")
    assert audit["cancelled_runs"] == 2


async def test_delete_only_archived_by_owner_and_not_while_used(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    r = await client.delete(f"/assistants/{a['id']}", headers=CSRF)
    assert r.status_code == 403                                                # yönetici kalıcı silemez (K1)
    await _owner(client, idp, world, t)
    r = await client.delete(f"/assistants/{a['id']}", headers=CSRF)
    assert r.json()["error"]["code"] == "assistant_not_archived"
    await client.post(f"/assistants/{a['id']}/archive", json={}, headers=CSRF)
    from uuid import UUID

    from modules.harness.domain.tasks import TaskDraft
    async with world(t.id) as uow:
        await uow.tasks.create(TaskDraft("Özet", UUID(a["id"]), "x", "0 8 * * *"), "u-acme")
    r = await client.delete(f"/assistants/{a['id']}", headers=CSRF)
    body = r.json()["error"]
    assert body["code"] == "assistant_delete_blocked" and {"field": "tasks", "issue": "1"} in body["details"]
    world.agent_tasks.clear()
    assert (await client.delete(f"/assistants/{a['id']}", headers=CSRF)).status_code == 204
    assert (await client.get(f"/assistants/{a['id']}")).status_code == 404
