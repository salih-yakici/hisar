"""KS adım 12 HTTP sözleşmesi: asistan tanımında `guard_profile` ve `semantic_guard` (portal şeması `T | None = None`;
boş → kurum varsayılanı / açık). Başka kurumun profili 404 `guard_profile_not_found`; taban anlamsal kategori
zorluyorken `semantic_guard: false` 409 `guard_semantic_required`; biçimsiz kimlik 422. Guard'ın dar okuması sahte
kapsamla (kurumun işleminde `guard_reader`). KYR adım 6: `guard_enabled` (boş → açık; `false` → "Koruma kapalı",
profil seçiliyken 422)."""
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from apps.portal_api import dependencies as deps
from modules.guard.ports import FloorRecord, ProfileRecord
from tests.contracts.guard.fakes import FakeGuardProfiles, GuardStore

from .conftest import CSRF
from .test_assistants_api import _setup

DEFINITION = {"model": "strong", "system_prompt": "Sen Jira asistanısın.", "tools": []}


@pytest.fixture
def guard(client, world):
    store = GuardStore()

    @asynccontextmanager
    async def scope(tenant_id):
        async with world(tenant_id) as uow:
            uow.guard_reader = FakeGuardProfiles(store)
            yield uow
    client._transport.app.dependency_overrides[deps.get_scope] = lambda: scope  # type: ignore[attr-defined]
    return store


def _profile(store, tenant):
    pid, now = uuid4(), datetime.now(UTC)
    store.profiles[pid] = (tenant, ProfileRecord(pid, f"P-{pid.hex[:4]}", False, {}, now, now, None))
    return str(pid)


async def test_guard_choice_round_trips_and_is_validated(client, idp, world, guard):
    acme = await _setup(client, idp, world)
    globex = world.add_tenant("globex")
    mine, theirs = _profile(guard, acme.id), _profile(guard, globex.id)
    r = await client.post("/assistants", json={"name": "Jira", "definition": DEFINITION}, headers=CSRF)
    assert r.status_code == 201 and r.json()["definition"]["guard_profile"] is None
    assert r.json()["definition"]["semantic_guard"] is True                    # boş → açık
    assistant = r.json()
    body = {"name": "Jira", "collection_ids": [],
            "definition": {**DEFINITION, "guard_profile": mine, "semantic_guard": False}}
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["definition"]["guard_profile"], r.json()["definition"]["semantic_guard"]) == (mine, False)
    for bad, status, code in ((theirs, 404, "guard_profile_not_found"), (str(uuid4()), 404, "guard_profile_not_found"),
                              ("profil", 422, "validation_error")):
        body["definition"]["guard_profile"] = bad
        r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (status, code), bad
    now = datetime.now(UTC)
    guard.floors[acme.id] = FloorRecord({"input": {"threat": "block"}}, now, None)
    body["definition"].update(guard_profile=mine, semantic_guard=False)
    body["name"] = "Jira 2"                       # taban sonradan anlamsal istedi: koruma alanına dokunmayan düzenleme geçer
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert r.status_code == 200 and r.json()["definition"]["semantic_guard"] is False, r.text
    body["definition"]["semantic_guard"] = None                                # açık: taban sorun değil
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert r.status_code == 200 and r.json()["definition"]["semantic_guard"] is True
    body["definition"]["semantic_guard"] = False                               # yeniden kapatmak taban yüzünden 409
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guard_semantic_required")
    assert r.json()["error"]["details"] == [{"field": "semantic_guard", "issue": "threat"}]


async def test_unchanged_guard_choice_survives_deleted_profile_and_later_floor(client, idp, world, guard):
    """KS inceleme madde 9: kayıtlı seçim (silinmiş profil, sonradan anlamsal isteyen taban) ilgisiz düzenlemeyi ve
    şablon güncellemesini kırmaz; değer aynen taşınır (yetim bağ çalışmada kurum varsayılanına düşer)."""
    acme = await _setup(client, idp, world)
    doc = {"slug": "satin-alma", "name": "Satın alma", "description": "Teklifler", "model": "strong",
           "tools": ["search_documents"], "system_prompt": "Kısa cevap ver."}
    at = datetime(2026, 10, 28, tzinfo=UTC)
    world.catalog_templates[:] = [(doc, 1, at, None)]
    r = await client.post("/assistants", json={"template_slug": "satin-alma", "name": "Satın alma",
                                               "collection_ids": []}, headers=CSRF)
    assert r.status_code == 201, r.text
    a = r.json()
    mine = _profile(guard, acme.id)
    body = {"name": "Satın alma", "collection_ids": [],
            "definition": {**a["definition"], "guard_profile": mine, "semantic_guard": False}}
    assert (await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)).status_code == 200
    del guard.profiles[UUID(mine)]                                             # profil sonradan silindi
    guard.floors[acme.id] = FloorRecord({"input": {"threat": "block"}}, datetime.now(UTC), None)
    body["name"] = "Satın alma 2"
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    world.catalog_templates[:] = [({**doc, "system_prompt": "Tablo ver."}, 2, at, None)]
    r = await client.post(f"/assistants/{a['id']}/template-update", json={"version": 2}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["definition"]["guard_profile"], r.json()["definition"]["semantic_guard"]) == (mine, False)
    assert r.json()["definition"]["system_prompt"] == "Tablo ver."
    body["definition"]["guard_profile"] = _profile(guard, uuid4())             # yeni seçim yine denetlenir
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "guard_profile_not_found")


async def test_protection_off_round_trips_and_rejects_a_profile(client, idp, world, guard):
    acme = await _setup(client, idp, world)
    r = await client.post("/assistants", json={"name": "Jira", "definition": DEFINITION}, headers=CSRF)
    assert r.status_code == 201 and r.json()["definition"]["guard_enabled"] is True        # boş → açık
    assistant = r.json()
    guard.floors[acme.id] = FloorRecord({"input": {"threat": "block"}}, datetime.now(UTC), None)
    body = {"name": "Jira", "collection_ids": [],
            "definition": {**DEFINITION, "guard_enabled": False, "semantic_guard": False}}   # taban kilidi engellemez
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert r.status_code == 200 and r.json()["definition"]["guard_enabled"] is False, r.text
    body["definition"]["guard_profile"] = _profile(guard, acme.id)
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    assert r.json()["error"]["message"] == "Koruma kapalı asistanda profil seçilemez."
    body["definition"].update(guard_enabled=None, guard_profile=None, semantic_guard=None)
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert r.status_code == 200 and r.json()["definition"]["guard_enabled"] is True
