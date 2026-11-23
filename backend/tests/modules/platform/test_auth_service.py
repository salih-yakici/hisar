import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.limits import Limit as _Limit
from modules.platform.contract import TenantStatus
from modules.platform.services.login import LoginService, SingleRealm
from modules.platform.services.login_policies import TenantMembership
from tests.contracts.platform.fakes import FakeIdP, FakeLoginStateStore, FakeRateLimiter, FakeSessionStore, claims
from tests.contracts.world import PLATFORM_LIMITS, FakeWorld


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def idp(world):
    return FakeIdP(world)          # kurum üyesi kurum realm'inden girer (YT1)


@pytest.fixture
def sessions():
    return FakeSessionStore()


@pytest.fixture
def auth(world, idp, sessions):
    return LoginService(SingleRealm(idp), sessions, FakeLoginStateStore(), FakeRateLimiter(), PLATFORM_LIMITS[_Limit.LOGIN_PER_MINUTE_PER_IP],
                        TenantMembership(world, world))


async def _login(auth, idp, who, next_path="/x"):
    await auth.begin_login(next_path, register=False, client_ip="1.1.1.1")
    login, _ = idp.authorized[-1]
    return await auth.complete_login(idp.issue(who, login.nonce), login.oidc_state, login.oidc_state, "1.1.1.1")


async def test_login_binds_tenant_from_membership(auth, idp, sessions, world):
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1")
    sid, next_path = await _login(auth, idp, claims("u1"))
    assert next_path == "/x"
    session = sessions.data[sid]
    assert session.tenant_id == acme.id and session.realm == "t-acme" and session.permissions   # izinler belirteçten


async def test_application_realm_login_opens_no_tenant_session(world, sessions):
    """ANAYASA §15.29: başvuru realm'iyle (`hisar`) giren kurum üyesi kurum oturumu almaz; yalnızca başvuru."""
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1", role=Role.OWNER)
    idp = FakeIdP()                                                  # kurum realm'i değil
    auth = LoginService(SingleRealm(idp), sessions, FakeLoginStateStore(), FakeRateLimiter(), 100,
                        TenantMembership(world, world))
    sid, _ = await _login(auth, idp, claims("u1"))
    assert (sessions.data[sid].tenant_id, sessions.data[sid].permissions) == (None, ())
    assert world.audit == []


async def test_non_member_gets_no_tenant(auth, idp, sessions, world):
    """ADR-015 / security Z11: üye olmayan kiracıya girmez; ilk girişte üye oluşmaz."""
    acme = world.add_tenant("acme")
    sid, _ = await _login(auth, idp, claims("yabanci"))
    assert sessions.data[sid].tenant_id is None
    assert "yabanci" not in world.users[acme.id]


async def test_existing_role_kept_on_login(auth, idp, world):
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1", role=Role.OWNER)
    await _login(auth, idp, claims("u1"))
    assert world.users[acme.id]["u1"].role is Role.OWNER


async def test_no_org_means_no_tenant(auth, idp, sessions):
    sid, _ = await _login(auth, idp, claims("yeni"))
    assert sessions.data[sid].tenant_id is None


async def test_pending_application_not_bound(auth, idp, sessions, world):
    """Başvuru sahibi owner satırına sahip ama kiracı onaylanmadan bağlanmaz (signup görünür)."""
    t = world.add_tenant("bekleyen", status=TenantStatus.PENDING_APPROVAL, requested_by="u1")
    world.add_user(t, "u1", role=Role.OWNER)
    sid, _ = await _login(auth, idp, claims("u1"))
    assert sessions.data[sid].tenant_id is None


async def test_suspended_tenant_still_bound_for_status_display(auth, idp, sessions, world):
    t = world.add_tenant("askida", status=TenantStatus.SUSPENDED)
    world.add_user(t, "u1")
    sid, _ = await _login(auth, idp, claims("u1"))
    assert sessions.data[sid].tenant_id == t.id


async def test_state_is_single_use(auth, idp):
    await auth.begin_login("/", register=False, client_ip="ip")
    login, _ = idp.authorized[-1]
    await auth.complete_login(idp.issue(claims("u"), login.nonce), login.oidc_state, login.oidc_state, "ip")
    with pytest.raises(AppError) as exc:
        await auth.complete_login(idp.issue(claims("u"), login.nonce), login.oidc_state, login.oidc_state, "ip")
    assert exc.value.code == "invalid_login_state"


async def test_unknown_state_rejected(auth):
    with pytest.raises(AppError) as exc:
        await auth.complete_login("kod", "uydurma-state", "uydurma-state", "ip")
    assert exc.value.code == "invalid_login_state"


async def test_open_redirect_sanitized(auth, idp):
    _, next_path = await _login(auth, idp, claims("u"), next_path="https://kotu.test")
    assert next_path == "/"


async def test_register_flag_passed_to_idp(auth, idp):
    await auth.begin_login(None, register=True, client_ip="ip")
    assert idp.authorized[-1][1] is True


async def test_login_rate_limited_per_ip(auth):
    for _ in range(PLATFORM_LIMITS[Limit.LOGIN_PER_MINUTE_PER_IP]):
        await auth.begin_login("/", register=False, client_ip="9.9.9.9")
    with pytest.raises(AppError) as exc:
        await auth.begin_login("/", register=False, client_ip="9.9.9.9")
    assert exc.value.code == "rate_limited"
    await auth.begin_login("/", register=False, client_ip="8.8.8.8")   # başka IP etkilenmez


async def test_logout_deletes_session_and_hints_keycloak(auth, idp, sessions):
    """Z3: id_token_hint ile Keycloak onay sormadan kendi oturumunu da kapatır."""
    sid, _ = await _login(auth, idp, claims("u"))
    assert await auth.logout(sid) == "https://idp.test/logout?id_token_hint=idtok-u"
    assert sid not in sessions.data


async def test_logout_without_session_has_no_hint(auth):
    assert await auth.logout(None) == "https://idp.test/logout"


async def test_backchannel_logout_by_keycloak_session(auth, idp, sessions):
    """Z2: Keycloak'ta kapatılan oturuma bağlı portal oturumları düşer; diğerleri kalır."""
    a1, _ = await _login(auth, idp, claims("u1", sid="kc-sess-1"))
    a2, _ = await _login(auth, idp, claims("u1", sid="kc-sess-2"))
    b, _ = await _login(auth, idp, claims("u2", sid="kc-sess-3"))
    assert await auth.backchannel_logout("sid:kc-sess-1") == 1
    assert a1 not in sessions.data and {a2, b} <= set(sessions.data)


async def test_backchannel_logout_is_audited_in_the_tenant(auth, idp, world):
    """Y11: arka kanal iptali kurumun denetim kaydında (auth.logout, via backchannel, user_id ile)."""
    acme = world.add_tenant("acme")
    u = world.add_user(acme, "u1")
    await _login(auth, idp, claims("u1", sid="kc-bc"))
    assert await auth.backchannel_logout("sid:kc-bc") == 1
    i, (t, action, resource, detail) = len(world.audit) - 1, world.audit[-1]
    assert (t, action, resource, detail) == (acme.id, "auth.logout", str(u.id), {"via": "backchannel"})
    assert world.audit_users[i] == u.id


async def test_backchannel_logout_by_subject(auth, idp, sessions):
    s1, _ = await _login(auth, idp, claims("u1", sid="x1"))
    s2, _ = await _login(auth, idp, claims("u1", sid="x2"))
    assert await auth.backchannel_logout("sub:u1") == 2 and sessions.data == {}


async def test_backchannel_logout_invalid_token(auth):
    with pytest.raises(AppError):
        await auth.backchannel_logout("uydurma")


async def test_begin_login_returns_browser_binding(auth, idp):
    start = await auth.begin_login("/", register=False, client_ip="ip")
    assert start.browser_binding == idp.authorized[-1][0].oidc_state and start.authorize_url.startswith("https://idp")


@pytest.mark.parametrize("binding", [None, "", "baska-tarayicinin-state'i"])
async def test_callback_not_bound_to_this_browser_rejected(auth, idp, sessions, binding):
    """Giriş CSRF'i (security Z1): saldırganın başlattığı akışın geri dönüşü kurbanda tamamlanamaz."""
    await auth.begin_login("/", register=False, client_ip="ip")
    login, _ = idp.authorized[-1]
    with pytest.raises(AppError) as exc:
        await auth.complete_login(idp.issue(claims("saldirgan"), login.nonce), login.oidc_state, binding, "ip")
    assert exc.value.code == "invalid_login_state" and sessions.data == {}


async def test_relogin_drops_previous_session(auth, idp, sessions):
    old, _ = await _login(auth, idp, claims("u1"))
    await auth.begin_login("/", register=False, client_ip="ip")
    login, _ = idp.authorized[-1]
    new, _ = await auth.complete_login(idp.issue(claims("u1"), login.nonce), login.oidc_state, login.oidc_state, "ip",
                                       previous_session=old)
    assert old not in sessions.data and new in sessions.data


async def test_login_and_logout_are_audited_with_user_id(auth, idp, world):
    """Z12: kiracıya giriş/çıkış denetim kaydında, user_id ile."""
    acme = world.add_tenant("acme")
    u = world.add_user(acme, "u1")
    sid, _ = await _login(auth, idp, claims("u1"))
    await auth.logout(sid)
    events = [(a[1], a[2]) for a in world.audit if a[0] == acme.id]
    assert events == [("auth.login", str(u.id)), ("auth.logout", str(u.id))]


async def test_login_without_tenant_writes_no_tenant_audit(auth, idp, world):
    await _login(auth, idp, claims("kiracisiz"))
    assert world.audit == []


async def test_unverified_email_never_bound_to_tenant(auth, idp, sessions, world):
    """Y1 ek savunma: realm ayarı kapansa bile doğrulanmamış e-posta kiracıya girmez."""
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1")
    sid, _ = await _login(auth, idp, claims("u1", verified=False))
    assert sessions.data[sid].tenant_id is None


async def test_login_projects_groups_from_token(auth, idp, world):
    """YT2 K1: gruplar Keycloak'tan — belirteçteki `groups` talebi users.groups'a yazılır; talep yoksa dokunulmaz."""
    from dataclasses import replace
    acme = world.add_tenant("acme")
    world.add_user(acme, "u1", groups=("eski",))
    await _login(auth, idp, claims("u1"))
    assert world.users[acme.id]["u1"].groups == ("eski",)
    await _login(auth, idp, replace(claims("u1"), groups=("ik", "finans")))
    assert world.users[acme.id]["u1"].groups == ("finans", "ik")
