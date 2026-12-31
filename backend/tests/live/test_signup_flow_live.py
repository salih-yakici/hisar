"""1.1.3 bitti kriteri, uçtan uca ve gerçek bileşenlerle (ADR-014):

Başvuru realm'inde kayıt formu → Mailpit doğrulama bağlantısı → POST /signup → operatör onayı (gerçek kurum
realm'i + sahip hesabı + LiteLLM takımı + onay e-postası) → kurum realm'inin parola belirleme e-postası → kurum
realm'inden giriş → /tenants/me. İki kiracı: her biri yalnızca kendini görür. Başvuru realm'indeki oturum kurum
oturumu olmaz (ANAYASA §15.29). Portal çalışan konteynerden (Traefik), onay ops-api CLI'ıyla.
"""
import asyncio
import re
import secrets

import httpx
import pytest

from apps.ops_api.config import get_ops_settings as get_settings
from hisar_core.org_token import realm_of_slug

from .conftest import ops_cli, purge
from .keycloak_helpers import CALLBACK, MAILPIT, Browser, browser_login, mailpit_link, portal_client

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}


async def _callback(client: httpx.AsyncClient, result) -> None:
    assert isinstance(result, dict), f"callback'e ulaşılamadı: {getattr(result, 'status_code', result)}"
    r = await client.get("/auth/callback", params=result)
    assert r.status_code == 302, r.text


async def _register(client: httpx.AsyncClient, browser: Browser, email: str, password: str) -> None:
    """Kayıt formu → doğrulama e-postası → bağlantı → parola (Keycloak 26.7'den beri e-posta kanıtlandıktan sonra) →
    portal oturumu."""
    authorize = (await client.get("/auth/register")).headers["location"]
    page = await browser.open(authorize)
    assert 'id="password"' not in page.text, "kayıt formunda parola alanı olmamalı (26.7'den beri)"
    page = await browser.submit(page, "kc-register-form", {"email": email, "firstName": "Canlı", "lastName": "Kayıt"})
    assert not isinstance(page, dict) and "kc-register-form" not in page.text, "kayıt formu reddedildi"

    result = await browser.open(await mailpit_link(email, "action-token"))
    if not isinstance(result, dict) and 'id="password-new"' in result.text:      # parola belirleme
        result = await browser.submit(result, "kc-passwd-update-form",
                                      {"password-new": password, "password-confirm": password})
    if not isinstance(result, dict):   # "devam etmek için tıkla" ara sayfası
        proceed = re.search(r'href="([^"]*login-actions[^"]*)"', result.text)
        assert proceed, "doğrulama sonrası devam bağlantısı yok"
        result = await browser.open(proceed.group(1).replace("&amp;", "&"))
    await _callback(client, result)


async def _onboard(slug: str, made: list[dict]) -> dict:
    """Kayıt kaydı önce `made`'e girer: yarıda kalırsa da temizlenir."""
    run = secrets.token_hex(3)
    who = {"slug": f"canli-{slug}-{run}", "email": f"canli-{slug}-{run}@canli.test",
           "password": "Kayit-Test-" + secrets.token_hex(6), "client": portal_client(), "browser": Browser(CALLBACK)}
    made.append(who)
    client, browser = who["client"], who["browser"]

    await _register(client, browser, who["email"], who["password"])
    me = (await client.get("/auth/me")).json()
    assert me["email_verified"] and me["tenant"] is None and me["signup"] is None

    r = await client.post("/signup", json={"company_name": f"{slug.title()} AŞ", "slug": who["slug"]}, headers=CSRF)
    assert r.status_code == 201, r.text
    who["tenant_id"] = r.json()["tenant_id"]
    assert (await client.get("/tenants/me")).json()["error"]["code"] == "no_tenant"
    return who


async def _set_password(email: str, slug: str, password: str) -> None:
    """Kurum realm'inin parola belirleme e-postası (onayda sahibe gider): bağlantı → yeni parola."""
    browser = Browser(CALLBACK)
    try:
        page = await browser.open(await mailpit_link(email, f"/realms/{realm_of_slug(slug)}/"))
        for _ in range(4):
            if isinstance(page, dict) or "kc-passwd-update-form" in page.text:
                break
            proceed = re.search(r'href="([^"]*(?:action-token|login-actions)[^"]*)"', page.text)
            if not proceed:
                break
            page = await browser.open(proceed.group(1).replace("&amp;", "&"))
        if not isinstance(page, dict) and "kc-passwd-update-form" in page.text:
            await browser.submit(page, "kc-passwd-update-form", {"password-new": password, "password-confirm": password})
    finally:
        await browser.close()


async def _relogin(who: dict) -> None:
    """Kurum bulma (e-posta) → kurum realm'i: sahip hesabı orada, parolasını e-postadaki bağlantıyla belirler."""
    await _set_password(who["email"], who["slug"], who["password"])
    authorize = (await who["client"].get("/auth/login", params={"email": who["email"]})).headers["location"]
    assert f"/realms/{realm_of_slug(who['slug'])}/" in authorize
    await _callback(who["client"], await browser_login(authorize, who["email"], who["password"], CALLBACK))


async def _cleanup(made: list[dict]) -> None:
    for who in made:
        await who["client"].aclose()
        await who["browser"].close()
    await purge(made)


async def test_signup_approval_login_two_tenants(portal_limits):
    try:
        async with httpx.AsyncClient(timeout=3) as http:
            await http.get(f"{get_settings().keycloak_public_url}/realms/hisar")
            await http.get(f"{MAILPIT}/api/v1/info")
    except httpx.HTTPError:
        pytest.skip("Keycloak / Mailpit çalışmıyor (make up)")

    made: list[dict] = []
    try:
        for slug in ("anadolu", "ege"):
            await _onboard(slug, made)

        for who in made:
            me = (await who["client"].get("/auth/me")).json()
            assert me["signup"]["status"] == "pending_approval"
            out = await ops_cli("approve", who["slug"])
            assert f"{who['slug']}: active" in out, out
            assert "onaylandı" in (await mailpit_link_subject(who["email"]))

            # başvuru realm'indeki oturum kurum oturumu olmaz: başvuru "active", kiracı bağlı değil
            assert (await who["client"].get("/auth/me")).json()["signup"]["status"] == "active"
            await _relogin(who)

        a, b = made
        ta = (await a["client"].get("/tenants/me")).json()
        tb = (await b["client"].get("/tenants/me")).json()
        assert ta["id"] == a["tenant_id"] and ta["status"] == "active"
        assert tb["id"] == b["tenant_id"] and ta["id"] != tb["id"]
        assert (await a["client"].get("/auth/me")).json()["role"] == "owner"
    finally:
        await _cleanup(made)


async def mailpit_link_subject(to: str, timeout_s: float = 30.0) -> str:
    """Onay e-postasını portal-api'nin bildirim işi (DBOS) gönderir: posta kutusu bir süre yoklanır."""
    deadline = asyncio.get_running_loop().time() + timeout_s
    async with httpx.AsyncClient(base_url=f"{MAILPIT}/api/v1") as mp:
        while True:
            msgs = (await mp.get("/search", params={"query": f"to:{to} subject:onaylandı"})).json()["messages"]
            if msgs or asyncio.get_running_loop().time() > deadline:
                return msgs[0]["Subject"] if msgs else ""
            await asyncio.sleep(1)
