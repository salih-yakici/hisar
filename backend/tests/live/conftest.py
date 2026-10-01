"""Canlı testler için ortak kurulum."""
import secrets
import uuid

import httpx
import pytest

from .db_helpers import drop_tenant, owner_exec
from .keycloak_helpers import admin_client, create_org, create_user

PASSWORD = "Canli-Test-" + secrets.token_hex(6)


@pytest.fixture
async def two_tenants():
    """Operatörün 1.1.3'te yapacağını elle kurar: aktif kiracı + Keycloak org + üye kullanıcı."""
    try:
        admin = await admin_client()
    except httpx.ConnectError:
        pytest.skip("Keycloak çalışmıyor (make up)")
    run = secrets.token_hex(3)
    made = []
    for name in ("a", "b"):
        slug, email, tid = f"canli-{name}-{run}", f"{name}-{run}@canli.test", uuid.uuid4()
        await owner_exec(tid, "INSERT INTO tenants (id, name, slug, status) VALUES (:t, :n, :s, 'active')",
                          {"n": slug, "s": slug})
        org = await create_org(admin, slug)
        uid = await create_user(admin, email, PASSWORD, org)
        await owner_exec(tid, "INSERT INTO users (tenant_id, idp_subject, email, role) VALUES (:t, :sub, :e, 'owner')",
                          {"sub": uid, "e": email})
        made.append({"tenant_id": tid, "slug": slug, "email": email, "org": org, "uid": uid})
    yield made
    for m in made:
        await admin.delete(f"/users/{m['uid']}")
        await admin.delete(f"/organizations/{m['org']}")
        await drop_tenant(m["tenant_id"])
    await admin.aclose()


