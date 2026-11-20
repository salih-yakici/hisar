"""Canlı testler için: Keycloak yönetimi (master admin), kurum realm'i ve gerçek giriş formunu dolduran 'tarayıcı'.

Yalnızca test kurulumu; uygulama kodu bunları kullanmaz. Kurum üyesi yalnızca kurum realm'inde (`t-<kısa ad>`, YT1);
başvuru realm'i (`hisar`) yalnızca kayıt / başvuru içindir.
"""
import asyncio
import html
import re
from urllib.parse import parse_qs, urlparse

import httpx
from dotenv import dotenv_values

from apps.portal_api.config import get_ops_settings as get_settings
from hisar_core.config import ENV_FILE
from hisar_core.org_token import realm_of_slug

ENV = dotenv_values(ENV_FILE)
KC = get_settings().keycloak_public_url


async def admin_client(realm: str | None = None) -> httpx.AsyncClient:
    """Master yöneticisiyle realm yönetimi; varsayılan başvuru realm'i."""
    async with httpx.AsyncClient() as http:
        r = await http.post(f"{KC}/realms/master/protocol/openid-connect/token", data={
            "grant_type": "password", "client_id": "admin-cli",
            "username": ENV["KC_BOOTSTRAP_ADMIN_USERNAME"], "password": ENV["KC_BOOTSTRAP_ADMIN_PASSWORD"],
        })
    r.raise_for_status()
    return httpx.AsyncClient(base_url=f"{KC}/admin/realms/{realm or get_settings().keycloak_realm}",
                             headers={"Authorization": f"Bearer {r.json()['access_token']}"})


def tenant_realms(http: httpx.AsyncClient):
    """Kurum realm'leri üretimdeki adaptörle (kasadaki hisar-provisioner kimliği: BAO_* ortamı gerekir)."""
    from apps.ops_api.dependencies import build_realms

    return build_realms(http)


async def realm_member(http: httpx.AsyncClient, slug: str, tenant_id, email: str, password: str,
                       role: str = "owner") -> str:
    """Kurum realm'i (yoksa açılır) + sistem rolüyle parolalı üye; kimliği (`sub`) döner."""
    realms = tenant_realms(http)
    await realms.ensure(slug, tenant_id, slug)
    subject, _ = await realms.ensure_user(slug, email, (f"rol:{role}",))
    await set_password(slug, subject, email, password)
    return subject


async def set_password(slug: str, subject: str, email: str, password: str) -> None:
    """Kurum realm'indeki hesaba kalıcı parola (kurulum e-postasının yerine; Keycloak 26 profili ad/soyad ister)."""
    admin = await admin_client(realm_of_slug(slug))
    try:
        (await admin.put(f"/users/{subject}", json={"email": email, "emailVerified": True,
                                                         "firstName": "Canlı", "lastName": "Test"})).raise_for_status()
        (await admin.put(f"/users/{subject}/reset-password",
                         json={"type": "password", "value": password, "temporary": False})).raise_for_status()
    finally:
        await admin.aclose()


async def create_user(admin: httpx.AsyncClient, email: str, password: str, verified: bool = True) -> str:
    (await admin.post("/users", json={
        "username": email, "email": email, "enabled": True, "emailVerified": verified,
        "firstName": "Canlı", "lastName": "Test",   # Keycloak 26 profili ad/soyad ister
        "credentials": [{"type": "password", "value": password, "temporary": False}],
    })).raise_for_status()
    return (await admin.get("/users", params={"email": email, "exact": "true"})).json()[0]["id"]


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
    """Giriş formu: e-posta ve parola aynı sayfada ya da (identity-first) ardışık sayfalarda."""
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
    """Mailpit'te kişiye giden en yeni, `contains` geçen bağlantı (doğrulama, davet, parola belirleme)."""
    async with httpx.AsyncClient(base_url="http://localhost:8025/api/v1") as mp:
        for _ in range(20):
            for msg in (await mp.get("/search", params={"query": f"to:{to}"})).json()["messages"]:   # yeniden eskiye
                body = (await mp.get(f"/message/{msg['ID']}")).json()["Text"]
                links = [u for u in re.findall(r"https?://\S+", body) if contains in u]
                if links:
                    return links[0]
            await asyncio.sleep(0.5)
    raise AssertionError(f"e-posta gelmedi: {to}")


def totp(secret: str, at: float | None = None) -> str:
    """RFC 6238 (SHA-1, 6 hane, 30 sn) — Keycloak'ın hisar-ops OTP politikası. Anahtar, kurulum sayfasındaki
    `totpSecret` değerinin baytlarıdır (karekod bunun Base32'si)."""
    import hashlib
    import hmac
    import struct
    import time

    counter = int((time.time() if at is None else at) // 30)
    digest = hmac.new(secret.encode(), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    return f"{(struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


_USED_WINDOW: dict[str, int] = {}


async def fresh_totp(secret: str) -> str:
    """Keycloak aynı kodun ikinci kullanımını reddeder: bu sır için kullanılmış 30 sn penceresini bekle."""
    import time

    now = time.time()
    if int(now // 30) <= _USED_WINDOW.get(secret, -1):
        await asyncio.sleep(30 - now % 30 + 0.5)        # bir sonraki pencerenin başı
    _USED_WINDOW[secret] = int(time.time() // 30)
    return totp(secret)


async def ops_login(authorize_url: str, email: str, password: str, redirect_prefix: str, *,
                    new_password: str | None = None, totp_secret: str | None = None) -> tuple[dict, str | None]:
    """hisar-ops realm'i girişi: parola → (geçici parolaysa) değişim → (ilk girişte) TOTP kurulumu → OTP kodu.
    {code, state} ve (kurulduysa) TOTP sırrını döner."""
    browser = Browser(redirect_prefix)
    try:
        page = await browser.open(authorize_url)
        for _ in range(6):
            if isinstance(page, dict):
                return page, totp_secret
            names = set(re.findall(r'name="([^"]+)"', page.text))
            action = re.search(r'<form[^>]*action="([^"]+)"', page.text)
            assert action, f"form yok: {_title(page)}"
            if "password-new" in names:
                fields = {"password-new": new_password, "password-confirm": new_password}
            elif "totpSecret" in names:
                totp_secret = html.unescape(re.search(r'name="totpSecret"[^>]*value="([^"]+)"', page.text).group(1))
                fields = {"totp": await fresh_totp(totp_secret), "totpSecret": totp_secret, "userLabel": "test"}
            elif "otp" in names:
                assert totp_secret, "OTP sırrı yok"
                fields = {"otp": await fresh_totp(totp_secret)}
            elif "password" in names:
                fields = {"username": email, "password": password, "credentialId": ""}
            else:
                raise AssertionError(f"bilinmeyen sayfa: {_title(page)}")
            page = await browser.open(html.unescape(action.group(1)), fields)
        raise AssertionError(f"giriş tamamlanmadı: {_title(page)}")
    finally:
        await browser.close()
