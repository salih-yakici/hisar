"""YT1 (ADR-092): kurum başına realm'le giriş — e-postadan kurum bulunur ve o realm'e gidilir; geri dönüş girişin
başladığı realm'de doğrulanır; kurum realm'inin `tenant_id` iddiası üyelikle uyuşmazsa kuruma bağlanılmaz; izinler
belirteçten oturuma; izinli realm adları; arka kanal çıkışında realm belirteçten."""
import jwt
import pytest

from hisar_core.errors import AppError
from modules.platform.adapters.keycloak_oidc import KeycloakIdentityProviders
from modules.platform.domain.login import IdentityClaims
from modules.platform.services.login import LoginService
from modules.platform.services.login_policies import TenantMembership
from tests.contracts.platform.fakes import FakeIdP, FakeLoginStateStore, FakeRateLimiter, FakeSessionStore
from tests.contracts.world import FakeWorld


class Providers:
    base_realm = "hisar"

    def __init__(self):
        self.idps = {}

    def for_realm(self, realm):
        return self.idps.setdefault(realm or "hisar", FakeIdP())

    def realm_of_token(self, token):
        return "hisar"

    def realm_of_slug(self, slug):
        return f"t-{slug}"


@pytest.fixture
def setup():
    world, idps, sessions = FakeWorld(), Providers(), FakeSessionStore()
    svc = LoginService(idps, sessions, FakeLoginStateStore(), FakeRateLimiter(), 100,
                       TenantMembership(world, world), resolve_realm=world.realm_slug_for_email,
                       resolve_sso=world.sso_slug_for_email)
    return world, idps, sessions, svc


async def _login(svc, idps, realm, claims, email=None):
    start = await svc.begin_login("/", "1.2.3.4", email=email)
    login, _ = idps.for_realm(realm).authorized[-1]
    code = idps.for_realm(realm).issue(claims, login.nonce)
    return await svc.complete_login(code, start.browser_binding, start.browser_binding, "1.2.3.4")


async def test_email_routes_to_tenant_realm_and_session_carries_permissions(setup):
    world, idps, sessions, svc = setup
    t = world.add_tenant("acme")
    world.add_user(t, "kc-ayse")
    world.realm_emails = {"ayse@acme.test": "acme"}
    claims = IdentityClaims("kc-ayse", "ayse@acme.test", True, realm="t-acme", tenant_id=str(t.id),
                            permissions=("knowledge.collections.manage",))
    sid, _ = await _login(svc, idps, "t-acme", claims, email="Ayse@acme.test")
    data = await sessions.get(sid)
    assert data.tenant_id == t.id and data.realm == "t-acme" and data.permissions == ("knowledge.collections.manage",)
    assert "hisar" not in idps.idps                   # başvuru realm'ine hiç gidilmedi


async def test_tenant_claim_mismatch_does_not_bind_tenant(setup):
    world, idps, sessions, svc = setup
    acme, other = world.add_tenant("acme"), world.add_tenant("baska")
    world.add_user(acme, "kc-ayse")
    world.realm_emails = {"ayse@acme.test": "acme"}
    claims = IdentityClaims("kc-ayse", "ayse@acme.test", True, realm="t-acme", tenant_id=str(other.id),
                            permissions=("platform.users.manage",))
    data = await sessions.get((await _login(svc, idps, "t-acme", claims, email="ayse@acme.test"))[0])
    assert data.tenant_id is None and data.permissions == ()


async def test_unknown_email_goes_to_signup_realm(setup):
    world, idps, sessions, svc = setup
    await svc.begin_login("/", "1.2.3.4", email="yeni@bilinmeyen.test")
    assert list(idps.idps) == ["hisar"]


def test_realm_names_and_token_issuer():
    providers = KeycloakIdentityProviders(type("B", (), {"realm": "hisar"})(), lambda r: r)
    assert providers.allowed("hisar") and providers.allowed("t-acme") and providers.allowed("t-acme-2")
    for bad in ("master", "hisar-ops", "t-", "T-acme", "t-acme/../master", "acme"):
        assert not providers.allowed(bad), bad
    token = jwt.encode({"iss": "http://kc.test/realms/t-acme"}, "k", algorithm="HS256")
    assert providers.realm_of_token(token) == "t-acme"
    with pytest.raises(AppError):
        providers.realm_of_token(jwt.encode({"iss": "http://kc.test/realms/master"}, "k", algorithm="HS256"))


async def test_sso_domain_goes_straight_to_tenant_provider(setup):
    """SSO kurum realm'inde (YT1): alan adı kurumun canlı SSO'suysa kc_idp_hint; başka kurumun alanıysa verilmez."""
    world, idps, sessions, svc = setup
    world.add_tenant("acme")
    world.realm_emails = {"ali@acme.com.tr": "acme", "dis@baska.com": "acme"}
    world.sso_domains = {"acme.com.tr": "acme", "baska.com": "baska"}
    await svc.begin_login("/", "1.2.3.4", email="ali@acme.com.tr")
    assert idps.for_realm("t-acme").idp_hint == "sso-acme"
    await svc.begin_login("/", "1.2.3.4", email="dis@baska.com")
    assert idps.for_realm("t-acme").idp_hint is None
