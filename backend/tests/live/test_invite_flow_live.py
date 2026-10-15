"""1.1.4 uçtan uca (ADR-015): davet → Keycloak e-postası → parola belirleme → giriş → üye.

Silme erişimi anında keser; kişi tek kiracıda olabilir. Gerçek Keycloak (hisar-users
istemcisi, yalnızca manage-users), Mailpit, Redis, Postgres.
"""
import re
import secrets

import httpx
import pytest

from apps.portal_api.main import create_app

from .conftest import PASSWORD
from .db_helpers import fresh_client_ip
from .keycloak_helpers import Browser, admin_client, browser_login, create_user, mailpit_link

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}
CALLBACK = "http://localhost:8100/auth/callback"


def _client(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=fresh_client_ip()),
                             base_url="http://localhost:8100")


async def _sign_in(app, email: str, password: str) -> httpx.AsyncClient:
    client = _client(app)
    r = await client.get("/auth/login")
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
        admin = await admin_client()
        for u in (await admin.get("/users", params={"email": invited, "exact": "true"})).json():
            await admin.delete(f"/users/{u['id']}")
        await admin.aclose()


async def test_preregistered_unverified_account_is_reclaimed(two_tenants):
    """security Y1: saldırgan kurbanın adresiyle önceden (doğrulanmamış) hesap açar ve
    parolasını belirler. Kurum o adresi davet edince hesap sıfırlanır; saldırganın parolası
    işe yaramaz, gerçek kişi e-postadaki bağlantıyla kendi parolasını belirler."""
    a, _ = two_tenants
    victim = f"kurban-{secrets.token_hex(3)}@davet.test"
    attacker_pw = "Saldirgan-Parola-" + secrets.token_hex(4)
    victim_pw = "Gercek-Parola-" + secrets.token_hex(4)
    admin = await admin_client()
    uid = await create_user(admin, victim, attacker_pw, None, verified=False)
    assert (await admin.get(f"/users/{uid}/credentials")).json()      # saldırganın parolası var
    app = create_app()
    clients = []
    try:
        async with app.router.lifespan_context(app):
            owner = await _sign_in(app, a["email"], PASSWORD)
            clients.append(owner)
            r = await owner.post("/users", json={"email": victim, "role": "admin"}, headers=CSRF)
            assert r.status_code == 201, r.text

            assert (await admin.get(f"/users/{uid}/credentials")).json() == []   # parola silindi
            user = (await admin.get(f"/users/{uid}")).json()
            assert not user["emailVerified"] and "UPDATE_PASSWORD" in user["requiredActions"]

            await _accept_invite(victim, victim_pw)                   # gerçek kişi, e-postadan
            member = await _sign_in(app, victim, victim_pw)
            clients.append(member)
            assert (await member.get("/auth/me")).json()["role"] == "admin"
            with pytest.raises(AssertionError):                       # saldırganın parolası artık geçmez
                await _sign_in(app, victim, attacker_pw)
    finally:
        for c in clients:
            await c.aclose()
        await admin.delete(f"/users/{uid}")
        await admin.aclose()
