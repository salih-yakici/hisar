"""EG (TL 2026-11-22): erişim geçmişi — izdüşüm yazımında etkin izin / grup farkı `user.access_changed` olarak aynı
işlemde; fark yoksa kayıt yok. Rol ver / al, rol içeriği, gruba üye, davet, giriş ve SSO girişi."""
import pytest

from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.platform.domain.access_history import ACCESS_CHANGED, access_delta
from modules.platform.domain.login import IdentityClaims
from modules.platform.services.groups import GroupsService
from modules.platform.services.login_policies import TenantMembership
from modules.platform.services.roles import RolesService
from modules.platform.services.users import UsersService
from tests.contracts.platform.fakes import FakeIdentityUsers, FakeRateLimiter
from tests.portal_api.fakes import FakeWorld

MANAGE, CHAT = Perm.ASSISTANTS_MANAGE.value, Perm.CHAT_USE.value


@pytest.fixture
def env():
    world, kc = FakeWorld(), FakeIdentityUsers()
    t = world.add_tenant("acme")
    for sub, role in (("kc-owner", Role.OWNER), ("kc-member", Role.MEMBER)):
        world.add_user(t, sub, role=role)
        kc.roles[sub] = role.value
    owner = Principal(t.id, Actor.USER, "kc-owner", Role.OWNER, permissions=permissions_for_role("owner"))
    return world, kc, t, owner


def _changes(world):
    return [d for _, a, _, d in world.audit if a == ACCESS_CHANGED]


def test_delta_only_differences():
    assert access_delta(["a"], {"x"}, ["a"], {"x"}) is None
    assert access_delta(["a"], {"x"}, ["b"], {"x", "y"}) == {
        "permissions_added": ["y"], "permissions_removed": [], "groups_added": ["b"], "groups_removed": ["a"]}


async def test_grant_revoke_and_role_update_record_gained_and_lost(env):
    world, kc, t, owner = env
    roles = RolesService(world, kc, kc)
    member = world.users[t.id]["kc-member"]
    await roles.create(owner, "tasarim", "Tasarım", "", [MANAGE])
    await roles.grant(owner, "tasarim", member.id)
    [granted] = _changes(world)
    assert granted["cause"] == "role.granted" and granted["via"] == "rol:k-tasarim" and granted["by"] == "kc-owner"
    assert MANAGE in granted["permissions_added"] and granted["permissions_removed"] == []
    assert world.audit[-1][1] == "role.granted"                       # "kim ne yaptı" olayı aynen

    await roles.update(owner, "tasarim", "Tasarım", "", [MANAGE, Perm.ANALYTICS_VIEW.value])
    assert _changes(world)[-1]["cause"] == "role.updated" and _changes(world)[-1]["permissions_added"] == [
        Perm.ANALYTICS_VIEW.value]
    await roles.revoke(owner, "tasarim", member.id)
    revoked = _changes(world)[-1]
    assert revoked["cause"] == "role.revoked" and MANAGE in revoked["permissions_removed"]
    assert world.audit_users[len(world.audit) - 2] == world.users[t.id]["kc-owner"].id   # işlemi yapan


async def test_no_change_no_record_and_group_membership(env):
    world, kc, t, owner = env
    groups = GroupsService(world, kc, kc)
    member = world.users[t.id]["kc-member"]
    await groups.create(owner, "finans", None)
    await groups.add_member(owner, "finans", member.id)
    [joined] = _changes(world)
    assert joined["cause"] == "group.member_added" and joined["groups_added"] == ["finans"]
    assert joined["permissions_added"] == []                          # rolsüz grup: yalnızca grup farkı
    roles = RolesService(world, kc, kc)
    await roles.create(owner, "bos", "Boş", "", [CHAT])               # üyede zaten olan izin
    await roles.grant(owner, "bos", member.id)
    assert len(_changes(world)) == 1                                  # etkin izin değişmedi: kayıt yok


async def test_login_records_token_difference_once(env):
    world, kc, t, owner = env
    policy = TenantMembership(world, world)
    member = world.users[t.id]["kc-member"]
    gained = (*sorted(permissions_for_role("member")), MANAGE)
    claims = IdentityClaims("kc-member", "kc-member@test", True, realm="t-acme", tenant_id=str(t.id),
                            permissions=gained, groups=("satis",))
    await policy.open_session(claims, "1.2.3.4")
    [change] = _changes(world)
    assert change["cause"] == "login" and change["permissions_added"] == [MANAGE]
    assert change["groups_added"] == ["satis"] and change["by"] == "kc-member"
    await policy.open_session(claims, "1.2.3.4")                      # ikinci giriş: fark yok
    assert len(_changes(world)) == 1
    left = IdentityClaims("kc-member", "kc-member@test", True, realm="t-acme", tenant_id=str(t.id),
                          permissions=gained, groups=())              # Keycloak'ta gruptan çıkarılmış
    await policy.open_session(left, "1.2.3.4")
    assert _changes(world)[-1]["groups_removed"] == ["satis"]
    assert member.id == world.users[t.id]["kc-member"].id


async def test_invite_and_system_role_change(env):
    world, kc, t, owner = env
    users = UsersService(world, kc, FakeRateLimiter())
    invited = await users.invite(owner, "yeni@acme.test", Role.MEMBER, [])
    first = _changes(world)[-1]
    assert first["cause"] == "user.invited" and set(first["permissions_added"]) == permissions_for_role("member")
    await users.update(owner, invited.id, Role.ADMIN, None)
    promoted = _changes(world)[-1]
    gained = permissions_for_role("admin") - permissions_for_role("member")
    assert promoted["cause"] == "user.updated" and set(promoted["permissions_added"]) == gained
