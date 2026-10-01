"""Canlı testler için: Keycloak yönetimi (master admin) ve gerçek giriş formunu dolduran 'tarayıcı'.

Yalnızca test kurulumu; uygulama kodu bunları kullanmaz.
"""
import html
import re
from urllib.parse import parse_qs, urlparse

import httpx
from dotenv import dotenv_values

from hisar_core.config import _ENV_FILE, get_settings

ENV = dotenv_values(_ENV_FILE)
KC = get_settings().keycloak_public_url
REALM_ADMIN = f"{KC}/admin/realms/{get_settings().keycloak_realm}"


async def admin_client() -> httpx.AsyncClient:
    r = httpx.post(f"{KC}/realms/master/protocol/openid-connect/token", data={
        "grant_type": "password", "client_id": "admin-cli",
        "username": ENV["KC_BOOTSTRAP_ADMIN_USERNAME"], "password": ENV["KC_BOOTSTRAP_ADMIN_PASSWORD"],
    })
    r.raise_for_status()
    return httpx.AsyncClient(base_url=REALM_ADMIN, headers={"Authorization": f"Bearer {r.json()['access_token']}"})


async def create_org(admin: httpx.AsyncClient, alias: str) -> str:
    (await admin.post("/organizations", json={"name": alias, "alias": alias})).raise_for_status()
    return (await admin.get("/organizations", params={"search": alias, "exact": "true"})).json()[0]["id"]


async def create_user(admin: httpx.AsyncClient, email: str, password: str, org_id: str | None) -> str:
    (await admin.post("/users", json={
        "username": email, "email": email, "enabled": True, "emailVerified": True,
        "firstName": "Canlı", "lastName": "Test",   # Keycloak 26 profili ad/soyad ister
        "credentials": [{"type": "password", "value": password, "temporary": False}],
    })).raise_for_status()
    uid = (await admin.get("/users", params={"email": email, "exact": "true"})).json()[0]["id"]
    if org_id:
        (await admin.post(f"/organizations/{org_id}/members", json=uid)).raise_for_status()
    return uid


async def browser_login(authorize_url: str, email: str, password: str) -> dict[str, str]:
    """Keycloak giriş sayfalarını doldurur; callback'e giden code/state'i döner.

    Organizations açıkken akış identity-first'tür: önce e-posta, sonra parola sayfası.
    """
    async with httpx.AsyncClient(follow_redirects=False) as browser:
        page = await browser.get(authorize_url)
        assert page.status_code == 200, page.text[:300]
        cookies = _cookies(page)
        for _ in range(3):
            action = html.unescape(re.search(r'id="kc-form-login"[^>]*action="([^"]+)"', page.text).group(1))
            fields = {"username": email} if 'name="username"' in page.text else {}
            if 'name="password"' in page.text:
                fields |= {"password": password, "credentialId": ""}
            # Keycloak çerezleri Secure; tarayıcılar localhost'u güvenli bağlam sayıp http'de de
            # gönderir, httpx göndermez. Tarayıcı davranışını taklit et.
            r = await browser.post(action, data=fields, headers={"Cookie": cookies})
            if r.status_code == 302:
                query = parse_qs(urlparse(r.headers["location"]).query)
                assert "code" in query, f"kod yok: {r.headers['location'][:200]}"
                return {"code": query["code"][0], "state": query["state"][0]}
            assert r.status_code == 200, f"giriş başarısız: {r.status_code}"
            cookies = "; ".join(filter(None, [cookies, _cookies(r)]))
            page = r
        raise AssertionError("giriş akışı 3 adımda tamamlanmadı")


def _cookies(response: httpx.Response) -> str:
    return "; ".join(h.split(";", 1)[0] for h in response.headers.get_list("set-cookie"))
