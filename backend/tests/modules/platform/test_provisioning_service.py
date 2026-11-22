import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.platform.contract import TenantStatus
from modules.platform.services.provisioning import ProvisioningService
from tests.contracts.core.fakes import notices
from tests.contracts.platform.fakes import FakeLock, FakeTeams, FakeTenantRealms
from tests.portal_api.fakes import FakeWorld

CAPACITY = {Limit.ACTIVE_TENANTS: 2}


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def parts():
    return FakeTenantRealms(), FakeTeams(), FakeLock()


@pytest.fixture
def svc(world, parts):
    realms, teams, lock = parts
    return ProvisioningService(world, world, realms, teams, lock, CAPACITY)


def _applicant(world, slug="kurum"):
    t = world.add_tenant(slug, status=TenantStatus.PENDING_APPROVAL, requested_by=f"kc-{slug}")
    world.add_user(t, f"kc-{slug}", role=Role.OWNER)
    return t


async def test_approve_provisions_everything(svc, world, parts):
    realms, teams, _ = parts
    t = _applicant(world)
    result = await svc.approve("kurum", "op")
    assert result.status is TenantStatus.ACTIVE
    assert realms.realms["kurum"] == t.id and world.team_ids[t.id] == "team-kurum"
    owner = next(iter(world.users[t.id].values()))
    # Onay e-postası etkinleşmeyle aynı transaction'da kuyrukta (H17); gönderimi bildirim işi yapar
    assert notices(world) == [("tenant_approved", str(t.id), str(owner.id))]
    assert [a[1] for a in world.audit] == ["tenant.approved", "tenant.default_roles_seeded", "tenant.activated"]
    assert world.audit[-1][3]["realm"] == "t-kurum"
    assert len(realms.roles["kurum"]) == 7 and realms.markers["kurum"]["hisar.default_roles"] == "1"   # RS


async def test_capacity_full_keeps_application_pending(svc, world):
    world.add_tenant("a"), world.add_tenant("b")      # 2 aktif = sınır
    t = _applicant(world)
    with pytest.raises(AppError) as exc:
        await svc.approve("kurum", "op")
    assert exc.value.code == "capacity_full"
    assert world.tenants[t.id].status is TenantStatus.PENDING_APPROVAL


async def test_failure_midway_then_resume_without_duplicates(svc, world, parts):
    realms, teams, _ = parts
    t = _applicant(world)
    teams.fail_next = True
    with pytest.raises(AppError):
        await svc.approve("kurum", "op")
    assert world.tenants[t.id].status is TenantStatus.PROVISIONING   # yarıda kaldı, işaretli
    assert len(realms.users) == 1                                     # sahip hesabı realm'de açıldı

    assert [a[1] for a in world.audit if a[1].startswith("tenant.")][-1] == "tenant.provisioning_failed"  # Z12
    result = await svc.resume("kurum", "op")
    assert result.status is TenantStatus.ACTIVE
    assert (len(realms.users), teams.create_calls) == (1, 1)          # kopya kaynak yok


async def test_approve_on_provisioning_also_resumes(svc, world, parts):
    _, teams, _ = parts
    _applicant(world)
    teams.fail_next = True
    with pytest.raises(AppError):
        await svc.approve("kurum", "op")
    assert (await svc.approve("kurum", "op")).status is TenantStatus.ACTIVE


async def test_lock_held_blocks_second_run(svc, world, parts):
    *_, lock = parts
    _applicant(world)
    lock.held = True
    with pytest.raises(AppError) as exc:
        await svc.approve("kurum", "op")
    assert exc.value.code == "provisioning_in_progress"


@pytest.mark.parametrize("status", [TenantStatus.ACTIVE, TenantStatus.REJECTED, TenantStatus.SUSPENDED])
async def test_approve_invalid_status(svc, world, status):
    world.add_tenant("kurum", status=status)
    with pytest.raises(AppError) as exc:
        await svc.approve("kurum", "op")
    assert exc.value.code == "invalid_tenant_status"


async def test_resume_requires_provisioning(svc, world):
    _applicant(world)
    with pytest.raises(AppError) as exc:
        await svc.resume("kurum", "op")
    assert exc.value.code == "invalid_tenant_status"


async def test_reject(svc, world):
    t = _applicant(world)
    await svc.reject("kurum", "op", "kapsam dışı")
    assert world.tenants[t.id].status is TenantStatus.REJECTED
    assert world.users[t.id] == {}           # başvuran yeniden başvurabilsin (ADR-015)
    assert world.tenants[t.id].slug.startswith("kurum~reddedildi~")   # kısa ad serbest (Z10)
    assert world.audit[-1][1:] == ("tenant.rejected", "kurum", {"by": "op", "reason": "kapsam dışı"})


async def test_unknown_slug(svc):
    with pytest.raises(AppError) as exc:
        await svc.approve("yok", "op")
    assert exc.value.code == "tenant_not_found"


async def test_suspend_blocks_keys_before_status_then_reactivate(svc, world, parts):
    _, teams, _ = parts
    t = _applicant(world)
    await svc.approve("kurum", "op")
    assert await svc.suspend("kurum", "op", "ödeme yok") == 2
    assert world.tenants[t.id].status is TenantStatus.SUSPENDED and "team-kurum" in teams.suspended
    assert world.audit[-1][1] == "tenant.suspended"
    await svc.reactivate("kurum", "op")
    assert world.tenants[t.id].status is TenantStatus.ACTIVE and teams.suspended == set()


async def test_suspend_failure_leaves_tenant_active_and_retryable(svc, world, parts):
    _, teams, _ = parts
    t = _applicant(world)
    await svc.approve("kurum", "op")

    async def broken(team_id):
        raise AppError("gateway_unavailable", 502, "x")
    teams.suspend_team, original = broken, teams.suspend_team
    with pytest.raises(AppError):
        await svc.suspend("kurum", "op", "x")
    assert world.tenants[t.id].status is TenantStatus.ACTIVE      # askıda görünüp çalışan anahtar yok
    teams.suspend_team = original
    await svc.suspend("kurum", "op", "x")
    assert world.tenants[t.id].status is TenantStatus.SUSPENDED


async def test_suspend_requires_active(svc, world):
    _applicant(world)
    with pytest.raises(AppError) as exc:
        await svc.suspend("kurum", "op", "x")
    assert exc.value.code == "invalid_tenant_status"


async def test_approval_applies_team_rate_limits(svc, world, parts):
    """Y12: onayda LiteLLM takımı kurumun etkin team_tpm / team_rpm kısıtlarıyla kurulur; sonradan eşitlenir."""
    _, teams, _ = parts
    t = _applicant(world)
    await svc.approve("kurum", "op")
    assert teams.rates[teams.teams[t.id]] == (200000, 300)
    assert await svc.sync_team_limits(t.id) is True


async def test_zero_capacity_means_unlimited(world, parts):
    """active_tenants = 0 → sınırsız (karar 2026-10-06); >0 tavan olarak kalır."""
    realms, teams, lock = parts
    svc = ProvisioningService(world, world, realms, teams, lock, {Limit.ACTIVE_TENANTS: 0})
    for i in range(5):
        _applicant(world, f"kurum-{i}")
        assert (await svc.approve(f"kurum-{i}", "op")).status is TenantStatus.ACTIVE


async def test_realm_creates_owner_and_moves_subject(svc, world, parts):
    realms, _, _ = parts
    t = _applicant(world)
    assert (await svc.approve("kurum", "op")).status is TenantStatus.ACTIVE
    subject, roles = realms.users[("kurum", next(iter(world.users[t.id].values())).email)]
    assert realms.realms["kurum"] == t.id and roles == ("rol:owner",)
    assert list(world.users[t.id]) == [subject]                 # kimlik kurum realm'indeki hesaba taşındı
    assert realms.emails == [("kurum", subject)]


async def test_resume_resends_setup_email_until_password_set(world, parts):
    _, teams, lock = parts
    realms = FakeTenantRealms(fail_after_user=True)
    svc = ProvisioningService(world, world, realms, teams, lock, CAPACITY)
    _applicant(world)
    with pytest.raises(AppError):
        await svc.approve("kurum", "op")                         # hesap açıldı, e-posta gönderilemedi
    assert (await svc.resume("kurum", "op")).status is TenantStatus.ACTIVE
    assert len(realms.emails) == 1 and len(realms.users) == 1  # aynı hesap; parolasız olduğu için e-posta yeniden
