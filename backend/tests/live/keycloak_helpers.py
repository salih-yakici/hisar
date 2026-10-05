"""Canlı testler için: Keycloak yönetimi (master admin) ve gerçek giriş formunu dolduran 'tarayıcı'.

Yalnızca test kurulumu; uygulama kodu bunları kullanmaz.
"""
import asyncio
import html
import re
from urllib.parse import parse_qs, urlparse

import httpx
from dotenv import dotenv_values

from hisar_core.config import ENV_FILE
from portal_api.config import get_ops_settings as get_settings

ENV = dotenv_values(ENV_FILE)
KC = get_settings().keycloak_public_url
REALM_ADMIN = f"{KC}/admin/realms/{get_settings().keycloak_realm}"


async def admin_client() -> httpx.AsyncClient:
    async with httpx.AsyncClient() as http:
        r = await http.post(f"{KC}/realms/master/protocol/openid-connect/token", data={
            "grant_type": "password", "client_id": "admin-cli",
            "username": ENV["KC_BOOTSTRAP_ADMIN_USERNAME"], "password": ENV["KC_BOOTSTRAP_ADMIN_PASSWORD"],
        })
    r.raise_for_status()
    return httpx.AsyncClient(base_url=REALM_ADMIN, headers={"Authorization": f"Bearer {r.json()['access_token']}"})


async def create_org(admin: httpx.AsyncClient, alias: str) -> str:
    (await admin.post("/organizations", json={"name": alias, "alias": alias})).raise_for_status()
    return (await admin.get("/organizations", params={"search": alias, "exact": "true"})).json()[0]["id"]


async def create_user(admin: httpx.AsyncClient, email: str, password: str, org_id: str | None,
                      verified: bool = True) -> str:
    (await admin.post("/users", json={
        "username": email, "email": email, "enabled": True, "emailVerified": verified,
        "firstName": "Canlı", "lastName": "Test",   # Keycloak 26 profili ad/soyad ister
        "credentials": [{"type": "password", "value": password, "temporary": False}],
    })).raise_for_status()
    uid = (await admin.get("/users", params={"email": email, "exact": "true"})).json()[0]["id"]
    if org_id:
        (await admin.post(f"/organizations/{org_id}/members", json=uid)).raise_for_status()
    return uid


class Browser:
    """Keycloak sayfalarında gezen minimal tarayıcı.

    Keycloak çerezleri Secure; gerçek tarayıcılar localhost'u güvenli bağlam sayıp http'de
    de gönderir, httpx göndermez — çerezler burada elle taşınır. `redirect_uri`'ye giden
    yönlendirmede durur ve code/state'i döner (uygulamanın callback'ini test çağırır).
    """

    def __init__(self, redirect_prefix: str, stop_at: tuple[str, ...] = ()) -> None:
        self._http = httpx.AsyncClient(follow_redirects=False, timeout=20)
        self._cookies: dict[str, str] = {}
        self._redirect_prefix = redirect_prefix
        self._stop_at = stop_at      # bu adreslere giden yönlendirmede dur (örn. henüz olmayan portal)

    async def close(self) -> None:
        await self._http.aclose()

    async def open(self, url: str, data: dict | None = None) -> httpx.Response | dict:
        """Yönlendirmeleri izler; callback'e ulaşırsa {code, state}, değilse son sayfa."""
        for _ in range(10):
            headers = {"Cookie": "; ".join(f"{k}={v}" for k, v in self._cookies.items())}
            r = await (self._http.post(url, data=data, headers=headers) if data is not None
                       else self._http.get(url, headers=headers))
            for h in r.headers.get_list("set-cookie"):
                name, _, value = h.split(";", 1)[0].partition("=")
                self._cookies[name] = value
            if r.status_code not in (302, 303):
                return r
            url, data = r.headers["location"], None
            if self._stop_at and url.startswith(self._stop_at):
                return {"stopped_at": url}
            if url.startswith(self._redirect_prefix):
                query = parse_qs(urlparse(url).query)
                assert "code" in query, f"kod yok: {url[:200]}"
                return {"code": query["code"][0], "state": query["state"][0]}
        raise AssertionError("çok fazla yönlendirme")

    async def submit(self, page: httpx.Response, form_id: str, fields: dict) -> httpx.Response | dict:
        action = re.search(rf'id="{form_id}"[^>]*action="([^"]+)"', page.text)
        assert action, f"form yok: {form_id} | {_title(page)}"
        return await self.open(html.unescape(action.group(1)), fields)


async def browser_login(authorize_url: str, email: str, password: str,
                        redirect_prefix: str = "http://localhost:8100/auth/callback") -> dict[str, str]:
    """Organizations açıkken giriş identity-first: önce e-posta, sonra parola sayfası."""
    browser = Browser(redirect_prefix)
    try:
        page = await browser.open(authorize_url)
        for _ in range(3):
            if isinstance(page, dict):
                return page
            fields = {"username": email} if 'name="username"' in page.text else {}
            if 'name="password"' in page.text:
                fields |= {"password": password, "credentialId": ""}
            page = await browser.submit(page, "kc-form-login", fields)
        raise AssertionError(f"giriş tamamlanmadı: {_title(page)}")
    finally:
        await browser.close()


def _title(page) -> str:
    if isinstance(page, dict):
        return "callback"
    m = re.search(r'id="kc-page-title"[^>]*>\s*([^<]+)', page.text)
    return f"{page.status_code} {m.group(1).strip() if m else page.text[:120]}"


async def mailpit_link(to: str, contains: str) -> str:
    """Mailpit'teki son e-postadan bağlantıyı çıkarır (doğrulama, davet)."""
    async with httpx.AsyncClient(base_url="http://localhost:8025/api/v1") as mp:
        for _ in range(20):
            msgs = (await mp.get("/search", params={"query": f"to:{to}"})).json()["messages"]
            if msgs:
                body = (await mp.get(f"/message/{msgs[0]['ID']}")).json()["Text"]
                links = [u for u in re.findall(r"https?://\S+", body) if contains in u]
                if links:
                    return links[0]
            await asyncio.sleep(0.5)
    raise AssertionError(f"e-posta gelmedi: {to}")
