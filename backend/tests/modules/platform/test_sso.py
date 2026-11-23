"""Kurum SSO'su (ADR-034): sihirbaz kuralları, DNS kanıtı, operatör onayı, girişte kuruma bağlama."""

import json
import re

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit as _Limit
from modules.platform.adapters.system_txt_resolver import SystemTxtResolver
from modules.platform.domain.login import IdentityClaims
from modules.platform.domain.sso import (
    SsoStatus,
    clean_domain,
    clean_draft,
    dns_record,
    domain_proven,
    idp_alias,
    slug_of_alias,
    status_label,
)
from modules.platform.services.login import LoginService, SingleRealm
from modules.platform.services.login_policies import TenantMembership
from modules.platform.services.ops_sso import OpsSsoService
from modules.platform.services.sso import SsoService
from tests.contracts.connections.fakes import FakeResolver
from tests.contracts.platform.fakes import (
    FakeIdP,
    FakeLoginStateStore,
    FakeRateLimiter,
    FakeSessionStore,
    FakeSsoIdentity,
    FakeTeams,
    FakeTxt,
)
from tests.contracts.world import PLATFORM_LIMITS, FakeWorld
from tests.portal_api.api.test_ops_api import FakeOpsDirectory

OIDC = {"protocol": "oidc", "provider": "entra",
        "metadata_url": "https://login.microsoftonline.com/abc/v2.0/.well-known/openid-configuration",
        "client_id": "app-1", "client_secret": "s3cret", "domain": "acme.com.tr", "email_claim": None,
        "group_claim": None}


# --- saf kurallar ---------------------------------------------------------------------------------------------

def test_domain_rules():
    assert clean_domain(" @ACME.com.tr. ") == "acme.com.tr"
    for bad in ("gmail.com", "localhost", "acme", "-x.com", "a b.com"):
        with pytest.raises(AppError):
            clean_domain(bad)


def test_draft_requires_oidc_client_and_public_https_metadata():
    d = clean_draft(**OIDC, had_secret=False)
    assert (d.client_id, d.client_secret, d.email_claim, d.group_claim) == ("app-1", "s3cret", "email", "groups")
    with pytest.raises(AppError, match="validation_error"):
        clean_draft(**{**OIDC, "client_secret": ""}, had_secret=False)
    assert clean_draft(**{**OIDC, "client_secret": ""}, had_secret=True).client_secret is None   # var olan korunur
    for url in ("http://login.example.com/m", "https://10.0.0.5/m", "https://keycloak/realms/x", "https://a.local/m"):
        with pytest.raises(AppError) as e:
            clean_draft(**{**OIDC, "metadata_url": url}, had_secret=False)
        assert e.value.code in ("sso_url_not_public", "validation_error")
    entra = "https://login.microsoftonline.com/t/federationmetadata/2007-06/federationmetadata.xml?appid=a1"
    assert clean_draft(**{**OIDC, "protocol": "saml", "metadata_url": entra}, had_secret=False).metadata_url == entra
    saml = clean_draft(**{**OIDC, "protocol": "saml", "provider": "adfs"}, had_secret=True)
    assert saml.client_id is None and saml.client_secret is None and saml.group_claim.endswith("/Group")
    dev = clean_draft(**{**OIDC, "metadata_url": "http://keycloak:8080/realms/t/.well-known/openid-configuration"},
                      had_secret=False, dev_hosts=frozenset({"keycloak"}))
    assert dev.metadata_url.startswith("http://keycloak")


def test_alias_and_dns_record():
    assert slug_of_alias(idp_alias("acme")) == "acme" and slug_of_alias("google") is None
    name, value = dns_record("acme.com.tr", "tok")
    assert name == "_hisar-sso.acme.com.tr" and domain_proven(["v=spf1", value], "tok")
    assert not domain_proven(["hisar-sso=baska"], "tok")
    assert status_label(None) == "none"


class _Record:
    def __init__(self, *strings: bytes) -> None:
        self.strings = strings


class _Resolver:
    """dnspython çözücüsünün yerine: ada göre kayıtlar ya da hata."""

    def __init__(self, answers: dict) -> None:
        self.answers, self.lifetime = answers, None

    async def resolve(self, name, rdtype):
        assert rdtype == "TXT"
        found = self.answers[name]
        if isinstance(found, Exception):
            raise found
        return found


async def test_dns_txt_joins_long_records_and_hides_errors():
    import dns.exception
    import dns.resolver
    long = b"hisar-sso=" + b"x" * 300                     # 255 baytı aşan kayıt birden çok dizeden birleşir
    resolver = SystemTxtResolver(_Resolver({
        "_hisar-sso.acme.com.tr": [_Record(b"v=spf1"), _Record(long[:255], long[255:])],
        "yok.com": dns.resolver.NXDOMAIN(), "yavas.com": dns.exception.Timeout()}))
    assert await resolver.txt("_hisar-sso.acme.com.tr") == ["v=spf1", long.decode()]
    assert await resolver.txt("yok.com") == [] and await resolver.txt("yavas.com") == []


# --- sihirbaz + onay -------------------------------------------------------------------------------------------

def _principal(tenant, subject, role):
    return Principal(tenant_id=tenant.id, actor=Actor.USER, subject=subject, role=role, groups=())


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def txt():
    return FakeTxt()


@pytest.fixture
def svc(world, txt):
    return SsoService(world, txt, FakeResolver(), keycloak_public_url="https://giris.hisar.test/", realm="hisar")


@pytest.fixture
def kc():
    return FakeSsoIdentity()


@pytest.fixture
def ops(world, kc):
    return OpsSsoService(FakeOpsDirectory(world, FakeTeams()), world, kc, FakeResolver())


async def _submitted(world, svc, txt, slug="acme"):
    tenant = world.add_tenant(slug)
    world.add_user(tenant, "sahip", role=Role.OWNER)
    owner = _principal(tenant, "sahip", Role.OWNER)
    view = await svc.save(owner, **OIDC)
    txt.records[view.dns_name] = [view.dns_value]
    await svc.verify_domain(owner)
    await svc.submit(owner)
    return tenant, owner


async def test_wizard_shows_our_side_and_requires_dns_proof(world, svc, txt):
    tenant = world.add_tenant("acme")
    owner, admin = _principal(tenant, "sahip", Role.OWNER), _principal(tenant, "yon", Role.ADMIN)
    view = await svc.view(admin)
    assert view.config is None
    assert view.sp.redirect_uri == "https://giris.hisar.test/realms/hisar/broker/sso-acme/endpoint"
    assert view.sp.saml_metadata_url.endswith("/sso-acme/endpoint/descriptor")
    with pytest.raises(AppError):
        await svc.save(admin, **OIDC)                                       # yalnızca sahip kurar
    await svc.save(owner, **OIDC)
    with pytest.raises(AppError, match="sso_dns_not_found"):
        await svc.verify_domain(owner)
    with pytest.raises(AppError) as e:
        await svc.submit(owner)
    assert e.value.code == "sso_domain_unverified"
    view = await svc.view(owner)
    txt.records[view.dns_name] = [view.dns_value]
    assert (await svc.verify_domain(owner)).config.domain_verified
    assert (await svc.submit(owner)).config.status is SsoStatus.SUBMITTED
    # alan adı değişince kanıt sıfırlanır, istek taslağa döner
    changed = await svc.save(owner, **{**OIDC, "domain": "acme.com", "client_secret": None})
    assert not changed.config.domain_verified and changed.config.status is SsoStatus.DRAFT
    assert changed.config.has_secret                                        # sır korunur


async def test_domain_is_unique_across_tenants(world, svc, txt):
    await _submitted(world, svc, txt)
    other = world.add_tenant("baska")
    with pytest.raises(AppError) as e:
        await svc.save(_principal(other, "o", Role.OWNER), **OIDC)
    assert e.value.code == "sso_domain_taken"


async def test_private_metadata_address_is_refused(world, txt):
    resolver = FakeResolver()
    resolver.answers["login.microsoftonline.com"] = ["10.1.2.3"]
    svc = SsoService(world, txt, resolver, keycloak_public_url="https://k", realm="hisar")
    tenant = world.add_tenant("acme")
    with pytest.raises(AppError) as e:
        await svc.save(_principal(tenant, "s", Role.OWNER), **OIDC)
    assert e.value.code == "sso_url_not_public"


async def test_operator_approval_applies_to_keycloak_and_drops_secret(world, svc, txt, ops, kc):
    tenant, owner = await _submitted(world, svc, txt)
    assert [r.tenant_slug for r in await ops.queue()] == ["acme"]
    await ops.approve("acme", "ops:nobetci@hisar.test", None)
    slug, rep, mappers = kc.idps["sso-acme"]
    assert slug == "acme"                                                   # kurumun realm'ine (YT1)
    assert rep["config"]["clientSecret"] == "s3cret" and "kc.org.domain" not in rep["config"]
    assert rep["trustEmail"] and rep["config"]["pkceEnabled"] == "true"
    assert [m["config"]["user.attribute"] for m in mappers] == ["email"]      # gruplar grup başına (YT2 K7)
    assert rep["config"]["hisar.groupClaim"] == "groups"                    # onaylı grup talebi Keycloak'ta
    cfg = (await svc.view(owner)).config
    assert cfg.live and cfg.status is SsoStatus.APPROVED and not cfg.has_secret
    assert world.sso[tenant.id][1] is None                                  # sır veritabanında kalmaz
    with pytest.raises(AppError):
        await ops.approve("acme", "ops:x", None)                            # bekleyen istek yok
    with pytest.raises(AppError):
        await svc.withdraw(owner)                                           # canlı bağlantı kurumdan silinmez
    await ops.remove("acme", "ops:x", "Kurum sözleşmesi bitti")
    assert "sso-acme" not in kc.idps and not (await svc.view(owner)).config.live


async def test_reject_keeps_nothing_secret_and_requires_reason(world, svc, txt, ops, kc):
    tenant, owner = await _submitted(world, svc, txt)
    with pytest.raises(AppError):
        await ops.reject("acme", "ops:x", "")
    await ops.reject("acme", "ops:x", "Meta veri adresi kuruma ait görünmüyor")
    cfg = (await svc.view(owner)).config
    assert cfg.status is SsoStatus.REJECTED and not cfg.has_secret and not kc.idps


async def test_unreadable_metadata_leaves_request_pending(world, svc, txt, ops, kc):
    await _submitted(world, svc, txt)
    kc.fail_import = True
    with pytest.raises(AppError):
        await ops.approve("acme", "ops:x", None)
    assert [r.status for r in await ops.queue()] == ["submitted"]


# --- giriş -----------------------------------------------------------------------------------------------------

def _sso_claims(tenant, subject, email, alias="sso-acme", groups=()):
    """Kurumun sağlayıcısıyla kurum realm'inden giriş (YT1): realm'in kurum iddiası ve varsayılan üye izinleri;
    `groups` kurum realm'inin grupları (SSO eşlemesini Keycloak'ın IdP eşleyicisi belirteçten önce uygular, YT2 K7)."""
    return IdentityClaims(subject, email, True, idp_session_id=f"sid-{subject}",
                          id_token=f"idtok-{subject}", idp_alias=alias, groups=tuple(groups),
                          realm=f"t-{tenant.slug}", tenant_id=str(tenant.id), permissions=("conversations.chat.use",))


async def _login(world, who):
    idp, sessions = FakeIdP(), FakeSessionStore()
    auth = LoginService(SingleRealm(idp), sessions, FakeLoginStateStore(), FakeRateLimiter(), PLATFORM_LIMITS[_Limit.LOGIN_PER_MINUTE_PER_IP],
                        TenantMembership(world, world))
    await auth.begin_login("/", register=False, client_ip="1.1.1.1")
    login, _ = idp.authorized[-1]
    sid, _ = await auth.complete_login(idp.issue(who, login.nonce), login.oidc_state, login.oidc_state, "1.1.1.1")
    return sessions.data[sid].tenant_id


@pytest.fixture
async def live(world, svc, txt, ops):
    tenant, owner = await _submitted(world, svc, txt)
    await ops.approve("acme", "ops:x", None)
    return tenant, owner


async def test_first_sso_login_joins_as_member_with_realm_groups(world, live):
    tenant, _ = live
    assert await _login(world, _sso_claims(tenant, "kc-ayse", "ayse@acme.com.tr", groups=["finans"])) == tenant.id
    user = world.users[tenant.id]["kc-ayse"]
    assert user.role is Role.MEMBER and user.groups == ("finans",)
    # sonraki girişte gruplar belirteçten (Keycloak'ın eşleyicisi sağlayıcıya göre günceller)
    await _login(world, _sso_claims(tenant, "kc-ayse", "ayse@acme.com.tr", groups=[]))
    assert world.users[tenant.id]["kc-ayse"].groups == ()
    assert any(a == "user.sso_joined" for _, a, _, _ in world.audit)


async def test_sso_login_refused_outside_domain_or_when_disabled(world, live):
    tenant, owner = live
    assert await _login(world, _sso_claims(tenant, "kc-x", "x@baska.com")) is None          # alan dışı e-posta
    assert "kc-x" not in world.users[tenant.id]
    assert await _login(world, _sso_claims(tenant, "kc-y", "y@acme.com.tr", alias="sso-yok")) is None   # bilinmeyen kurum
    svc = SsoService(world, FakeTxt(), FakeResolver(), keycloak_public_url="https://k", realm="hisar")
    await svc.set_enabled(owner, enabled=False)
    assert await _login(world, _sso_claims(tenant, "kc-z", "z@acme.com.tr")) is None


async def test_member_of_other_tenant_is_not_moved_by_sso(world, live):
    tenant, _ = live
    other = world.add_tenant("baska")
    world.add_user(other, "kc-iki")
    assert await _login(world, _sso_claims(tenant, "kc-iki", "iki@acme.com.tr")) is None
    assert "kc-iki" in world.users[other.id]


async def test_sso_join_respects_user_limit(world, live):
    tenant, _ = live
    world.users_per_tenant = len(world.users[tenant.id])
    assert await _login(world, _sso_claims(tenant, "kc-fazla", "fazla@acme.com.tr")) is None


def test_group_mappers_round_trip_and_value_rules():
    """YT2 K7: Keycloak eşleyici biçimi (değer başına bir eşleyici, VEYA) ve geri okuma; e-posta eşleyicisi grup değil.
    YT3 K5: değer listesi grup talebinde tek koşullu kurallardır (saklanan biçim aynı)."""
    from modules.platform.domain.sso import Protocol
    from modules.platform.domain.sso_groups import (
        SsoLink,
        clean_group_values,
        group_mappers,
        group_rules,
        sso_link,
        value_rules,
    )
    rules = {"finans": value_rules("groups", ("Finans", "Ğ-grubu")), "ik": value_rules("groups", ("HR",))}
    for proto in Protocol:
        mappers = group_mappers("sso-acme", SsoLink(proto, "groups"), rules)
        assert len(mappers) == 3 and len({m["name"] for m in mappers}) == 3
        assert group_rules(mappers + [{"identityProviderMapper": "oidc-user-attribute-idp-mapper",
                                       "config": {"user.attribute": "email"}}]) == rules
    assert clean_group_values([" b ", "a", "a", ""], 20) == ("a", "b")
    with pytest.raises(AppError):
        clean_group_values([f"g{i}" for i in range(4)], 3)              # sınır group_sso_values_max'tan
    with pytest.raises(AppError):
        clean_group_values(["x" * 201], 20)
    assert sso_link({"providerId": "saml", "config": {"hisar.groupClaim": "G"}}) == SsoLink(Protocol.SAML, "G")
    assert sso_link({"providerId": "oidc", "config": {}}) is None and sso_link({"providerId": "google"}) is None


def test_attribute_rules_wildcards_and_yt2_mapper_shape():
    """YT3 K5: kural = eşleyici (koşullar VE), joker → Java düzenli ifadesi (tam eşleşme, kaçışlı) ve geri; YT2'nin
    saklanmış eşleyicisi (tek çift, regex kapalı) kural olarak okunur; sınırlar ve grup talebi değişince yeniden bağlama."""
    from modules.platform.domain.sso import Protocol
    from modules.platform.domain.sso_groups import (
        SsoCondition,
        SsoLink,
        clean_rules,
        group_mappers,
        group_rules,
        is_value_rule,
        relink,
    )
    yt2 = {"name": "grup:finans:0", "identityProviderMapper": "oidc-advanced-group-idp-mapper",
           "config": {"syncMode": "INHERIT", "group": "/finans", "are.claim.values.regex": "false",
                      "claims": '[{"key": "groups", "value": "a.b*"}]'}}
    assert group_rules([yt2]) == {"finans": ((SsoCondition("groups", "a.b*"),),)}       # regex kapalı: düz değer
    tricky = (SsoCondition("mail", "*@kurum.com.tr"), SsoCondition("title", "Müdür (Satış) [İst]"))
    for proto in Protocol:
        (m,) = group_mappers("sso-acme", SsoLink(proto, "groups"), {"satis/mudur": (tricky,)})
        key = "claims" if proto is Protocol.OIDC else "attributes"
        pairs = json.loads(m["config"][key])
        assert pairs[0]["value"] == r".*@kurum\.com\.tr"
        assert re.fullmatch(pairs[0]["value"], "ayse@kurum.com.tr") and not re.fullmatch(pairs[0]["value"], "a@kurumXcom.tr")
        assert re.fullmatch(pairs[1]["value"], "Müdür (Satış) [İst]")
        assert group_rules([m]) == {"satis/mudur": (tricky,)}
    raw = [[(" department ", "Satış"), ("department", "Satış")], [("groups", "x")], [("groups", "x")]]
    cleaned = clean_rules(raw, 20, 5)
    assert cleaned == ((SsoCondition("department", "Satış"),), (SsoCondition("groups", "x"),))
    assert [is_value_rule(r, "groups") for r in cleaned] == [False, True]
    for bad, limits in (([[]], (20, 5)), ([[("a", "1"), ("b", "2")]], (20, 1)), ([[("a", "1")], [("b", "2")]], (1, 5)),
                        ([[("a", "x" * 201)]], (20, 5)), ([[("", "x")]], (20, 5))):
        with pytest.raises(AppError):
            clean_rules(bad, *limits)
    assert relink(cleaned, "groups", "G") == ((SsoCondition("department", "Satış"),), (SsoCondition("G", "x"),))
