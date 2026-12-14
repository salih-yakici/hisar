import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.platform.services.api_keys import ApiKeysService
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeRateLimiter
from tests.contracts.world import FakeWorld


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def gateway():
    return FakeApiKeyGateway()


@pytest.fixture
def limiter():
    return FakeRateLimiter()


@pytest.fixture
def svc(world, gateway, limiter):
    return ApiKeysService(world, gateway, limiter)


def _tenant(world, slug):
    t = world.add_tenant(slug)
    world.team_ids[t.id] = f"team-{slug}"
    return t


def _admin(t, role=Role.ADMIN):
    return Principal(t.id, Actor.USER, f"kc-{t.slug}", role)


@pytest.fixture
def acme(world):
    return _tenant(world, "acme")


async def test_create_returns_secret_once_and_audits(svc, world, gateway, acme):
    c = await svc.create(_admin(acme), "prod", 50.0, 30, None)
    assert c.secret.startswith("sk-") and not c.replayed and c.key.team_id == "team-acme"
    assert world.audit[-1][1] == "api_key.created"
    assert world.audit_users[len(world.audit) - 1] is None          # kurumda üye kaydı olmayan yapan: user_id yok
    me = world.add_user(acme, "kc-acme", role=Role.ADMIN)
    await svc.create(_admin(acme), "test", 50.0, 30, None)
    assert world.audit_users[len(world.audit) - 1] == me.id         # Y11: yapanın user_id'si
    assert [k.name for k in await svc.list(_admin(acme, Role.MEMBER))] == ["prod", "test"]


async def test_member_cannot_create_or_delete(svc, acme):
    for call in (svc.create(_admin(acme, Role.MEMBER), "x", None, None, None),
                 svc.delete(_admin(acme, Role.MEMBER), "id")):
        with pytest.raises(AppError) as exc:
            await call
        assert exc.value.code == "forbidden"


async def test_idempotent_replay_returns_no_secret_and_no_second_key(svc, world, gateway, acme):
    first = await svc.create(_admin(acme), "prod", None, None, "idem-anahtari-1")
    again = await svc.create(_admin(acme), "prod", None, None, "idem-anahtari-1")
    assert gateway.create_calls == 1
    assert again.replayed and again.secret is None and again.key.id == first.key.id
    stored = world.idempotency[(acme.id, "api_keys.create", "idem-anahtari-1")][1]
    assert first.secret not in str(stored)            # sır saklanmaz


async def test_idempotency_key_reused_with_different_body(svc, acme):
    await svc.create(_admin(acme), "prod", None, None, "idem-anahtari-2")
    with pytest.raises(AppError) as exc:
        await svc.create(_admin(acme), "test", None, None, "idem-anahtari-2")
    assert exc.value.code == "idempotency_key_reused"


async def test_failed_create_releases_reservation(svc, world, gateway, acme):
    gateway.fail_next = True
    with pytest.raises(AppError):
        await svc.create(_admin(acme), "prod", None, None, "idem-anahtari-3")
    assert (acme.id, "api_keys.create", "idem-anahtari-3") not in world.idempotency
    assert (await svc.create(_admin(acme), "prod", None, None, "idem-anahtari-3")).secret   # yeniden denenebilir


async def test_same_name_in_other_tenant_is_fine(svc, world, acme):
    globex = _tenant(world, "globex")
    await svc.create(_admin(acme), "prod", None, None, None)
    await svc.create(_admin(globex), "prod", None, None, None)       # LiteLLM'de "<slug>/<ad>"
    with pytest.raises(AppError) as exc:
        await svc.create(_admin(acme), "prod", None, None, None)
    assert exc.value.code == "key_name_taken"


async def test_daily_limit(svc, limiter, acme):
    for i in range(10):                                               # key_create_per_day varsayılanı
        await svc.create(_admin(acme), f"k{i}", None, None, None)
    with pytest.raises(AppError) as exc:
        await svc.create(_admin(acme), "fazla", None, None, None)
    assert exc.value.code == "key_create_limit" and exc.value.details == [{"field": "limit", "issue": "10"}]
    # Sınıra takılan deneme sayacı artırmaz (yalnızca oluşturulan anahtar sayılır)
    assert limiter.counts[f"key-create:{acme.id}"] == 10


async def test_delete_other_tenants_key_is_404(svc, world, gateway, acme):
    globex = _tenant(world, "globex")
    theirs = await svc.create(_admin(globex), "gizli", None, None, None)
    with pytest.raises(AppError) as exc:
        await svc.delete(_admin(acme), theirs.key.id)
    assert exc.value.code == "not_found" and theirs.key.id in gateway.keys


async def test_delete_own_key(svc, world, gateway, acme):
    mine = await svc.create(_admin(acme), "prod", None, None, None)
    await svc.delete(_admin(acme), mine.key.id)
    assert mine.key.id not in gateway.keys and world.audit[-1][1] == "api_key.deleted"


async def test_tenant_without_team_cannot_create(svc, world):
    t = world.add_tenant("kurulmamis")
    with pytest.raises(AppError) as exc:
        await svc.create(_admin(t), "x", None, None, None)
    assert exc.value.code == "tenant_not_active"


async def test_total_key_limit(svc, world, limiter, acme):
    """Y2: kiracı başına toplam anahtar sınırı (yapılandırmadan)."""
    world.keys_per_tenant = 3
    for i in range(3):
        await svc.create(_admin(acme), f"k{i}", None, None, None)
    with pytest.raises(AppError) as exc:
        await svc.create(_admin(acme), "fazla", None, None, None)
    assert exc.value.code == "key_limit_reached"


async def test_failed_creation_is_not_counted(svc, limiter, gateway, acme, monkeypatch):
    """Geçitte başarısız olan oluşturma günlük sınırdan düşmez."""
    async def down(*a, **kw):
        raise RuntimeError("geçit yok")
    monkeypatch.setattr(gateway, "create_key", down)
    with pytest.raises(RuntimeError):
        await svc.create(_admin(acme), "x", None, None, None)
    assert limiter.counts.get(f"key-create:{acme.id}", 0) == 0


async def test_internal_keys_are_hidden_from_the_list(svc, gateway, acme):
    """Portal sohbeti, gömme ve kurumun yargıç anahtarı (KS K1, `guard-judge`) müşterinin listesinde görünmez."""
    await svc.create(_admin(acme), "prod", None, None, None)
    for purpose in ("portal-chat", "guard-judge"):
        await gateway.create_chat_key("team-acme", acme.id, "acme", (), 600, purpose=purpose)
    assert [k.name for k in await svc.list(_admin(acme))] == ["prod"]
