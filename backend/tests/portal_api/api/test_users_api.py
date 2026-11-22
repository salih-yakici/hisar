"""/users HTTP sözleşmesi — rol kuralları ve çapraz kiracı 404 (1.1 bitti kriteri)."""
import uuid

import pytest

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in


@pytest.fixture
def acme(world):
    t = world.add_tenant("acme")
    world.add_user(t, "kc-owner", role=Role.OWNER)
    world.add_user(t, "kc-member", role=Role.MEMBER)
    return t


@pytest.fixture
def globex(world):
    t = world.add_tenant("globex")
    world.add_user(t, "kc-g-owner", role=Role.OWNER)
    return t


async def test_list_and_invite(client, idp, identities, acme):
    await sign_in(client, idp, claims("kc-owner"))
    r = await client.post("/users", json={"email": "yeni@acme.test", "role": "admin", "groups": ["hukuk"]},
                          headers=CSRF)
    assert r.status_code == 201 and r.json()["role"] == "admin" and identities.emails_sent
    emails = [u["email"] for u in (await client.get("/users")).json()]
    assert "yeni@acme.test" in emails and len(emails) == 3


async def test_member_can_neither_list_nor_invite(client, idp, acme):
    """Liste `platform.users.view` (TL 2026-11-18: üye kurumdaki kullanıcıları görmez)."""
    await sign_in(client, idp, claims("kc-member"))
    assert (await client.get("/users")).status_code == 403
    r = await client.post("/users", json={"email": "x@acme.test"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")


async def test_list_shows_only_own_tenant(client, idp, acme, globex):
    await sign_in(client, idp, claims("kc-owner"))
    emails = [u["email"] for u in (await client.get("/users")).json()]
    assert all(e.endswith("@test") and "g-owner" not in e for e in emails)


@pytest.mark.parametrize(("method", "body"), [("PATCH", {"role": "admin"}), ("DELETE", None)])
async def test_cross_tenant_user_is_404(client, idp, world, acme, globex, method, body):
    """Kiracı A'nın oturumuyla B'nin kullanıcısı: 404 (403 varlığı sızdırır)."""
    target = world.users[globex.id]["kc-g-owner"]
    await sign_in(client, idp, claims("kc-owner"))
    r = await client.request(method, f"/users/{target.id}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert world.users[globex.id]["kc-g-owner"].role is Role.OWNER


async def test_unknown_user_is_404(client, idp, acme):
    await sign_in(client, idp, claims("kc-owner"))
    r = await client.delete(f"/users/{uuid.uuid4()}", headers=CSRF)
    assert r.status_code == 404


async def test_removed_member_loses_access_immediately(client, idp, world, acme):
    member = world.users[acme.id]["kc-member"]
    await sign_in(client, idp, claims("kc-member"))
    assert (await client.get("/conversations")).status_code == 200
    world.users[acme.id].pop("kc-member")      # admin başka oturumdan sildi
    assert (await client.get("/conversations")).status_code == 401
    me = (await client.get("/auth/me")).json()
    assert me["tenant"] is None and me["role"] is None
    assert member.id


async def test_remove_requires_csrf(client, idp, world, acme):
    await sign_in(client, idp, claims("kc-owner"))
    member = world.users[acme.id]["kc-member"]
    assert (await client.delete(f"/users/{member.id}")).json()["error"]["code"] == "csrf_required"
    assert (await client.delete(f"/users/{member.id}", headers=CSRF)).status_code == 204


@pytest.mark.parametrize("body", [{"email": "gecersiz"}, {"email": "a@b.c", "role": "superuser"},
                                  {"email": "a@b.c", "groups": ["BÜYÜK"]}])
async def test_invite_validation(client, idp, acme, body):
    await sign_in(client, idp, claims("kc-owner"))
    r = await client.post("/users", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
