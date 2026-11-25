"""portal-api HTTP sözleşmesi: oturum çerezi, CSRF, /auth/*, /tenants/me (docs/03)."""
from urllib.parse import parse_qs, urlparse

import pytest

from apps.ops_api.config import get_ops_settings as get_settings
from hisar_core.identity import Role
from modules.platform.contract import TenantStatus
from modules.platform.services.login import SingleRealm
from tests.contracts.platform.fakes import claims

from .conftest import CSRF
from .conftest import sign_in as _sign_in

SESSION_COOKIE = "hisar_session"     # yerel (http): düz ad; Secure'da __Host- öneki


async def test_callback_sets_hardened_cookie_and_redirects_to_portal(client, idp, world):
    world.add_tenant("acme")
    r = await _sign_in(client, idp, claims("u1"))
    assert r.status_code == 302
    assert r.headers["location"] == f"{get_settings().portal_url}/panel"
    cookie = r.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE}=" in cookie and "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie


async def test_login_sets_binding_cookie(client):
    r = await client.get("/auth/login")
    cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith("hisar_login=")).lower()
    assert "httponly" in cookie and "path=/" in cookie and "samesite=lax" in cookie


async def test_login_passes_chosen_language_to_idp(client, idp):
    await client.get("/auth/login", params={"lang": "en"})
    assert idp.lang == "en"
    await client.get("/auth/register")
    assert idp.lang == "tr"
    assert (await client.get("/auth/login", params={"lang": "de"})).status_code == 422


async def test_secure_cookies_use_host_prefix(client, world, idp, monkeypatch):
    """docs/09 Y7: Secure'da çerezler `__Host-` önekli — Path=/, Domain yok; alt alan adı çerezi ezemez."""
    from apps.portal_api.config import get_portal_settings

    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    get_portal_settings.cache_clear()
    try:
        r = await client.get("/auth/login")
        login = next(h for h in r.headers.get_list("set-cookie") if h.startswith("__Host-hisar_login=")).lower()
        assert "secure" in login and "path=/" in login and "domain=" not in login
        world.add_tenant("acme")
        client.cookies.set("__Host-hisar_login", r.cookies["__Host-hisar_login"])   # http istemci Secure göndermez
        state = parse_qs(urlparse(r.headers["location"]).query)["state"][0]
        login_req, _ = idp.authorized[-1]
        r = await client.get("/auth/callback", params={"code": idp.issue(claims("u1"), login_req.nonce),
                                                       "state": state})
        session = next(h for h in r.headers.get_list("set-cookie") if h.startswith("__Host-hisar_session="))
        assert "secure" in session.lower() and "domain=" not in session.lower()
    finally:
        get_portal_settings.cache_clear()


async def test_login_csrf_callback_from_other_browser_rejected(world, idp, sessions):
    """Saldırgan kendi tarayıcısında girişi başlatır; callback bağlantısını kurban açar."""
    import httpx

    from apps.portal_api import dependencies as deps
    from apps.portal_api.main import create_app
    from apps.portal_api.wiring import platform as platform_wiring
    from tests.contracts.platform.fakes import FakeLoginStateStore, FakeRateLimiter

    app = create_app()
    states = FakeLoginStateStore()
    app.dependency_overrides.update({
        platform_wiring.get_identity_provider: lambda: SingleRealm(idp), deps.get_session_store: lambda: sessions,
        platform_wiring.get_login_state_store: lambda: states, deps.get_rate_limiter: lambda: FakeRateLimiter(),
        platform_wiring.get_directory: lambda: world, deps.get_scope: lambda: world,
    })
    world.add_tenant("saldirgan-kiracisi")
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as attacker, \
                httpx.AsyncClient(transport=transport, base_url="http://api.test") as victim:
            r = await attacker.get("/auth/login")
            state = parse_qs(urlparse(r.headers["location"]).query)["state"][0]
            login, _ = idp.authorized[-1]
            code = idp.issue(claims("saldirgan"), login.nonce)

            r = await victim.get("/auth/callback", params={"code": code, "state": state})
            assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_login_state")
            assert SESSION_COOKIE not in r.headers.get("set-cookie", "")
            assert sessions.data == {}


async def test_me_requires_session(client):
    r = await client.get("/auth/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "not_authenticated"


async def test_forged_cookie_rejected(client):
    client.cookies.set(SESSION_COOKIE, "uydurma")
    assert (await client.get("/auth/me")).status_code == 401


async def test_me_with_active_tenant(client, idp, world):
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1", role=Role.ADMIN)
    await _sign_in(client, idp, claims("u1"))
    body = (await client.get("/auth/me")).json()
    assert body["tenant"]["slug"] == "acme" and body["role"] == "admin" and body["signup"] is None


async def test_me_without_tenant_shows_pending_signup(client, idp, world):
    world.add_tenant("bekleyen", status=TenantStatus.PENDING_APPROVAL, requested_by="yeni")
    await _sign_in(client, idp, claims("yeni"))
    body = (await client.get("/auth/me")).json()
    assert body["tenant"] is None
    assert body["signup"]["status"] == "pending_approval" and body["signup"]["slug"] == "bekleyen"


async def test_tenants_me_for_active_tenant(client, idp, world):
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1", role=Role.OWNER)
    await _sign_in(client, idp, claims("u1"))
    body = (await client.get("/tenants/me")).json()
    assert body["id"] == str(acme.id) and body["limits"]["request_output_tokens"] == 8000
    # Ön yüzün okuduğu kısıtlar adıyla sözleşmede (grup seçici, grup ağacı, SSO kuralı; YT3 K11) — limits.toml'dan
    limits = body["limits"]
    assert (limits["assistant_prompt_max_chars"], limits["resource_groups_max"], limits["group_depth_max"],
            limits["group_sso_rules_max"]) == (20000, 20, 4, 5)
    # Asistan sihirbazı ve skill düzenleyici sınırları (DZ5 adım 1); biçim skill'i türetilmiş: min(gövde, 1500)
    assert (limits["tools_per_assistant"], limits["delegates_per_assistant"], limits["skills_per_assistant"],
            limits["mcp_per_assistant"], limits["skill_body_max_chars"], limits["skill_files_max"],
            limits["skill_format_body_max_chars"]) == (6, 3, 20, 25, 20000, 10, 1500)


def test_tenants_me_limits_named_in_openapi():
    from scripts.openapi import schema
    out = schema("portal")["components"]["schemas"]["TenantLimitsOut"]
    named = {"assistant_prompt_max_chars", "resource_groups_max", "group_depth_max", "group_sso_rules_max",
             "tools_per_assistant", "delegates_per_assistant", "skills_per_assistant", "mcp_per_assistant",
             "skill_body_max_chars", "skill_files_max", "skill_format_body_max_chars"}
    assert named <= set(out["required"]) and out["additionalProperties"] == {"type": "integer"}


async def test_tenants_me_without_tenant(client, idp):
    await _sign_in(client, idp, claims("yeni"))
    r = await client.get("/tenants/me")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "no_tenant")


@pytest.mark.parametrize(("status", "code"), [
    (TenantStatus.PENDING_APPROVAL, "no_tenant"),       # başvuru oturuma bağlanmaz (ADR-015)
    (TenantStatus.SUSPENDED, "tenant_not_active"),
])
async def test_tenants_me_for_inactive_tenant(client, idp, world, status, code):
    t = world.add_tenant("x", status=status)
    world.add_user(t, "u1")
    await _sign_in(client, idp, claims("u1"))
    r = await client.get("/tenants/me")
    assert (r.status_code, r.json()["error"]["code"]) == (403, code)


async def test_suspension_takes_effect_on_existing_session(client, idp, world):
    """Durum her istekte okunur: askıya alınan kiracının açık oturumu da düşer."""
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1")
    await _sign_in(client, idp, claims("u1"))
    assert (await client.get("/tenants/me")).status_code == 200
    world.tenants[acme.id] = type(acme)(acme.id, acme.name, acme.slug, TenantStatus.SUSPENDED)
    assert (await client.get("/tenants/me")).status_code == 403


async def test_user_removed_from_tenant_loses_access(client, idp, world):
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1")
    await _sign_in(client, idp, claims("u1"))
    world.users[acme.id].clear()
    assert (await client.get("/tenants/me")).json()["error"]["code"] == "not_authenticated"


async def test_logout_requires_csrf_header(client, idp, world):
    await _sign_in(client, idp, claims("u1"))
    r = await client.post("/auth/logout")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "csrf_required")


async def test_logout_ends_session(client, idp, sessions):
    await _sign_in(client, idp, claims("u1"))
    r = await client.post("/auth/logout", headers=CSRF)
    assert r.json() == {"logout_url": "https://idp.test/logout?id_token_hint=idtok-u1"}
    assert sessions.data == {}
    assert f'{SESSION_COOKIE}=""' in r.headers["set-cookie"] or "max-age=0" in r.headers["set-cookie"].lower()


@pytest.mark.parametrize("params", [{}, {"code": "x"}, {"state": "x"}, {"error": "access_denied", "state": "x"}])
async def test_callback_without_code_or_state(client, params):
    r = await client.get("/auth/callback", params=params)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_login_state")


async def test_register_redirect(client, idp):
    r = await client.get("/auth/register")
    assert r.status_code == 302 and "register=True" in r.headers["location"]


async def test_backchannel_logout_endpoint_needs_no_csrf_and_revokes(client, idp, sessions):
    await _sign_in(client, idp, claims("u1", sid="kc-oturum"))
    assert (await client.get("/auth/me")).status_code == 200
    r = await client.post("/auth/backchannel-logout", data={"logout_token": "sid:kc-oturum"})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert (await client.get("/auth/me")).status_code == 401


@pytest.mark.parametrize("data", [{}, {"logout_token": "gecersiz"}])
async def test_backchannel_logout_rejects_bad_token(client, data):
    r = await client.post("/auth/backchannel-logout", data=data)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_login_state")


def test_https_portal_requires_secure_cookie(monkeypatch):
    """Ö5: TLS arkasında Secure olmayan oturum çerezi yapılandırması reddedilir."""
    from apps.portal_api.config import get_portal_settings
    from apps.portal_api.main import create_app

    monkeypatch.setenv("PORTAL_URL", "https://portal.hisar.test")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    get_portal_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="SESSION_COOKIE_SECURE"):
            create_app()
    finally:
        get_portal_settings.cache_clear()


async def test_identity_provider_is_one_instance_per_app():
    """Ö7: JWKS önbelleği istekler arasında korunsun diye tek nesne."""

    from apps.portal_api.main import create_app
    from apps.portal_api.wiring.platform import get_identity_provider

    app = create_app()
    async with app.router.lifespan_context(app):
        class R:
            pass
        req = R()
        req.app = app
        assert get_identity_provider(req) is get_identity_provider(req)


async def test_backchannel_logout_body_size_limited(client):
    r = await client.post("/auth/backchannel-logout", content=b"logout_token=" + b"a" * 20_000,
                          headers={"content-type": "application/x-www-form-urlencoded"})
    assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_login_state")
