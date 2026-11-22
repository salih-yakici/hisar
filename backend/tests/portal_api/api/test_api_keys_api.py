"""/api-keys HTTP sözleşmesi: bir kez gösterim, idempotency, çapraz kiracı 404."""
import pytest

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in


@pytest.fixture
def acme(world):
    t = world.add_tenant("acme")
    world.team_ids[t.id] = "team-acme"
    world.add_user(t, "kc-acme-admin", role=Role.ADMIN)
    world.add_user(t, "kc-acme-member", role=Role.MEMBER)
    return t


@pytest.fixture
def globex(world):
    t = world.add_tenant("globex")
    world.team_ids[t.id] = "team-globex"
    world.add_user(t, "kc-globex-admin", role=Role.ADMIN)
    return t


async def test_create_shows_key_once_then_masked(client, idp, acme):
    await sign_in(client, idp, claims("kc-acme-admin"))
    r = await client.post("/api-keys", json={"name": "prod", "max_budget": 20}, headers=CSRF)
    body = r.json()
    assert r.status_code == 201 and body["key"].startswith("sk-") and not body["replayed"]
    listed = (await client.get("/api-keys")).json()
    assert listed[0]["masked"].startswith("sk-...") and "key" not in listed[0]
    assert body["key"] not in str(listed)


async def test_idempotency_header_replays_without_secret(client, idp, gateway, acme):
    await sign_in(client, idp, claims("kc-acme-admin"))
    h = {**CSRF, "Idempotency-Key": "portal-tekrar-1"}
    first = (await client.post("/api-keys", json={"name": "prod"}, headers=h)).json()
    again = await client.post("/api-keys", json={"name": "prod"}, headers=h)
    assert again.status_code == 201 and again.json()["replayed"] and again.json()["key"] is None
    assert again.json()["id"] == first["id"] and gateway.create_calls == 1
    r = await client.post("/api-keys", json={"name": "baska"}, headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "idempotency_key_reused")


async def test_member_neither_reads_nor_creates(client, idp, acme):
    """Anahtar listesi `platform.api_keys.view` (TL 2026-11-18: üye görmez)."""
    await sign_in(client, idp, claims("kc-acme-member"))
    assert (await client.get("/api-keys")).status_code == 403
    r = await client.post("/api-keys", json={"name": "x"}, headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"


async def test_cross_tenant_list_and_delete(client, idp, gateway, world, acme, globex):
    await sign_in(client, idp, claims("kc-globex-admin"))
    theirs = (await client.post("/api-keys", json={"name": "gizli"}, headers=CSRF)).json()
    client.cookies.clear()
    await sign_in(client, idp, claims("kc-acme-admin"))
    assert (await client.get("/api-keys")).json() == []
    r = await client.delete(f"/api-keys/{theirs['id']}", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert theirs["id"] in gateway.keys


@pytest.mark.parametrize("body", [{"name": ""}, {"name": "-x"}, {"name": "a" * 61},
                                  {"name": "ok", "max_budget": -1}, {"name": "ok", "rpm_limit": 0}])
async def test_validation(client, idp, acme, body):
    await sign_in(client, idp, claims("kc-acme-admin"))
    r = await client.post("/api-keys", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")


async def test_short_idempotency_key_rejected(client, idp, acme):
    await sign_in(client, idp, claims("kc-acme-admin"))
    r = await client.post("/api-keys", json={"name": "x"}, headers={**CSRF, "Idempotency-Key": "kisa"})
    assert r.status_code == 422


async def test_key_budget_is_in_customer_price_and_stored_in_list_units(client, idp, gateway, world, acme):
    """ADR-030: kurum bütçeyi kendi fiyatıyla girer/görür; LiteLLM liste biriminde keser (bütçe / çarpan)."""
    from dataclasses import replace

    from modules.platform.domain.billing import Billing

    world.billing = {acme.id: Billing(price_factor=0.5)}
    await sign_in(client, idp, claims("kc-acme-admin"))
    created = (await client.post("/api-keys", json={"name": "prod", "max_budget": 20}, headers=CSRF)).json()
    assert created["max_budget"] == 20
    assert gateway.keys[created["id"]].max_budget == 40                                  # liste birimi
    gateway.keys[created["id"]] = replace(gateway.keys[created["id"]], spend=3.0)        # LiteLLM liste harcaması
    (listed,) = (await client.get("/api-keys")).json()
    assert (listed["max_budget"], listed["spend"]) == (20, 1.5)
