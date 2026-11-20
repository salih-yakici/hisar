"""1.1.4 uçtan uca (ADR-015): davet → Keycloak e-postası → parola belirleme → giriş → üye.

Silme erişimi anında keser; kişi tek kiracıda olabilir. Gerçek Keycloak (kurum realm'i,
hisar-realm-admin), Mailpit, Redis, Postgres, çalışan portal-api (Traefik). Kurum realm'inde kendi kendine kayıt kapalı: başvuru realm'inde
önceden açılmış hesapla devralma (eski security Y1 senaryosu) artık yapısal olarak yok.
"""
import re
import secrets

import httpx
import pytest

from .conftest import PASSWORD
from .keycloak_helpers import CALLBACK, Browser, browser_login, mailpit_link, portal_client

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}


async def _sign_in(email: str, password: str) -> httpx.AsyncClient:
    client = portal_client()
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
    invited = f"davetli-{secrets.token_hex(3)}@canli.test"
    invited_pw = "Davet-Parola-" + secrets.token_hex(6)
    clients = []
    try:
        owner_a = await _sign_in(a["email"], PASSWORD)
        clients.append(owner_a)

        r = await owner_a.post("/users", json={"email": invited, "role": "member", "groups": ["hukuk"]},
                               headers=CSRF)
        assert r.status_code == 201, r.text
        invited_id = r.json()["id"]

        await _accept_invite(invited, invited_pw)
        member = await _sign_in(invited, invited_pw)
        clients.append(member)
        me = (await member.get("/auth/me")).json()
        assert me["tenant"]["slug"] == a["slug"] and me["role"] == "member"
        assert (await member.post("/users", json={"email": "x@y.test"}, headers=CSRF)).status_code == 403

        # B'nin sahibi, A'nın üyesini davet edemez; A'nın kullanıcısını da göremez
        owner_b = await _sign_in(b["email"], PASSWORD)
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
        for c in clients:                  # davetli kurum realm'inde: realm'le birlikte silinir (conftest)
            await c.aclose()
