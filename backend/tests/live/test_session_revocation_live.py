"""Güvenlik Z2 + Z3, gerçek Keycloak ve gerçek portal-api sunucusuyla:

- Keycloak'ta kullanıcının oturumları kapatılınca (yönetici, hesap kapatma) Keycloak
  portal-api'ye arka kanal çıkışı gönderir; portal oturumu düşer.
- Portal çıkışı id_token_hint taşır: Keycloak onay sormadan kendi oturumunu da kapatır,
  sonraki girişte parola yeniden sorulur (ortak bilgisayar senaryosu).

Çalışan portal-api'ye Traefik üzerinden gidilir; Keycloak'ın arka kanal çıkışı konteyner ağında portal-api:8100'e.
"""
import asyncio

import httpx
import pytest

from hisar_core.org_token import realm_of_slug

from .conftest import PASSWORD
from .keycloak_helpers import CALLBACK, PORTAL, Browser, admin_client, browser_login, portal_client

pytestmark = pytest.mark.live


async def _sign_in(client: httpx.AsyncClient, email: str) -> None:
    r = await client.get("/auth/login", params={"email": email})        # kurum realm'i (YT1)
    r = await client.get("/auth/callback", params=await browser_login(r.headers["location"], email, PASSWORD))
    assert r.status_code == 302, r.text


async def test_keycloak_logout_revokes_portal_session(two_tenants):
    a, _ = two_tenants
    async with portal_client() as client:
        await _sign_in(client, a["email"])
        assert (await client.get("/tenants/me")).status_code == 200

        admin = await admin_client(realm_of_slug(a["slug"]))
        assert (await admin.post(f"/users/{a['uid']}/logout")).status_code == 204   # tüm oturumları kapat
        await admin.aclose()

        for _ in range(20):                       # arka kanal çağrısı eşzamanlı ama ağ üzerinden
            if (await client.get("/tenants/me")).status_code == 401:
                break
            await asyncio.sleep(0.25)
        assert (await client.get("/tenants/me")).status_code == 401


async def test_portal_logout_ends_keycloak_session_without_prompt(two_tenants):
    a, _ = two_tenants
    browser = Browser(CALLBACK, stop_at=(PORTAL,))
    async with portal_client() as client:
        r = await client.get("/auth/login", params={"email": a["email"]})
        page = await browser.open(r.headers["location"])
        result = await browser.submit(page, "kc-form-login",
                                      {"username": a["email"], "password": PASSWORD, "credentialId": ""})
        assert (await client.get("/auth/callback", params=result)).status_code == 302

        logout_url = (await client.post("/auth/logout", headers={"X-Hisar-CSRF": "1"})).json()["logout_url"]
        assert "id_token_hint=" in logout_url
        page = await browser.open(logout_url)
        # onay ekranı yok: Keycloak doğrudan portal dönüş adresine yönlendirir
        assert isinstance(page, dict) and page.get("stopped_at", "").startswith(PORTAL), page

        # Keycloak oturumu kapandı: yeni giriş parola sorar (SSO ile sessizce girmez)
        r = await client.get("/auth/login", params={"email": a["email"]})
        page = await browser.open(r.headers["location"])
        assert not isinstance(page, dict), "Keycloak oturumu açık kaldı (parola sorulmadan girildi)"
        assert "kc-form-login" in page.text
    await browser.close()
