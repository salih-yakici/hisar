"""1.1.4 uçtan uca (ADR-015): davet → Keycloak e-postası → parola belirleme → giriş → üye.

Silme erişimi anında keser; kişi tek kiracıda olabilir. Gerçek Keycloak (kurum realm'i,
hisar-realm-admin), Mailpit, Redis, Postgres. Kurum realm'inde kendi kendine kayıt kapalı: başvuru realm'inde
önceden açılmış hesapla devralma (eski security Y1 senaryosu) artık yapısal olarak yok.
"""
import re
import secrets

import httpx
import pytest

from apps.portal_api.main import create_app
from hisar_core.org_token import realm_of_slug

from .conftest import PASSWORD
from .db_helpers import fresh_client_ip
from .keycloak_helpers import Browser, admin_client, browser_login, mailpit_link

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}
CALLBACK = "http://localhost:8100/auth/callback"


def _client(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=fresh_client_ip()),
                             base_url="http://localhost:8100")


async def _sign_in(app, email: str, password: str) -> httpx.AsyncClient:
    client = _client(app)
    r = await client.get("/auth/login", params={"email": email})        # kurum bulma → kurum realm'i (YT1)
    r = await client.get("/auth/callback", params=await browser_login(r.headers["location"], email, password))
    assert r.status_code == 302, r.text
    return client


async def _accept_invite(email: str, password: str) -> None:
    """Keycloak e-postasındaki bağlantı: e-posta doğrulama + parola + profil formları."""
    browser = Browser(CALLBACK)
    try:
        page = await browser.open(await mailpit_link(email, "action-token"))
        for _ in range(6):
            if isinstance(page, dict) or "kc-passwd-update-form" not in page.text and \
                    "kc-update-profile-form" not in page.text:
                proceed = None if isinstance(page, dict) else re.search(
                    r'href="([^"]*(?:action-token|login-actions)[^"]*)"', page.text)
                if not proceed:
                    return
                page = await browser.open(proceed.group(1).replace("&amp;", "&"))
            elif "kc-passwd-update-form" in page.text:
                page = await browser.submit(page, "kc-passwd-update-form",
                                            {"password-new": password, "password-confirm": password})
            else:
                page = await browser.submit(page, "kc-update-profile-form",
                                            {"email": email, "firstName": "Davetli", "lastName": "Kullanıcı"})
    finally:
        await browser.close()


async def test_invite_accept_login_remove(two_tenants):
    a, b = two_tenants
    invited = f"davetli-{secrets.token_hex(3)}@davet.test"
    invited_pw = "Davet-Parola-" + secrets.token_hex(6)
    app = create_app()
    clients = []
    try:
        async with app.router.lifespan_context(app):
            owner_a = await _sign_in(app, a["email"], PASSWORD)
            clients.append(owner_a)

            r = await owner_a.post("/users", json={"email": invited, "role": "member", "groups": ["hukuk"]},
                                   headers=CSRF)
            assert r.status_code == 201, r.text
            invited_id = r.json()["id"]

            await _accept_invite(invited, invited_pw)
            member = await _sign_in(app, invited, invited_pw)
            clients.append(member)
            me = (await member.get("/auth/me")).json()
            assert me["tenant"]["slug"] == a["slug"] and me["role"] == "member"
            assert (await member.post("/users", json={"email": "x@y.test"}, headers=CSRF)).status_code == 403

            # B'nin sahibi, A'nın üyesini davet edemez; A'nın kullanıcısını da göremez
            owner_b = await _sign_in(app, b["email"], PASSWORD)
            clients.append(owner_b)
            r = await owner_b.post("/users", json={"email": invited}, headers=CSRF)
            assert (r.status_code, r.json()["error"]["code"]) == (409, "user_in_other_tenant")
            r = await owner_b.delete(f"/users/{invited_id}", headers=CSRF)
            assert r.status_code == 404

            # A siler → üyenin açık oturumu bir sonraki istekte düşer; B artık davet edebilir
            assert (await owner_a.delete(f"/users/{invited_id}", headers=CSRF)).status_code == 204
            assert (await member.get("/tenants/me")).status_code == 401
            assert (await owner_b.post("/users", json={"email": invited}, headers=CSRF)).status_code == 201
    finally:
        for c in clients:
            await c.aclose()
        for t in (a, b):
            admin = await admin_client(realm_of_slug(t["slug"]))
            for u in (await admin.get("/users", params={"email": invited, "exact": "true"})).json():
                await admin.delete(f"/users/{u['id']}")
            await admin.aclose()
