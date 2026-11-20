"""Gerçek Keycloak + Redis + Postgres + çalışan portal-api (Traefik): kurum bulma → kurum realm'inin giriş formu →
callback → oturum → kiracı izolasyonu. Başvuru realm'iyle giren kurum üyesi kurum oturumu almaz (ANAYASA §15.29).

make up + make up-app gerekir; kurumlar ops-api onayıyla açılır (conftest).
"""

import pytest

from .conftest import PASSWORD
from .keycloak_helpers import browser_login, portal_client

pytestmark = pytest.mark.live


async def _login(who):
    client = portal_client()
    r = await client.get("/auth/login", params={"next": "/panel", "email": who["email"]})
    assert r.status_code == 302 and f"/realms/t-{who['slug']}/" in r.headers["location"]
    params = await browser_login(r.headers["location"], who["email"], PASSWORD)
    r = await client.get("/auth/callback", params=params)
    assert r.status_code == 302, r.text
    return client


async def test_real_keycloak_login_and_tenant_isolation(two_tenants):
    a, b = two_tenants
    ca, cb = await _login(a), await _login(b)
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
