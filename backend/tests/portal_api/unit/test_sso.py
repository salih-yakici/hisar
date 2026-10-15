"""Kurum SSO'su (ADR-034): sihirbaz kuralları, DNS kanıtı, operatör onayı, girişte kuruma bağlama."""
import struct

import pytest

from apps.portal_api.adapters.dns_txt import build_query, parse_response
from apps.portal_api.domain.login import IdentityClaims
from apps.portal_api.domain.sso import (
    SsoStatus,
    clean_domain,
    clean_draft,
    clean_group_map,
    dns_record,
    domain_proven,
    idp_alias,
    mapped_groups,
    slug_of_alias,
    status_label,
)
from apps.portal_api.services.auth_service import AuthService
from apps.portal_api.services.ops_sso_service import OpsSsoService
from apps.portal_api.services.sso_service import SsoService
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role

from ..api.test_ops_api import FakeOpsDirectory
from ..fakes import (
    PLATFORM_LIMITS,
    FakeIdP,
    FakeLoginStateStore,
    FakeRateLimiter,
    FakeResolver,
    FakeSessionStore,
    FakeSsoIdentity,
    FakeTeams,
    FakeTxt,
    FakeWorld,
)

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


def test_group_mapping_and_alias():
    m = clean_group_map({" Finans-Ekibi ": "finans", "HR": "ik"})
    assert m == {"Finans-Ekibi": "finans", "HR": "ik"}
    with pytest.raises(AppError):
        clean_group_map({"x": "Büyük Harf"})
    assert mapped_groups(("HR", "Finans-Ekibi", "bilinmeyen"), m) == ("finans", "ik")
    assert slug_of_alias(idp_alias("acme")) == "acme" and slug_of_alias("google") is None
    name, value = dns_record("acme.com.tr", "tok")
    assert name == "_hisar-sso.acme.com.tr" and domain_proven(["v=spf1", value], "tok")
    assert not domain_proven(["hisar-sso=baska"], "tok")
    assert status_label(None) == "none"


def _txt_response(qid: int, name: str, values: list[bytes], rcode: int = 0) -> bytes:
    q = build_query(name, qid)[12:]
    answers = b""
    for v in values:
        chunks = b"".join(bytes([len(v[i:i + 255])]) + v[i:i + 255] for i in range(0, len(v), 255))
        answers += b"\xc0\x0c" + struct.pack(">HHIH", 16, 1, 60, len(chunks)) + chunks
    return struct.pack(">HHHHHH", qid, 0x8180 | rcode, 1, len(values), 0, 0) + q + answers


def test_dns_txt_parsing_handles_long_records_and_errors():
    long = b"hisar-sso=" + b"x" * 300                     # 255 baytı aşan kayıt birden çok dizeden birleşir
    values, truncated = parse_response(_txt_response(7, "_hisar-sso.acme.com.tr", [b"v=spf1", long]), 7)
    assert values == ["v=spf1", long.decode()] and not truncated
    assert parse_response(_txt_response(7, "a.com", [], rcode=3), 7) == ([], False)       # NXDOMAIN
    with pytest.raises(ValueError):
        parse_response(_txt_response(8, "a.com", [b"x"]), 7)                              # başka sorgunun yanıtı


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
    org, rep, mappers, domain = kc.idps["sso-acme"]
    assert (org, domain) == ("acme", "acme.com.tr")
    assert rep["config"]["clientSecret"] == "s3cret" and rep["config"]["kc.org.domain"] == "acme.com.tr"
    assert rep["trustEmail"] and rep["config"]["pkceEnabled"] == "true"
    assert {m["config"]["user.attribute"] for m in mappers} == {"email", "idp_groups"}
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

def _sso_claims(subject, email, alias="sso-acme", groups=()):
    return IdentityClaims(subject, email, True, ("acme",), idp_session_id=f"sid-{subject}",
                          id_token=f"idtok-{subject}", idp_alias=alias, idp_groups=tuple(groups))


async def _login(world, who):
    idp, sessions = FakeIdP(), FakeSessionStore()
    auth = AuthService(idp, sessions, FakeLoginStateStore(), world, world, FakeRateLimiter(), PLATFORM_LIMITS)
    await auth.begin_login("/", register=False, client_ip="1.1.1.1")
    login, _ = idp.authorized[-1]
    sid, _ = await auth.complete_login(idp.issue(who, login.nonce), login.state, login.state, "1.1.1.1")
    return sessions.data[sid].tenant_id


@pytest.fixture
async def live(world, svc, txt, ops):
    tenant, owner = await _submitted(world, svc, txt)
    await ops.approve("acme", "ops:x", None)
    await svc.set_groups(owner, {"Finans": "finans"})
    return tenant, owner


async def test_first_sso_login_joins_as_member_with_mapped_groups(world, live):
    tenant, _ = live
    assert await _login(world, _sso_claims("kc-ayse", "ayse@acme.com.tr", groups=["Finans", "Diger"])) == tenant.id
    user = world.users[tenant.id]["kc-ayse"]
    assert user.role is Role.MEMBER and user.groups == ("finans",)
    # sonraki girişte gruplar sağlayıcıdan güncellenir
    await _login(world, _sso_claims("kc-ayse", "ayse@acme.com.tr", groups=[]))
    assert world.users[tenant.id]["kc-ayse"].groups == ()
    assert any(a == "user.sso_joined" for _, a, _, _ in world.audit)


async def test_sso_login_refused_outside_domain_or_when_disabled(world, live):
    tenant, owner = live
    assert await _login(world, _sso_claims("kc-x", "x@baska.com")) is None          # alan dışı e-posta
    assert "kc-x" not in world.users[tenant.id]
    assert await _login(world, _sso_claims("kc-y", "y@acme.com.tr", alias="sso-yok")) is None   # bilinmeyen kurum
    svc = SsoService(world, FakeTxt(), FakeResolver(), keycloak_public_url="https://k", realm="hisar")
    await svc.set_enabled(owner, False)
    assert await _login(world, _sso_claims("kc-z", "z@acme.com.tr")) is None


async def test_member_of_other_tenant_is_not_moved_by_sso(world, live):
    other = world.add_tenant("baska")
    world.add_user(other, "kc-iki")
    assert await _login(world, _sso_claims("kc-iki", "iki@acme.com.tr")) is None
    assert "kc-iki" in world.users[other.id]


async def test_sso_join_respects_user_limit(world, live):
    tenant, _ = live
    world.users_per_tenant = len(world.users[tenant.id])
    assert await _login(world, _sso_claims("kc-fazla", "fazla@acme.com.tr")) is None
