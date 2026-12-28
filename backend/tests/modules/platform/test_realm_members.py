"""Kurum realm'i üyeleri: parola belirleme e-postasının yeniden gönderilmesi ve rol / izin izdüşümü (YT1)."""
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.platform.services.realm_members import GroupProjection, RoleProjection, SetupEmails, SsoGroupMigration
from tests.contracts.platform.fakes import FakeIdentityUsers
from tests.contracts.world import FakeWorld


class FakeRealms:
    def __init__(self):
        self.users: set[tuple[str, str]] = set()
        self.roles: dict[str, str] = {}
        self.emails: list[str] = []
        self.extra: dict[str, frozenset[str]] = {}

    async def has_user(self, slug, subject):
        return (slug, subject) in self.users

    async def effective_permissions(self, slug, subject):
        return permissions_for_role(self.roles.get(subject)) | self.extra.get(subject, frozenset())

    async def system_roles(self, slug, order):
        assert order[0] == "owner"
        return dict(self.roles)

    async def send_setup_email(self, slug, subject):
        self.emails.append(subject)


def _setup():
    world, realms = FakeWorld(), FakeRealms()
    t = world.add_tenant("acme")
    world.add_user(t, "kc-owner", role=Role.OWNER)
    world.add_user(t, "kc-member", role=Role.MEMBER)
    realms.users = {("acme", "kc-owner"), ("acme", "kc-member")}
    return world, t, realms


async def test_setup_email_resent_to_realm_member_only():
    """TL 2026-11-19: e-posta gitmediyse ya da kullanıcı "gelmedi" derse yeniden gönderilir."""
    world, t, realms = _setup()
    await SetupEmails(world, realms).resend(t.id, "KC-OWNER@test ")
    assert realms.emails == ["kc-owner"]
    world.add_user(t, "kc-yok", role=Role.MEMBER)                   # kurumda var, realm'de hesabı yok
    for email in ("kc-yok@test", "kimse@test"):
        with pytest.raises(AppError) as e:
            await SetupEmails(world, realms).resend(t.id, email)
        assert e.value.status == 404
    assert realms.emails == ["kc-owner"]


async def test_role_projection_follows_keycloak_and_skips_members_without_system_role():
    world, t, realms = _setup()
    world.add_user(t, "kc-rolsuz", role=Role.ADMIN)                  # Keycloak'ta sistem rolü yok
    realms.roles = {"kc-owner": "owner", "kc-member": "admin"}         # rol Keycloak'ta değiştirilmiş
    gained = len(permissions_for_role("admin") - permissions_for_role("member"))
    changes = await RoleProjection(world, realms).reconcile(t.id, "acme")
    users = world.users[t.id]
    assert changes == ["rol: member → admin", f"izin: +{gained} -0"] and users["kc-member"].role is Role.ADMIN
    assert users["kc-member"].can(Perm.APPROVALS_REVIEW)
    assert users["kc-rolsuz"].role is Role.ADMIN and users["kc-rolsuz"].permissions is None     # dokunulmadı
    assert [a[1] for a in world.audit][-2:] == ["user.role_reconciled", "user.access_changed"]
    detail = world.audit[-1][3]                                          # EG: eşitlemenin düzelttiği fark
    assert detail["cause"] == "reconcile" and detail["by"] == "system" and len(detail["permissions_added"]) == gained
    assert await RoleProjection(world, realms).reconcile(t.id, "acme") == []


async def test_permission_projection_follows_tenant_roles():
    """Kurum rolüyle (YT2) gelen izin rol adı değişmeden izdüşüme geçer; kod izne bakar."""
    world, t, realms = _setup()
    realms.roles = {"kc-member": "member"}
    realms.extra = {"kc-member": frozenset({Perm.ANALYTICS_VIEW.value})}
    assert await RoleProjection(world, realms).reconcile(t.id, "acme") == ["izin: +1 -0"]
    user = world.users[t.id]["kc-member"]
    assert user.role is Role.MEMBER and user.can(Perm.ANALYTICS_VIEW) and not user.can(Perm.USERS_VIEW)


class FakeGroupRealm(FakeIdentityUsers):
    """RealmGroupSync: kurum realm'inin grupları + hesabı olanlar."""

    def __init__(self, users: set[str]) -> None:
        super().__init__()
        self.realm_users = users

    async def has_user(self, slug, subject):
        return subject in self.realm_users


async def _realm_with_groups(**members: set[str]) -> FakeGroupRealm:
    realm = FakeGroupRealm({"kc-a", "kc-b"})
    for group, subjects in members.items():
        await realm.create_group("acme", group)
        for subject in subjects:
            await realm.add_member("acme", group, subject)
    return realm


async def test_membership_removed_in_keycloak_does_not_come_back():
    """AHD: gruplar tek yönlü, Keycloak → users.groups. Konsolda kaldırılan üyelik ve silinen grup geri gelmez,
    konsolda eklenen izdüşüme geçer; realm'de hesabı olmayan üyeye dokunulmaz; ikinci koşu değişiklik üretmez."""
    world = FakeWorld()
    t = world.add_tenant("acme")
    world.add_user(t, "kc-a", groups=("finans", "hukuk"))            # hukuk konsolda silindi
    world.add_user(t, "kc-b", groups=("finans",))                    # finans üyeliği konsolda kaldırıldı, ik eklendi
    world.add_user(t, "kc-yok", groups=("arsiv",))                   # realm'de hesabı yok
    realm = await _realm_with_groups(finans={"kc-a"}, ik={"kc-b"})
    assert await GroupProjection(world, realm).reconcile(t.id, "acme") == ["grup izdüşümü: 2 kişi"]
    users = world.users[t.id]
    assert (users["kc-a"].groups, users["kc-b"].groups, users["kc-yok"].groups) == (("finans",), ("ik",), ("arsiv",))
    assert [g.name for g in await realm.list_groups("acme")] == ["finans", "ik"]
    assert await realm.user_groups("acme", "kc-b") == ("ik",)
    assert [a[1] for a in world.audit] == ["user.access_changed"] * 2
    assert all(a[3]["cause"] == "reconcile" and a[3]["by"] == "system" for a in world.audit)
    assert await GroupProjection(world, realm).reconcile(t.id, "acme") == [] and len(world.audit) == 2


async def test_failed_group_read_leaves_every_member_unchanged():
    """AHD: bir üyenin Keycloak okuması düşerse kurumun hiçbir üyesi yazılmaz, denetim kaydı da kalmaz."""
    world = FakeWorld()
    t = world.add_tenant("acme")
    world.add_user(t, "kc-a", groups=("finans",))
    world.add_user(t, "kc-b", groups=("finans",))
    realm = await _realm_with_groups(finans=set())
    read, seen = realm.user_groups, []

    async def failing(slug, subject):
        seen.append(subject)
        if subject == "kc-b":
            raise AppError("x", 502, "x")
        return await read(slug, subject)
    realm.user_groups = failing
    with pytest.raises(AppError):
        await GroupProjection(world, realm).reconcile(t.id, "acme")
    assert seen[0] == "kc-a" and seen[-1] == "kc-b"                  # ilk üye okunup yazılmıştı
    assert {u.groups for u in world.users[t.id].values()} == {("finans",)} and world.audit == []


async def test_sso_group_map_migrates_once_for_live_sso_only():
    """YT2 K7 (geçiş, ANAYASA §15.30): canlı SSO'lu kurumun uygulamadaki eşlemesi Keycloak'a taşınır ve boşaltılır;
    canlı olmayanınki taşınamaz, raporlanır ve durur; SSO'suz kurumda iş yok."""
    from modules.platform.domain.sso import Protocol, Provider, SsoConfig, SsoStatus
    from modules.platform.domain.sso_groups import SsoLink
    from tests.contracts.platform.fakes import FakeSsoIdentity
    world, idp = FakeWorld(), FakeSsoIdentity()
    live, draft, none = world.add_tenant("acme"), world.add_tenant("globex"), world.add_tenant("initech")
    for t, is_live in ((live, True), (draft, False)):
        world.sso[t.id] = (SsoConfig(Protocol.SAML, Provider.ADFS, "https://adfs.example.com", None, False, "x.com",
                                     "tok", None, "email", "Group", SsoStatus.APPROVED, live=is_live), None)
        world.sso_legacy_group_map[t.id] = {"Finans": "finans"}
    migration = SsoGroupMigration(world, idp)
    assert await migration.reconcile(live.id, "acme") == ["SSO grup eşlemesi taşındı: 1 değer"]
    assert idp.migrated == [("acme", SsoLink(Protocol.SAML, "Group"), {"Finans": "finans"})]
    assert live.id not in world.sso_legacy_group_map and world.audit[-1][1] == "sso.groups_migrated"
    assert await migration.reconcile(draft.id, "globex") == ["SSO grup eşlemesi taşınamadı (SSO canlı değil): 1 kural"]
    assert world.sso_legacy_group_map[draft.id] == {"Finans": "finans"}
    assert await migration.reconcile(none.id, "initech") == []
