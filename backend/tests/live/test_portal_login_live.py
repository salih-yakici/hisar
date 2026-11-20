"""Gerçek Keycloak + Redis + Postgres: kurum bulma → kurum realm'inin giriş formu → callback → oturum → kiracı
izolasyonu. Başvuru realm'iyle giren kurum üyesi kurum oturumu almaz (ANAYASA §15.29).

make up gerekir (keycloak dahil); kurum realm'i kasadaki hisar-provisioner kimliğiyle açılır (BAO_*).
"""

import httpx
import pytest

from apps.portal_api.main import create_app

from .conftest import PASSWORD
from .db_helpers import fresh_client_ip
from .keycloak_helpers import browser_login

pytestmark = pytest.mark.live


async def _login(app, who) -> httpx.AsyncClient:
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=fresh_client_ip()),
                               base_url="http://localhost:8100")
    r = await client.get("/auth/login", params={"next": "/panel", "email": who["email"]})
    assert r.status_code == 302 and f"/realms/t-{who['slug']}/" in r.headers["location"]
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
            assert "platform.users.manage" in me_a["permissions"]          # izinler kurum belirtecinden

            ta, tb = (await ca.get("/tenants/me")).json(), (await cb.get("/tenants/me")).json()
            assert ta["id"] == str(a["tenant_id"]) and tb["id"] == str(b["tenant_id"])

            # oturum çerezi olmadan / çıkıştan sonra erişim yok
            r = await ca.post("/auth/logout", headers={"X-Hisar-CSRF": "1"})
            assert "/protocol/openid-connect/logout" in r.json()["logout_url"]
            assert (await ca.get("/tenants/me")).status_code == 401
        finally:
            await ca.aclose()
            await cb.aclose()
