"""Gerçek Keycloak + Redis + Postgres: giriş formu → callback → oturum → kiracı izolasyonu.

make up gerekir (keycloak dahil). 1.1.3'te kiracı kurulumu gerçek kayıt + onay akışına geçer.
"""
import secrets
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.db import make_engine, tenant_session
from portal_api.main import create_app

from .keycloak_helpers import admin_client, browser_login, create_org, create_user

pytestmark = pytest.mark.live
PASSWORD = "Canli-Test-" + secrets.token_hex(6)


async def _owner_exec(tenant_id, sql, params):
    engine = make_engine(get_settings().migration_database_url)
    try:
        async with tenant_session(async_sessionmaker(engine), tenant_id) as s:
            await s.execute(text(sql), {"t": tenant_id, **params})
    finally:
        await engine.dispose()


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
        await _owner_exec(tid, "INSERT INTO tenants (id, name, slug, status) VALUES (:t, :n, :s, 'active')",
                          {"n": slug, "s": slug})
        org = await create_org(admin, slug)
        uid = await create_user(admin, email, PASSWORD, org)
        await _owner_exec(tid, "INSERT INTO users (tenant_id, idp_subject, email, role) VALUES (:t, :sub, :e, 'owner')",
                          {"sub": uid, "e": email})
        made.append({"tenant_id": tid, "slug": slug, "email": email, "org": org, "uid": uid})
    yield made
    for m in made:
        await admin.delete(f"/users/{m['uid']}")
        await admin.delete(f"/organizations/{m['org']}")
        await _owner_exec(m["tenant_id"], "DELETE FROM tenants WHERE id = :t", {})
    await admin.aclose()


async def _login(app, who) -> httpx.AsyncClient:
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:8100")
    r = await client.get("/auth/login", params={"next": "/panel"})
    assert r.status_code == 302
    params = await browser_login(r.headers["location"], who["email"], PASSWORD)
    r = await client.get("/auth/callback", params=params)
    assert r.status_code == 302, r.text
    return client


async def test_real_keycloak_login_and_tenant_isolation(two_tenants):
    a, b = two_tenants
    app = create_app()
    async with app.router.lifespan_context(app):
        ca, cb = await _login(app, a), await _login(app, b)
        try:
            me_a = (await ca.get("/auth/me")).json()
            assert me_a["tenant"]["slug"] == a["slug"] and me_a["role"] == "owner" and me_a["email_verified"]

            ta, tb = (await ca.get("/tenants/me")).json(), (await cb.get("/tenants/me")).json()
            assert ta["id"] == str(a["tenant_id"]) and tb["id"] == str(b["tenant_id"])

            # oturum çerezi olmadan / çıkıştan sonra erişim yok
            r = await ca.post("/auth/logout", headers={"X-Hisar-CSRF": "1"})
            assert "/protocol/openid-connect/logout" in r.json()["logout_url"]
            assert (await ca.get("/tenants/me")).status_code == 401
        finally:
            await ca.aclose()
            await cb.aclose()
