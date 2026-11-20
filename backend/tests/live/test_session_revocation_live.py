"""Güvenlik Z2 + Z3, gerçek Keycloak ve gerçek portal-api sunucusuyla:

- Keycloak'ta kullanıcının oturumları kapatılınca (yönetici, hesap kapatma) Keycloak
  portal-api'ye arka kanal çıkışı gönderir; portal oturumu düşer.
- Portal çıkışı id_token_hint taşır: Keycloak onay sormadan kendi oturumunu da kapatır,
  sonraki girişte parola yeniden sorulur (ortak bilgisayar senaryosu).

Keycloak konteynerden host.docker.internal:8100'e ulaşabilmeli, bu yüzden portal-api
gerçek bir süreç olarak 8100'de başlatılır.
"""
import asyncio
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest

from hisar_core.org_token import realm_of_slug

from .conftest import PASSWORD
from .keycloak_helpers import Browser, admin_client, browser_login

pytestmark = pytest.mark.live
API = "http://localhost:8100"
BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def portal_server():
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", 8100)) == 0:
            pytest.skip("8100 portu dolu (çalışan bir portal-api var)")
    proc = subprocess.Popen(["uv", "run", "uvicorn", "apps.portal_api.main:app", "--port", "8100"],
                            cwd=BACKEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                if httpx.get(f"{API}/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.2)
        else:
            pytest.fail("portal-api başlamadı")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture(autouse=True)
async def _fresh_login_budget():
    """Gerçek sunucuda tüm istekler 127.0.0.1'den: giriş sınırı (10/dk) testler arasında
    birikmesin diye sayaç bakım kullanıcısıyla sıfırlanır. Sınırın kendisi değişmez."""
    from redis.asyncio import Redis

    from .keycloak_helpers import ENV

    r = Redis(host="localhost", username="admin", password=ENV["REDIS_ADMIN_PASSWORD"])
    await r.delete("rl:login:127.0.0.1")
    await r.aclose()


async def _sign_in(client: httpx.AsyncClient, email: str) -> None:
    r = await client.get("/auth/login", params={"email": email})        # kurum realm'i (YT1)
    r = await client.get("/auth/callback", params=await browser_login(r.headers["location"], email, PASSWORD))
    assert r.status_code == 302, r.text


async def test_keycloak_logout_revokes_portal_session(portal_server, two_tenants):
    a, _ = two_tenants
    async with httpx.AsyncClient(base_url=API) as client:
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


async def test_portal_logout_ends_keycloak_session_without_prompt(portal_server, two_tenants):
    a, _ = two_tenants
    from apps.portal_api.config import get_portal_settings

    portal_url = get_portal_settings().portal_url
    browser = Browser(f"{API}/auth/callback", stop_at=(portal_url,))
    async with httpx.AsyncClient(base_url=API) as client:
        r = await client.get("/auth/login", params={"email": a["email"]})
        page = await browser.open(r.headers["location"])
        result = await browser.submit(page, "kc-form-login",
                                      {"username": a["email"], "password": PASSWORD, "credentialId": ""})
        assert (await client.get("/auth/callback", params=result)).status_code == 302

        logout_url = (await client.post("/auth/logout", headers={"X-Hisar-CSRF": "1"})).json()["logout_url"]
        assert "id_token_hint=" in logout_url
        page = await browser.open(logout_url)
        # onay ekranı yok: Keycloak doğrudan portal dönüş adresine yönlendirir
        assert isinstance(page, dict) and page.get("stopped_at", "").startswith(portal_url), page

        # Keycloak oturumu kapandı: yeni giriş parola sorar (SSO ile sessizce girmez)
        r = await client.get("/auth/login", params={"email": a["email"]})
        page = await browser.open(r.headers["location"])
        assert not isinstance(page, dict), "Keycloak oturumu açık kaldı (parola sorulmadan girildi)"
        assert "kc-form-login" in page.text
    await browser.close()
