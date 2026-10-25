"""1.1.3 bitti kriteri, uçtan uca ve gerçek bileşenlerle (ADR-014):

Keycloak kayıt formu → Mailpit doğrulama bağlantısı → POST /signup → operatör onayı
(gerçek Keycloak org + LiteLLM takımı + onay e-postası) → yeniden giriş → /tenants/me.
İki kiracı: her biri yalnızca kendini görür.
"""
import asyncio
import re
import secrets

import httpx
import pytest

from apps.ops_api.cli import build_provisioning
from apps.portal_api.config import get_ops_settings as get_settings
from apps.portal_api.main import create_app
from hisar_core.db import make_engine

from .db_helpers import drop_tenant, fresh_client_ip
from .keycloak_helpers import Browser, admin_client, mailpit_link

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}
CALLBACK = f"{get_settings().portal_api_url}/auth/callback"


async def _callback(client: httpx.AsyncClient, result) -> None:
    assert isinstance(result, dict), f"callback'e ulaşılamadı: {getattr(result, 'status_code', result)}"
    r = await client.get("/auth/callback", params=result)
    assert r.status_code == 302, r.text


async def _register(client: httpx.AsyncClient, browser: Browser, email: str, password: str) -> None:
    """Kayıt formu → doğrulama e-postası → bağlantı → parola (Keycloak 26.7: e-posta kanıtlandıktan sonra) → portal
    oturumu."""
    authorize = (await client.get("/auth/register")).headers["location"]
    page = await browser.open(authorize)
    assert 'id="password"' not in page.text, "kayıt formunda parola alanı olmamalı (26.7 akışı)"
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


async def _onboard(app, slug: str) -> dict:
    run = secrets.token_hex(3)
    who = {"slug": f"{slug}-{run}", "email": f"{slug}-{run}@kayit.test",
           "password": "Kayit-Test-" + secrets.token_hex(6)}
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=fresh_client_ip()),
                               base_url=get_settings().portal_api_url)
    browser = Browser(CALLBACK)
    who.update(client=client, browser=browser)

    await _register(client, browser, who["email"], who["password"])
    me = (await client.get("/auth/me")).json()
    assert me["email_verified"] and me["tenant"] is None and me["signup"] is None

    r = await client.post("/signup", json={"company_name": f"{slug.title()} AŞ", "slug": who["slug"]}, headers=CSRF)
    assert r.status_code == 201, r.text
    who["tenant_id"] = r.json()["tenant_id"]
    assert (await client.get("/tenants/me")).json()["error"]["code"] == "no_tenant"
    return who


async def _relogin(who: dict) -> None:
    """Keycloak oturumu açık: parola sorulmadan yeni token organizasyonu taşır (docs/03)."""
    authorize = (await who["client"].get("/auth/login")).headers["location"]
    await _callback(who["client"], await who["browser"].open(authorize))


async def _cleanup(made: list[dict]) -> None:
    s = get_settings()
    admin = await admin_client()
    async with httpx.AsyncClient(base_url=s.litellm_base_url,
                                 headers={"Authorization": f"Bearer {s.litellm_master_key}"}) as llm:
        teams = (await llm.get("/team/list")).json()
        for who in made:
            for u in (await admin.get("/users", params={"email": who["email"], "exact": "true"})).json():
                await admin.delete(f"/users/{u['id']}")
            for o in (await admin.get("/organizations", params={"search": who["slug"]})).json():
                if o.get("alias") == who["slug"]:
                    await admin.delete(f"/organizations/{o['id']}")
            ids = [t["team_id"] for t in teams if (t.get("metadata") or {}).get("tenant_id") == who.get("tenant_id")]
            if ids:
                await llm.post("/team/delete", json={"team_ids": ids})
            if who.get("tenant_id"):
                await drop_tenant(who["tenant_id"])
            await who["client"].aclose()
            await who["browser"].close()
    await admin.aclose()


async def test_signup_approval_login_two_tenants():
    try:
        async with httpx.AsyncClient(timeout=3) as http:
            await http.get(f"{get_settings().keycloak_public_url}/realms/hisar")
            await http.get("http://localhost:8025/api/v1/info")
    except httpx.HTTPError:
        pytest.skip("Keycloak / Mailpit çalışmıyor (make up)")

    app = create_app()
    made: list[dict] = []
    engine = make_engine()
    try:
        async with app.router.lifespan_context(app), httpx.AsyncClient(timeout=20) as http:
            for slug in ("anadolu", "ege"):
                made.append(await _onboard(app, slug))

            provisioning = build_provisioning(http, engine)
            for who in made:
                me = (await who["client"].get("/auth/me")).json()
                assert me["signup"]["status"] == "pending_approval"
                tenant = await provisioning.approve(who["slug"], "canli-test")
                assert tenant.status == "active"
                assert "onaylandı" in (await mailpit_link_subject(who["email"]))

                # onaydan sonra eski oturum: başvuru "active", kiracı henüz bağlı değil
                assert (await who["client"].get("/auth/me")).json()["signup"]["status"] == "active"
                await _relogin(who)

            a, b = made
            ta = (await a["client"].get("/tenants/me")).json()
            tb = (await b["client"].get("/tenants/me")).json()
            assert ta["id"] == a["tenant_id"] and ta["status"] == "active"
            assert tb["id"] == b["tenant_id"] and ta["id"] != tb["id"]
            assert (await a["client"].get("/auth/me")).json()["role"] == "owner"
    finally:
        await engine.dispose()
        await _cleanup(made)


async def mailpit_link_subject(to: str, timeout_s: float = 30.0) -> str:
    """Onay e-postasını portal-api'nin bildirim işi (DBOS) gönderir: posta kutusu bir süre yoklanır."""
    deadline = asyncio.get_running_loop().time() + timeout_s
    async with httpx.AsyncClient(base_url="http://localhost:8025/api/v1") as mp:
        while True:
            msgs = (await mp.get("/search", params={"query": f"to:{to} subject:onaylandı"})).json()["messages"]
            if msgs or asyncio.get_running_loop().time() > deadline:
                return msgs[0]["Subject"] if msgs else ""
            await asyncio.sleep(1)
