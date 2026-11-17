import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.platform.services.users import UsersService
from tests.portal_api.fakes import FakeIdentityUsers, FakeRateLimiter, FakeWorld


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def ids():
    return FakeIdentityUsers()


@pytest.fixture
def svc(world, ids):
    return UsersService(world, ids, FakeRateLimiter())


@pytest.fixture
def acme(world):
    t = world.add_tenant("acme")
    world.add_user(t, "kc-owner", role=Role.OWNER)
    world.add_user(t, "kc-admin", role=Role.ADMIN)
    world.add_user(t, "kc-member", role=Role.MEMBER)
    return t


def _as(tenant, subject, role):
    return Principal(tenant.id, Actor.USER, subject, role)


async def test_invite_new_account_sends_setup_email(svc, world, ids, acme):
    u = await svc.invite(_as(acme, "kc-admin", Role.ADMIN), " Yeni@Acme.Test ", Role.MEMBER, ["hukuk"])
    assert u.email == "yeni@acme.test" and u.groups == ("hukuk",)
    assert ids.accounts[("acme", "yeni@acme.test")] == u.subject           # kurumun realm'inde (YT1)
    assert ids.roles[u.subject] == "member" and ids.emails_sent == [u.subject]
    assert world.audit[-1][1] == "user.invited"
    assert world.audit_users[len(world.audit) - 1] == world.users[acme.id]["kc-admin"].id     # yapan (Y11)


async def test_invite_existing_account_no_email(svc, ids, acme):
    ids.existing("acme", "var@acme.test")
    await svc.invite(_as(acme, "kc-admin", Role.ADMIN), "var@acme.test", Role.MEMBER, [])
    assert ids.emails_sent == []


async def test_member_cannot_invite(svc, acme):
    with pytest.raises(AppError) as exc:
        await svc.invite(_as(acme, "kc-member", Role.MEMBER), "x@acme.test", Role.MEMBER, [])
    assert exc.value.code == "forbidden"


async def test_admin_cannot_create_owner(svc, acme):
    with pytest.raises(AppError) as exc:
        await svc.invite(_as(acme, "kc-admin", Role.ADMIN), "x@acme.test", Role.OWNER, [])
    assert exc.value.code == "forbidden"


async def test_owner_can_create_owner(svc, acme):
    assert (await svc.invite(_as(acme, "kc-owner", Role.OWNER), "o2@acme.test", Role.OWNER, [])).role is Role.OWNER


async def test_person_in_other_tenant_rejected(svc, world, ids, acme):
    """Kişi tek kurumda (ADR-015, 0099): realm'ler ayrı hesap açsa da e-posta kurumlar arası tekil; bu realm'de
    açılan hesap silinir, e-posta gitmez."""
    other = world.add_tenant("globex")
    world.add_user(other, ids.existing("globex", "ortak@x.test"), email="ortak@x.test")
    with pytest.raises(AppError) as exc:
        await svc.invite(_as(acme, "kc-admin", Role.ADMIN), "ortak@x.test", Role.MEMBER, [])
    assert exc.value.code == "user_in_other_tenant"
    assert ids.removed == ["kc-acme-ortak"] and ids.emails_sent == []


@pytest.mark.parametrize("groups", [["Hukuk"], ["a b"], ["-x"], [f"g{i}" for i in range(21)]])
async def test_invalid_groups(svc, acme, groups):
    with pytest.raises(AppError) as exc:
        await svc.invite(_as(acme, "kc-admin", Role.ADMIN), "g@acme.test", Role.MEMBER, groups)
    assert exc.value.code == "validation_error"


async def test_last_owner_cannot_be_demoted_or_removed(svc, world, acme):
    owner = world.users[acme.id]["kc-owner"]
    for call in (svc.update(_as(acme, "kc-owner", Role.OWNER), owner.id, Role.ADMIN, None),
                 svc.remove(_as(acme, "kc-owner", Role.OWNER), owner.id)):
        with pytest.raises(AppError) as exc:
            await call
        assert exc.value.code == "last_owner"


async def test_admin_cannot_touch_owner(svc, world, acme):
    owner = world.users[acme.id]["kc-owner"]
    with pytest.raises(AppError) as exc:
        await svc.remove(_as(acme, "kc-admin", Role.ADMIN), owner.id)
    assert exc.value.code == "forbidden"


async def test_update_groups_only_keeps_role(svc, world, ids, acme):
    member = world.users[acme.id]["kc-member"]
    u = await svc.update(_as(acme, "kc-admin", Role.ADMIN), member.id, None, ["ik", "ik"])
    assert u.role is Role.MEMBER and u.groups == ("ik",) and ids.roles == {} and ids.logouts == []


async def test_role_change_audit_keeps_old_role_and_actor(svc, world, ids, acme):
    """Y11: user.updated eski rolü ve işlemi yapanın user_id'sini taşır."""
    member = world.users[acme.id]["kc-member"]
    await svc.update(_as(acme, "kc-admin", Role.ADMIN), member.id, Role.ADMIN, None)
    _, action, _, detail = world.audit[-1]
    assert (action, detail["role"], detail["from_role"]) == ("user.updated", "admin", "member")
    assert ids.roles["kc-member"] == "admin" and ids.logouts == ["kc-member"]   # Keycloak'ta, oturum kapanır
    assert world.audit_users[len(world.audit) - 1] == world.users[acme.id]["kc-admin"].id


async def test_remove_member(svc, world, ids, acme):
    member = world.users[acme.id]["kc-member"]
    await svc.remove(_as(acme, "kc-admin", Role.ADMIN), member.id)
    assert "kc-member" not in world.users[acme.id] and world.audit[-1][1] == "user.removed"
    assert ids.removed == ["kc-member"]                                    # hesap kurum realm'inden silinir
    assert world.audit_users[len(world.audit) - 1] == world.users[acme.id]["kc-admin"].id


async def test_other_tenants_user_is_not_found(svc, world, acme):
    other = world.add_tenant("globex")
    stranger = world.add_user(other, "kc-yabanci")
    for call in (svc.update(_as(acme, "kc-owner", Role.OWNER), stranger.id, Role.ADMIN, None),
                 svc.remove(_as(acme, "kc-owner", Role.OWNER), stranger.id)):
        with pytest.raises(AppError) as exc:
            await call
        assert exc.value.code == "not_found"
    assert "kc-yabanci" in world.users[other.id]


# --- security Y5: davet kısıtları (docs/03, docs/11) ---

async def test_user_limit_rejects_before_touching_keycloak(svc, world, ids, acme):
    world.users_per_tenant = 3                                         # acme'de zaten 3 kişi var
    with pytest.raises(AppError) as e:
        await svc.invite(_as(acme, "kc-admin", Role.ADMIN), "dorduncu@acme.test", Role.MEMBER, [])
    assert e.value.code == "user_limit_reached" and e.value.status == 409
    assert ids.emails_sent == [] and ("acme", "dorduncu@acme.test") not in ids.accounts


async def test_invites_per_day_is_per_tenant(svc, world, ids, acme):
    for i in range(20):                                                # invites_per_day varsayılanı
        await svc.invite(_as(acme, "kc-admin", Role.ADMIN), f"k{i}@acme.test", Role.MEMBER, [])
    with pytest.raises(AppError) as e:
        await svc.invite(_as(acme, "kc-admin", Role.ADMIN), "fazla@acme.test", Role.MEMBER, [])
    assert e.value.code == "rate_limited" and ("acme", "fazla@acme.test") not in ids.accounts

    other = world.add_tenant("baska")
    world.add_user(other, "kc-o2", role=Role.OWNER)
    await svc.invite(_as(other, "kc-o2", Role.OWNER), "yeni@baska.test", Role.MEMBER, [])   # etkilenmez
