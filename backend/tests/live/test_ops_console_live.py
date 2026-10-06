"""Operatör konsolu uçtan uca (ADR-029, Y2), gerçek Keycloak (hisar-ops realm'i) + Traefik + ops-api:

yeni operatör → ilk giriş (parola değişimi + TOTP kurulumu) → bu girişte ikinci etken token'a yazılmaz, konsol
reddeder (mfa_required) → parola + OTP ile giriş → başvuru listesi. Müşteri realm'i hesabı konsola giremez;
portal ana makinesinden /api/ops kapalı. Çalışan app profili gerekir (make up-app)."""
import secrets
import uuid

import httpx
import pytest

from .conftest import PASSWORD
from .keycloak_helpers import ENV, KC, Browser, admin_client, create_user, ops_login

pytestmark = pytest.mark.live
PROXY = "http://127.0.0.1:8088"
OPS = {"Host": "ops.localhost"}
CALLBACK = "http://ops.localhost:8088/api/auth/callback"


async def _ops_admin() -> httpx.AsyncClient:
    async with httpx.AsyncClient() as http:
        r = await http.post(f"{KC}/realms/master/protocol/openid-connect/token", data={
            "grant_type": "password", "client_id": "admin-cli",
            "username": ENV["KC_BOOTSTRAP_ADMIN_USERNAME"], "password": ENV["KC_BOOTSTRAP_ADMIN_PASSWORD"]})
    r.raise_for_status()
    return httpx.AsyncClient(base_url=f"{KC}/admin/realms/hisar-ops",
                             headers={"Authorization": f"Bearer {r.json()['access_token']}"})


async def _console_login(client: httpx.AsyncClient, email: str, password: str, **kw):
    r = await client.get("/api/auth/login", headers=OPS)
    assert r.status_code == 302 and "/realms/hisar-ops/" in r.headers["location"] and "prompt=login" in r.headers["location"]
    binding = r.cookies["hisar_ops_login"]
    params, secret = await ops_login(r.headers["location"], email, password, CALLBACK, **kw)
    r = await client.get("/api/auth/callback", params=params, headers={**OPS, "Cookie": f"hisar_ops_login={binding}"})
    return r, secret


async def test_operator_needs_otp_and_sees_applications():
    email, temp, final = f"ops-{uuid.uuid4().hex[:8]}@hisar.test", secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    admin = await _ops_admin()
    try:
        (await admin.post("/users", json={
            "username": email, "email": email, "enabled": True, "emailVerified": True,
            "requiredActions": ["UPDATE_PASSWORD", "CONFIGURE_TOTP"],
            "credentials": [{"type": "password", "value": temp, "temporary": True}]})).raise_for_status()
        uid = (await admin.get("/users", params={"email": email, "exact": "true"})).json()[0]["id"]
        role = (await admin.get("/roles/platform-operator")).json()
        (await admin.post(f"/users/{uid}/role-mappings/realm", json=[role])).raise_for_status()

        async with httpx.AsyncClient(base_url=PROXY) as client:
            r, secret = await _console_login(client, email, temp, new_password=final)      # ilk giriş: kurulum
            assert (r.status_code, r.json()["error"]["code"]) == (403, "mfa_required")
            r, _ = await _console_login(client, email, final, totp_secret=secret)          # parola + OTP
            assert r.status_code == 302 and r.headers["location"].startswith("http://ops.localhost:8088/yonetim")
            sid = r.cookies["hisar_ops_session"]
            cookie = {**OPS, "Cookie": f"hisar_ops_session={sid}"}
            assert (await client.get("/api/ops/me", headers=cookie)).json() == {"email": email}
            assert (await client.get("/api/ops/applications", headers=cookie)).status_code == 200
            assert (await client.get("/api/ops/me", headers={"Host": "portal.localhost",
                                                             "Cookie": f"hisar_ops_session={sid}"})).status_code == 403
            r = await client.post("/api/auth/logout", headers={**cookie, "X-Hisar-CSRF": "1"})
            assert r.status_code == 200
            assert (await client.get("/api/ops/me", headers=cookie)).status_code == 401
    finally:
        uid = (await admin.get("/users", params={"email": email, "exact": "true"})).json()
        if uid:
            await admin.delete(f"/users/{uid[0]['id']}")
        await admin.aclose()


async def test_customer_account_cannot_enter_console():
    """Müşteri realm'indeki hesap hisar-ops realm'inde yok: giriş formu geçmez (kod üretilmez)."""
    email = f"musteri-{uuid.uuid4().hex[:8]}@kurum.test"
    admin = await admin_client()
    try:
        await create_user(admin, email, PASSWORD, None)
        async with httpx.AsyncClient(base_url=PROXY) as client:
            r = await client.get("/api/auth/login", headers=OPS)
            browser = Browser(CALLBACK)
            page = await browser.open(r.headers["location"])
            import html
            import re
            action = html.unescape(re.search(r'<form[^>]*action="([^"]+)"', page.text).group(1))
            page = await browser.open(action, {"username": email, "password": PASSWORD, "credentialId": ""})
            await browser.close()
            assert not isinstance(page, dict) and page.status_code == 200          # giriş sayfasında kaldı
    finally:
        uid = (await admin.get("/users", params={"email": email, "exact": "true"})).json()
        if uid:
            await admin.delete(f"/users/{uid[0]['id']}")
        await admin.aclose()
