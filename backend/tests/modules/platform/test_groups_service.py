"""YT2 adım 3: GroupsService — grup aç / sil, üyelik, gruba rol; K4 (grubun izinleri, kendi üyeliği), K6, K8
(kullanılan grup onayla), izdüşüm (`users.groups`, `users.permissions`). YT3 adım 2: grup ağacı (alt grup, derinlik,
ayrılmış ad), silmede alt gruplar ve kayıtlardaki yolların önekle temizliği, tek erişim grubu korunur."""
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.platform.domain.roles import TenantRole
from modules.platform.services.groups import GroupsService
from tests.contracts.platform.fakes import FakeIdentityUsers
from tests.portal_api.fakes import FakeWorld


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def kc():
    return FakeIdentityUsers()


@pytest.fixture
def svc(world, kc):
    return GroupsService(world, kc, kc)


@pytest.fixture
def acme(world, kc):
    t = world.add_tenant("acme")
    for sub, role in (("kc-owner", Role.OWNER), ("kc-admin", Role.ADMIN), ("kc-member", Role.MEMBER)):
        world.add_user(t, sub, role=role)
        kc.roles[sub] = role.value
    return t


def _as(tenant, subject, role):
    return Principal(tenant.id, Actor.USER, subject, role, permissions=permissions_for_role(role.value))


async def _code(call) -> str:
    with pytest.raises(AppError) as exc:
        await call
    return exc.value.code


async def _role(kc, key, *perms):
    await kc.create_role("acme", TenantRole(f"rol:k-{key}", key, "", frozenset(p.value for p in perms)))


async def test_create_list_and_audit(svc, world, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    assert (await svc.create(admin, "finans")).name == "finans"
    assert [g.name for g in await svc.list(admin)] == ["finans"] and world.audit[-1][1] == "group.created"
    assert await _code(svc.create(admin, "finans")) == "group_exists"
    assert await _code(svc.create(admin, "Büyük Harf")) == "validation_error"
    assert await _code(svc.create(_as(acme, "kc-member", Role.MEMBER), "x")) == "forbidden"
    assert await _code(svc.list(_as(acme, "kc-member", Role.MEMBER))) == "forbidden"


async def test_group_limit(svc, world, acme):
    world.tenant_groups_max = 1
    admin = _as(acme, "kc-admin", Role.ADMIN)
    await svc.create(admin, "a")
    assert await _code(svc.create(admin, "b")) == "group_limit_reached"


async def test_membership_updates_projection_and_needs_group_permissions(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    member = world.users[acme.id]["kc-member"]
    await svc.create(admin, "analiz")
    await _role(kc, "analiz", Perm.ANALYTICS_VIEW)
    await svc.set_roles(admin, "analiz", ["analiz"])
    updated = await svc.add_member(admin, "analiz", member.id)
    assert updated.groups == ("analiz",) and updated.can(Perm.ANALYTICS_VIEW)
    assert world.users[acme.id]["kc-member"].groups == ("analiz",) and world.audit[-1][1] == "group.member_added"
    assert [u.subject for u in await svc.members(admin, "analiz")] == ["kc-member"]
    await svc.remove_member(admin, "analiz", member.id)
    assert world.users[acme.id]["kc-member"].groups == () and not world.users[acme.id]["kc-member"].can(
        Perm.ANALYTICS_VIEW)


async def test_cannot_give_a_group_carrying_permissions_one_lacks(svc, world, kc, acme):
    owner, admin = _as(acme, "kc-owner", Role.OWNER), _as(acme, "kc-admin", Role.ADMIN)
    member = world.users[acme.id]["kc-member"]
    await svc.create(owner, "sso")
    await _role(kc, "sso", Perm.SSO_MANAGE)
    assert await _code(svc.set_roles(admin, "sso", ["sso"])) == "permission_not_held"
    await svc.set_roles(owner, "sso", ["sso"])
    assert await _code(svc.add_member(admin, "sso", member.id)) == "permission_not_held"
    assert await _code(svc.set_roles(admin, "sso", [])) == "permission_not_held"            # alamaz da
    assert await _code(svc.set_roles(owner, "sso", ["admin"])) == "system_role_locked"
    assert await _code(svc.set_roles(owner, "sso", ["yok"])) == "not_found"


async def test_cannot_change_own_membership_or_own_groups_roles(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    me = world.users[acme.id]["kc-admin"]
    await svc.create(admin, "ekip")
    assert await _code(svc.add_member(admin, "ekip", me.id)) == "self_access_change"
    await kc.add_member("acme", "ekip", "kc-admin")
    await _role(kc, "ekip", Perm.CHAT_USE)
    assert await _code(svc.set_roles(admin, "ekip", ["ekip"])) == "self_access_change"
    assert await _code(svc.delete(admin, "ekip", force=True)) == "self_access_change"


async def _assistant(world, acme, groups):
    async with world(acme.id) as uow:
        aid = await uow.assistants.create("a", "A", None, None, None, {}, None)
    tenant, assistant = world.assistants[aid]
    world.assistants[aid] = (tenant, replace(assistant, allowed_groups=groups))
    return aid


async def test_sole_access_group_is_not_deleted_even_with_force(svc, world, acme):
    """YT3: kullanır listesi yalnızca bu ağaçtan oluşan kaynak — temizlik onu herkese açardı."""
    admin = _as(acme, "kc-admin", Role.ADMIN)
    await svc.create(admin, "hukuk")
    await svc.create(admin, "sozlesme", parent="hukuk")
    async with world(acme.id) as uow:
        await uow.collections.create("Sözleşmeler", None, ("hukuk/sozlesme",))
    await _assistant(world, acme, ("hukuk",))
    with pytest.raises(AppError) as exc:
        await svc.delete(admin, "hukuk", force=True)
    assert exc.value.code == "group_sole_access"
    assert {"field": "assistants", "issue": "1"} in exc.value.details
    assert {"field": "collections", "issue": "1"} in exc.value.details
    assert await svc._groups.group("acme", "hukuk/sozlesme") is not None


async def test_delete_removes_tree_paths_from_resources_after_confirmation(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    member = world.users[acme.id]["kc-member"]
    await svc.create(admin, "departman")
    await svc.create(admin, "finans", parent="departman")
    await svc.create(admin, "muhasebe", parent="departman/finans")
    await svc.create(admin, "departmanlar")                          # önek değil yol: dokunulmaz
    await svc.add_member(admin, "departman/finans/muhasebe", member.id)
    aid = await _assistant(world, acme, ("departman/finans/muhasebe", "departmanlar"))
    async with world(acme.id) as uow:
        cid = await uow.collections.create("Bütçe", None, ("departman", "satis"))
    with pytest.raises(AppError) as exc:
        await svc.delete(admin, "departman/finans", force=False)
    assert exc.value.code == "group_in_use"
    assert {"field": "subgroups", "issue": "1"} in exc.value.details
    assert {"field": "members", "issue": "1"} in exc.value.details
    assert {"field": "assistants", "issue": "1"} in exc.value.details
    assert {"field": "collections", "issue": "0"} in exc.value.details
    await svc.delete(admin, "departman/finans", force=True)
    assert [g.name for g in await svc.list(admin)] == ["departman", "departmanlar"]
    assert world.assistants[aid][1].allowed_groups == ("departmanlar",)
    assert world.collections[cid].allowed_groups == ("departman", "satis")
    assert world.users[acme.id]["kc-member"].groups == ()
    assert world.audit[-1][3]["subgroups"] == ["departman/finans/muhasebe"]


async def test_subgroup_path_depth_and_reserved_names(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    world.group_depth_max = 2
    await svc.create(admin, "lokasyon")
    assert (await svc.create(admin, "istanbul", parent="lokasyon")).name == "lokasyon/istanbul"
    assert [(g.name, g.parent) for g in await svc.list(admin)] == [("lokasyon", None),
                                                                  ("lokasyon/istanbul", "lokasyon")]
    assert await _code(svc.create(admin, "kadikoy", parent="lokasyon/istanbul")) == "group_too_deep"
    assert await _code(svc.create(admin, "ankara", parent="yok")) == "group_not_found"
    assert await _code(svc.create(admin, "members", parent="lokasyon")) == "validation_error"
    assert await _code(svc.create(admin, "a/b")) == "validation_error"
    assert await _code(svc.create(admin, "istanbul", parent="lokasyon")) == "group_exists"


async def test_parent_role_change_counts_subgroup_members(svc, world, kc, acme):
    """Üst grubun rolü alt gruba iner: kişi alt gruptaysa üst grubun rollerini değiştiremez (K4)."""
    admin = _as(acme, "kc-admin", Role.ADMIN)
    await svc.create(admin, "ekip")
    await svc.create(admin, "alt", parent="ekip")
    await kc.add_member("acme", "ekip/alt", "kc-admin")
    await _role(kc, "ekip", Perm.CHAT_USE)
    assert await _code(svc.set_roles(admin, "ekip", ["ekip"])) == "self_access_change"


async def test_delete_in_use_group_needs_confirmation_and_clears_projection(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    member = world.users[acme.id]["kc-member"]
    await svc.create(admin, "ekip")
    await svc.add_member(admin, "ekip", member.id)
    assert await _code(svc.delete(admin, "ekip", force=False)) == "group_in_use"
    await svc.delete(admin, "ekip", force=True)
    assert await kc.group("acme", "ekip") is None and world.users[acme.id]["kc-member"].groups == ()
    assert world.audit[-1][1] == "group.deleted"


async def test_other_tenants_user_and_unknown_group(svc, world, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    stranger = world.add_user(world.add_tenant("globex"), "kc-yabanci")
    await svc.create(admin, "ekip")
    assert await _code(svc.add_member(admin, "ekip", stranger.id)) == "not_found"
    assert await _code(svc.add_member(admin, "yok", world.users[acme.id]["kc-member"].id)) == "group_not_found"
    assert await _code(svc.delete(admin, "yok", force=True)) == "group_not_found"


# --- SSO grup eşlemesi (YT2 K7) ----------------------------------------------------------------------------------

def _live_sso(world, kc, tenant, live=True):
    from modules.platform.domain.sso import Protocol, Provider, SsoConfig, SsoStatus
    from modules.platform.domain.sso_groups import SsoLink
    world.sso[tenant.id] = (SsoConfig(Protocol.OIDC, Provider.ENTRA, "https://login.example.com", "app", False,
                                      "acme.com.tr", "tok", None, "email", "groups-taslak", SsoStatus.DRAFT,
                                      live=live), None)
    if live:
        kc.sso_links[tenant.slug] = SsoLink(Protocol.OIDC, "groups")       # Keycloak'ta onaylı talep


async def test_sso_mapping_needs_live_sso_and_uses_the_applied_claim(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    await svc.create(admin, "finans")
    view = await svc.sso(admin, "finans")
    assert not view.available and view.claim is None and view.values == ()
    assert await _code(svc.set_sso(admin, "finans", values=["Finans-Ekibi"])) == "sso_not_live"
    _live_sso(world, kc, acme)
    out = await svc.set_sso(admin, "finans", values=[" Finans-Ekibi ", "abc-123", "abc-123", ""])
    assert out.available and out.claim == "groups" and out.values == ("Finans-Ekibi", "abc-123")   # taslak değil
    assert (await svc.sso(admin, "finans")).values == ("Finans-Ekibi", "abc-123")
    assert world.audit[-1][1] == "group.sso_set" and world.audit[-1][3]["added"] == 2
    await svc.set_sso(admin, "finans", values=[])
    assert (await svc.sso(admin, "finans")).values == ()
    assert await _code(svc.sso(admin, "yok")) == "group_not_found"
    assert await _code(svc.set_sso(admin, "finans", values=[f"g{i}" for i in range(21)])) == "validation_error"


async def test_sso_mapping_permissions_and_k4(svc, world, kc, acme):
    owner, admin = _as(acme, "kc-owner", Role.OWNER), _as(acme, "kc-admin", Role.ADMIN)
    member = _as(acme, "kc-member", Role.MEMBER)
    _live_sso(world, kc, acme)
    await svc.create(owner, "sso")
    assert await _code(svc.sso(member, "sso")) == "forbidden"
    assert await _code(svc.set_sso(member, "sso", values=["x"])) == "forbidden"
    await _role(kc, "sso", Perm.SSO_MANAGE)
    await svc.set_roles(owner, "sso", ["sso"])
    # eşleme gruba üye vermektir: grubun izinlerini taşımayan yazamaz
    assert await _code(svc.set_sso(admin, "sso", values=["Yoneticiler"])) == "permission_not_held"
    assert (await svc.set_sso(owner, "sso", values=["Yoneticiler"])).values == ("Yoneticiler",)


async def test_deleting_a_group_drops_its_sso_mapping(svc, world, kc, acme):
    admin = _as(acme, "kc-admin", Role.ADMIN)
    _live_sso(world, kc, acme)
    await svc.create(admin, "ekip")
    await svc.set_sso(admin, "ekip", values=["Ekip"])
    await svc.delete(admin, "ekip", force=False)
    assert ("acme", "ekip") not in kc.sso_values


async def test_sso_attribute_rules_and_values_keep_each_other(svc, world, kc, acme):
    """YT3 K5: kural = koşullar VE (öznitelik + değer, joker); `values` yalnızca grup talebi kurallarını değiştirir."""
    from modules.platform.domain.sso_groups import SsoCondition
    admin = _as(acme, "kc-admin", Role.ADMIN)
    _live_sso(world, kc, acme)
    await svc.create(admin, "satis")
    await svc.create(admin, "istanbul-mudurler", parent="satis")
    rule = [("department", "Satış"), ("office", "İstanbul*"), ("department", "Satış")]
    out = await svc.set_sso(admin, "satis/istanbul-mudurler", rules=[rule, [("groups", "abc-1")]])
    assert out.rules == ((SsoCondition("department", "Satış"), SsoCondition("office", "İstanbul*")),
                         (SsoCondition("groups", "abc-1"),))
    assert out.values == ("abc-1",) and out.max_conditions == 5
    out = await svc.set_sso(admin, "satis/istanbul-mudurler", values=["xyz"])         # öznitelik kuralı kalır
    assert out.values == ("xyz",) and len(out.rules) == 2
    assert (await svc.sso(admin, "satis/istanbul-mudurler")).rules == out.rules
    world.group_sso_rules_max = 1
    assert await _code(svc.set_sso(admin, "satis", rules=[rule])) == "validation_error"
    assert await _code(svc.set_sso(admin, "satis", rules=[[]])) == "validation_error"
    assert await _code(svc.set_sso(admin, "satis")) == "validation_error"
    assert await _code(svc.set_sso(admin, "satis", rules=[], values=[])) == "validation_error"


async def _connection(world, acme, groups):
    async with world(acme.id) as uow:
        cid = await uow.mcp.create("crm", "CRM", None, "https://crm.example.com", "cloud", "h_crm", None)
        await uow.mcp.set_allowed_groups(cid, groups)
    return cid


async def test_connection_groups_are_counted_guarded_and_cleaned(svc, world, acme):
    """YT3 adım 7: bağlantının kullanır grupları da sayılır; tek erişim grubuysa silinmez, değilse onayla temizlenir."""
    admin = _as(acme, "kc-admin", Role.ADMIN)
    await svc.create(admin, "satis")
    await svc.create(admin, "bolge", parent="satis")
    cid = await _connection(world, acme, ("satis/bolge",))
    assert await _code(svc.delete(admin, "satis", force=True)) == "group_sole_access"
    async with world(acme.id) as uow:
        await uow.mcp.set_allowed_groups(cid, ("satis/bolge", "destek"))
    with pytest.raises(AppError) as exc:
        await svc.delete(admin, "satis", force=False)
    assert exc.value.code == "group_in_use" and {"field": "connections", "issue": "1"} in exc.value.details
    await svc.delete(admin, "satis", force=True)
    async with world(acme.id) as uow:
        assert (await uow.mcp.get(cid)).allowed_groups == ("destek",)
