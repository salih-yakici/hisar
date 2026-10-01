import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from portal_api.domain.session import SessionData
from portal_api.domain.tenant import TenantStatus
from portal_api.services.signup_service import SignupService

from ..fakes import FakeRateLimiter, FakeWorld

LIMITS = {Limit.SIGNUP_PER_HOUR_PER_IP: 3}


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def svc(world):
    return SignupService(world, world, FakeRateLimiter(), LIMITS)


def _session(sub="kc-yeni", verified=True, tenant_id=None):
    return SessionData(sub, f"{sub}@kurum.test", verified, tenant_id)


async def test_submit_creates_pending_tenant_with_owner_and_audit(svc, world):
    entry = await svc.submit(_session(), "Kurum AŞ", "kurum", "ip")
    assert entry.status is TenantStatus.PENDING_APPROVAL and entry.slug == "kurum"
    assert world.users[entry.tenant_id]["kc-yeni"].role is Role.OWNER
    assert world.audit[-1][1] == "tenant.signup_requested"


async def test_unverified_email_rejected(svc, world):
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(verified=False), "K", "kurum", "ip")
    assert exc.value.code == "email_not_verified" and world.tenants == {}


async def test_member_cannot_apply(svc, world):
    acme = world.add_tenant("acme")
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(tenant_id=acme.id), "K", "kurum", "ip")
    assert exc.value.code == "already_member"


async def test_one_open_application_per_user(svc):
    await svc.submit(_session(), "K", "kurum", "ip")
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(), "K2", "kurum2", "ip")
    assert exc.value.code == "signup_pending"


async def test_rejected_user_may_reapply(svc, world):
    first = await svc.submit(_session(), "K", "kurum", "ip")
    world.tenants[first.tenant_id] = world.tenants[first.tenant_id].__class__(
        first.tenant_id, "K", "kurum", TenantStatus.REJECTED)
    world.users[first.tenant_id].clear()     # ret, başvuranın üyeliğini kaldırır (ADR-015)
    second = await svc.submit(_session(), "K", "kurum-yeni", "ip")
    assert second.tenant_id != first.tenant_id


async def test_approved_but_stale_session_told_to_relogin(svc, world):
    t = world.add_tenant("kurum", requested_by="kc-yeni")
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(), "K", "baska", "ip")
    assert exc.value.code == "already_member" and t.id in world.tenants


async def test_slug_taken_leaves_nothing_behind(svc, world):
    world.add_tenant("acme")
    before = (dict(world.tenants), list(world.audit))
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(), "Acme Kopya", "acme", "ip")
    assert exc.value.code == "slug_taken"
    assert (world.tenants, world.audit) == before


async def test_rate_limited_per_ip(svc):
    for i in range(LIMITS[Limit.SIGNUP_PER_HOUR_PER_IP]):
        try:
            await svc.submit(_session(f"kc-{i}"), "K", f"kurum{i}", "5.5.5.5")
        except AppError:
            pass
    with pytest.raises(AppError) as exc:
        await svc.submit(_session("kc-son"), "K", "kurum-son", "5.5.5.5")
    assert exc.value.code == "rate_limited"


async def test_status(svc):
    with pytest.raises(AppError) as exc:
        await svc.status(_session())
    assert exc.value.code == "not_found"
    await svc.submit(_session(), "K", "kurum", "ip")
    assert (await svc.status(_session())).status is TenantStatus.PENDING_APPROVAL
