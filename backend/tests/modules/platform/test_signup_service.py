import contextlib

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.platform.contract import TenantStatus
from modules.platform.domain.session import SessionData
from modules.platform.services.notification import NoticeUndeliveredError
from modules.platform.services.signup import SignupService
from tests.contracts.core.fakes import deliver_notices, notices
from tests.contracts.platform.fakes import FakeNotifier, FakeRateLimiter
from tests.contracts.world import FakeWorld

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
    await svc.submit(_session(), "Kurum", "kurum", "ip")
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(), "Kurum 2", "kurum2", "ip")
    assert exc.value.code == "signup_pending"


async def test_rejected_user_may_reapply(svc, world):
    first = await svc.submit(_session(), "Kurum", "kurum", "ip")
    world.tenants[first.tenant_id] = world.tenants[first.tenant_id].__class__(
        first.tenant_id, "K", "kurum", TenantStatus.REJECTED)
    world.users[first.tenant_id].clear()     # ret, başvuranın üyeliğini kaldırır (ADR-015)
    second = await svc.submit(_session(), "Kurum", "kurum-yeni", "ip")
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
        with contextlib.suppress(AppError):
            await svc.submit(_session(f"kc-{i}"), "Kurum", f"kurum{i}", "5.5.5.5")
    with pytest.raises(AppError) as exc:
        await svc.submit(_session("kc-son"), "K", "kurum-son", "5.5.5.5")
    assert exc.value.code == "rate_limited"


async def test_status(svc):
    with pytest.raises(AppError) as exc:
        await svc.status(_session())
    assert exc.value.code == "not_found"
    await svc.submit(_session(), "Kurum", "kurum", "ip")
    assert (await svc.status(_session())).status is TenantStatus.PENDING_APPROVAL


@pytest.mark.parametrize("slug", ["admin", "api", "hisar", "hisar-destek", "www"])
async def test_reserved_slugs_rejected_as_taken(svc, world, slug):
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(), "Kurum", slug, "ip")
    assert exc.value.code == "slug_taken" and world.tenants == {}


@pytest.mark.parametrize("name", ["Ku\u200brum", "A", "\x00Kurum", "Kurum\u202e"])
async def test_company_name_control_chars_rejected(svc, name):
    with pytest.raises(AppError) as exc:
        await svc.submit(_session(), name, "kurum", "ip")
    assert exc.value.code == "validation_error"


async def test_line_breaks_cannot_reach_email_headers(svc, world):
    """CR/LF boşluğa indirgenir: onay e-postasının konu başlığı bozulamaz (Z10)."""
    entry = await svc.submit(_session(), "Kurum\r\nBcc: x@y", "kurum", "ip")
    assert world.tenants[entry.tenant_id].name == "Kurum Bcc: x@y"


async def test_company_name_normalized(svc, world):
    entry = await svc.submit(_session(), "  Ｋｕｒｕｍ   AŞ ", "kurum", "ip")
    assert world.tenants[entry.tenant_id].name == "Kurum AŞ"


async def test_operator_is_notified_with_domain_only_and_audited(world):
    """Bildirim işi başvuruyla aynı transaction'da (H17); işçi gönderince tenant.signup_notified."""
    svc = SignupService(world, world, FakeRateLimiter(), LIMITS, "ops@hisar.test")
    entry = await svc.submit(_session(), "Kurum AŞ", "kurum", "ip")
    assert notices(world) == [("signup_received", str(entry.tenant_id), "")]
    notifier = FakeNotifier()
    assert await deliver_notices(world, notifier, "ops@hisar.test") == [True]
    assert notifier.signups == [("ops@hisar.test", "Kurum AŞ", "kurum", "kurum.test")]   # tam adres yok
    assert [a[1] for a in world.audit if a[0] == entry.tenant_id][-1] == "tenant.signup_notified"


async def test_mail_failure_or_missing_address_does_not_lose_the_application(world):
    svc = SignupService(world, world, FakeRateLimiter(), LIMITS, "ops@hisar.test")
    entry = await svc.submit(_session("kc-a"), "A AŞ", "kurum-a", "ip")
    with pytest.raises(NoticeUndeliveredError):                  # iş akışı yeniden dener; başvuru kayıtlı kalır
        await deliver_notices(world, FakeNotifier(broken=True), "ops@hisar.test")
    assert entry.status is TenantStatus.PENDING_APPROVAL
    assert "tenant.signup_notified" not in [a[1] for a in world.audit if a[0] == entry.tenant_id]
    world.jobs.clear()
    silent = SignupService(world, world, FakeRateLimiter(), LIMITS, "")
    assert (await silent.submit(_session("kc-b"), "B AŞ", "kurum-b", "ip")).status is TenantStatus.PENDING_APPROVAL
    assert notices(world) == []                              # operatör adresi yoksa iş de yok
