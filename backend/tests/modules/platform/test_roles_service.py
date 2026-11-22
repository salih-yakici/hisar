"""YT2 adım 3: RolesService — kurum rolü tanımı, kişiye rol, "neden yetkili"; K4 (yükseltme yasağı, sistem rolü,
kendi rolü), K6 (sınırlar), K8 (atama sayısıyla silme), denetim kaydı ve izin izdüşümü. Keycloak sahte."""
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.platform.services.roles import RolesService
from tests.contracts.platform.fakes import FakeIdentityUsers
from tests.portal_api.fakes import FakeWorld

CHAT, VIEW, MANAGE = Perm.CHAT_USE.value, Perm.ASSISTANTS_VIEW.value, Perm.ASSISTANTS_MANAGE.value


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def kc():
    return FakeIdentityUsers()


@pytest.fixture
def svc(world, kc):
    return RolesService(world, kc, kc)


@pytest.fixture
def acme(world, kc):
    t = world.add_tenant("acme")
    for sub, role in (("kc-owner", Role.OWNER), ("kc-admin", Role.ADMIN), ("kc-member", Role.MEMBER)):
        world.add_user(t, sub, role=role)
        kc.roles[sub] = role.value
    return t


def _as(tenant, subject, role, extra=frozenset()):
    return Principal(tenant.id, Actor.USER, subject, role, permissions=permissions_for_role(role.value) | extra)


async def _code(call) -> str:
    with pytest.raises(AppError) as exc:
        await call
    return exc.value.code


async def test_owner_defines_role_and_audit_records_it(svc, world, kc, acme):
    role = await svc.create(_as(acme, "kc-owner", Role.OWNER), "okur", " Okur ", "Yalnızca sohbet", [CHAT, VIEW])
    assert role.name == "rol:k-okur" and role.display_name == "Okur" and role.permissions == {CHAT, VIEW}
    assert kc.custom_roles[("acme", "rol:k-okur")] == role
    _, action, resource, detail = world.audit[-1]
    assert (action, resource, detail["permissions"]) == ("role.created", "rol:k-okur", sorted([CHAT, VIEW]))
    names = [r.name for r in await svc.list(_as(acme, "kc-admin", Role.ADMIN))]
    assert names[:3] == ["rol:owner", "rol:admin", "rol:member"] and "rol:k-okur" in names


async def test_admin_cannot_define_roles_by_default(svc, acme):
    assert await _code(svc.create(_as(acme, "kc-admin", Role.ADMIN), "x", "X", "", [CHAT])) == "forbidden"
    assert await _code(svc.list(_as(acme, "kc-member", Role.MEMBER))) == "forbidden"


async def test_no_one_puts_a_permission_they_lack(svc, acme):
    """K4: kurum rolüyle roles.manage almış kişi bile kendi izninde olmayanı role koyamaz, çıkaramaz."""
    owner, delegate = _as(acme, "kc-owner", Role.OWNER), _as(acme, "kc-member", Role.MEMBER,
                                                               frozenset({Perm.ROLES_MANAGE.value}))
    assert await _code(svc.create(delegate, "x", "X", "", [MANAGE])) == "permission_not_held"
    await svc.create(owner, "yonetici", "Yönetici", "", [MANAGE])
    assert await _code(svc.update(delegate, "yonetici", "Yönetici", "", [])) == "permission_not_held"
    await svc.update(delegate, "yonetici", "Yeni ad", "", [MANAGE])          # izne dokunmayan düzenleme serbest


async def test_system_roles_are_locked(svc, acme):
    owner = _as(acme, "kc-owner", Role.OWNER)
    assert await _code(svc.create(owner, "admin", "X", "", [])) == "system_role_locked"
    assert await _code(svc.update(owner, "member", "Üye", "", [CHAT])) == "system_role_locked"
    assert await _code(svc.delete(owner, "owner", force=True)) == "system_role_locked"


async def test_limits_from_configuration(svc, world, acme):
    owner = _as(acme, "kc-owner", Role.OWNER)
    world.role_permissions_max = 1
    assert await _code(svc.create(owner, "a", "A", "", [CHAT, VIEW])) == "role_permission_limit"
    world.tenant_roles_max = 1
    await svc.create(owner, "a", "A", "", [CHAT])
    assert await _code(svc.create(owner, "b", "B", "", [CHAT])) == "role_limit_reached"
    assert await _code(svc.create(owner, "a", "A", "", [CHAT])) in ("role_limit_reached", "role_exists")


async def test_grant_needs_role_permissions_and_updates_projection(svc, world, kc, acme):
    owner, admin = _as(acme, "kc-owner", Role.OWNER), _as(acme, "kc-admin", Role.ADMIN)
    member = world.users[acme.id]["kc-member"]
    await svc.create(owner, "yayinci", "Yayıncı", "", [Perm.ASSISTANTS_PUBLISH.value])
    await svc.create(owner, "sso", "SSO", "", [Perm.SSO_MANAGE.value])
    updated = await svc.grant(admin, "yayinci", member.id)
    assert updated.can(Perm.ASSISTANTS_PUBLISH) and world.users[acme.id]["kc-member"].can(Perm.ASSISTANTS_PUBLISH)
    assert world.audit[-1][1] == "role.granted"
    assert await _code(svc.grant(admin, "sso", member.id)) == "permission_not_held"          # sahipte, yöneticide yok
    assert await _code(svc.grant(admin, "admin", member.id)) == "system_role_locked"
    assert await _code(svc.grant(admin, "yayinci", world.users[acme.id]["kc-admin"].id)) == "self_access_change"
    await svc.revoke(admin, "yayinci", member.id)
    assert not world.users[acme.id]["kc-member"].can(Perm.ASSISTANTS_PUBLISH)


async def test_role_update_reprojects_holders_including_group_members(svc, world, kc, acme):
    owner = _as(acme, "kc-owner", Role.OWNER)
    member = world.users[acme.id]["kc-member"]
    await svc.create(owner, "a", "A", "", [CHAT])
    await kc.create_group("acme", "finans")
    await kc.set_group_roles("acme", "finans", ("rol:k-a",))
    await kc.add_member("acme", "finans", "kc-member")
    await svc.update(owner, "a", "A", "", [CHAT, Perm.ANALYTICS_VIEW.value])
    assert world.users[acme.id]["kc-member"].can(Perm.ANALYTICS_VIEW) and member.id


async def test_delete_in_use_role_needs_confirmation(svc, world, kc, acme):
    owner = _as(acme, "kc-owner", Role.OWNER)
    member = world.users[acme.id]["kc-member"]
    await svc.create(owner, "a", "A", "", [Perm.ANALYTICS_VIEW.value])
    await svc.grant(owner, "a", member.id)
    with pytest.raises(AppError) as exc:
        await svc.delete(owner, "a", force=False)
    assert exc.value.code == "role_in_use" and {"field": "users", "issue": "1"} in exc.value.details
    assignments = await svc.assignments(owner, "a")
    assert [u.subject for u in assignments.users] == ["kc-member"] and assignments.groups == ()
    await svc.delete(owner, "a", force=True)
    assert ("acme", "rol:k-a") not in kc.custom_roles and world.audit[-1][1] == "role.deleted"
    assert not world.users[acme.id]["kc-member"].can(Perm.ANALYTICS_VIEW)       # izdüşüm de düştü


async def test_access_explains_sources(svc, kc, world, acme):
    owner = _as(acme, "kc-owner", Role.OWNER)
    member = world.users[acme.id]["kc-member"]
    await svc.create(owner, "a", "A", "", [MANAGE])
    await kc.create_group("acme", "finans")
    await kc.set_group_roles("acme", "finans", ("rol:k-a",))
    await kc.add_member("acme", "finans", "kc-member")
    access = await svc.access(_as(acme, "kc-admin", Role.ADMIN), member.id)
    sources = dict(access.permissions)
    assert [(s.grant.role, s.grant.group) for s in sources[MANAGE]] == [("rol:k-a", "finans")]
    assert {(s.grant.role, s.implied_by) for s in sources[VIEW]} == {("rol:member", None), ("rol:k-a", MANAGE)}
    assert access.groups == ("finans",)


async def test_other_tenants_user_is_not_found(svc, world, acme):
    other = world.add_tenant("globex")
    stranger = world.add_user(other, "kc-yabanci")
    owner = _as(acme, "kc-owner", Role.OWNER)
    await svc.create(owner, "a", "A", "", [CHAT])
    for call in (svc.grant(owner, "a", stranger.id), svc.access(owner, stranger.id)):
        assert await _code(call) == "not_found"
    assert await _code(svc.update(owner, "yok", "Yok", "", [])) == "not_found"
