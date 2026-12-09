"""KS adım 12 HTTP sözleşmesi: asistan tanımında `guard_profile` ve `semantic_guard` (portal şeması `T | None = None`;
boş → kurum varsayılanı / açık). Başka kurumun profili 404 `guard_profile_not_found`; taban anlamsal kategori
zorluyorken `semantic_guard: false` 409 `guard_semantic_required`; biçimsiz kimlik 422. Guard'ın dar okuması sahte
kapsamla (kurumun işleminde `guard_reader`)."""
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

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
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guard_semantic_required")
    assert r.json()["error"]["details"] == [{"field": "semantic_guard", "issue": "threat"}]
    body["definition"]["semantic_guard"] = None                                # açık: taban sorun değil
    r = await client.put(f"/assistants/{assistant['id']}", json=body, headers=CSRF)
    assert r.status_code == 200 and r.json()["definition"]["semantic_guard"] is True
