"""YT1 §6: üyeler aynı kimlikle kurum realm'ine taşınır; yedek silmeden önce; yeniden uygulanabilir; geri alma."""
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.platform.services.realm_migration import RealmMigration, portable
from tests.portal_api.fakes import FakeWorld


class FakeRealms:
    def __init__(self, providers=()):
        self.users: dict[tuple[str, str], dict] = {}
        self.roles: dict[str, str] = {}
        self.emails: list[str] = []
        self.ensured: list[str] = []
        self.providers = set(providers)

    async def ensure(self, slug, tenant_id, name):
        self.ensured.append(slug)
        return []

    async def identity_providers(self, slug):
        return self.providers

    async def has_user(self, slug, subject):
        return (slug, subject) in self.users

    async def import_user(self, slug, rep):
        assert (slug, rep["id"]) not in self.users
        self.users[(slug, rep["id"])] = rep

    async def effective_permissions(self, slug, subject):
        return permissions_for_role(self.roles.get(subject)) | getattr(self, "extra", {}).get(subject, frozenset())

    async def set_role(self, slug, subject, role):
        self.roles[subject] = role
        return True

    async def send_setup_email(self, slug, subject):
        if subject in getattr(self, "smtp_down", ()):
            raise AppError("smtp_unavailable", 502, "x")
        self.emails.append(subject)

    async def remove(self, slug, subject):
        self.users.pop((slug, subject), None)


class FakeLegacy:
    def __init__(self):
        self.users: dict[str, dict] = {}
        self.log: list[str] = []

    async def export_user(self, subject):
        return self.users.get(subject)

    async def delete_user(self, subject):
        self.log.append(f"delete:{subject}")
        self.users.pop(subject, None)

    async def restore_user(self, rep):
        self.users[rep["id"]] = rep


def _setup(providers=()):
    world, realms, legacy = FakeWorld(), FakeRealms(providers), FakeLegacy()
    t = world.add_tenant("acme")
    world.add_user(t, "kc-owner", role=Role.OWNER)
    world.add_user(t, "kc-member", role=Role.MEMBER)
    for sub in ("kc-owner", "kc-member"):
        legacy.users[sub] = {"id": sub, "username": f"{sub}@acme.test", "email": f"{sub}@acme.test",
                             "emailVerified": True, "enabled": True, "access": {"x": True},
                             "credentials": [{"type": "password"}], "federatedIdentities": []}
    return world, t, realms, legacy, RealmMigration(world, realms, legacy)


async def test_members_move_with_same_identity_role_and_setup_email():
    world, t, realms, legacy, m = _setup()
    backups = []

    def backup(entry):
        legacy.log.append(f"backup:{entry['user']['id']}")
        backups.append(entry)

    rep = await m.migrate(t.id, backup)
    assert (rep.moved, rep.already, rep.setup_emails) == (2, 0, 2) and realms.ensured == ["acme"]
    assert set(realms.users) == {("acme", "kc-owner"), ("acme", "kc-member")}          # kimlik aynı
    assert realms.roles == {"kc-owner": "owner", "kc-member": "member"} and legacy.users == {}
    assert legacy.log.index("backup:kc-owner") < legacy.log.index("delete:kc-owner")  # yedek silmeden önce
    assert "credentials" not in realms.users[("acme", "kc-owner")] and backups[0]["tenant"] == "acme"


async def test_rerun_skips_moved_and_reports_missing():
    world, t, realms, legacy, m = _setup()
    await m.migrate(t.id, lambda e: None)
    world.add_user(t, "kc-yok", role=Role.MEMBER)
    rep = await m.migrate(t.id, lambda e: None)
    assert (rep.moved, rep.already, rep.missing) == (0, 2, ["kc-yok"]) and len(realms.emails) == 2


async def test_federated_link_kept_only_if_provider_exists_and_skips_password_email():
    world, t, realms, legacy, m = _setup(providers={"acme-entra"})
    legacy.users["kc-member"]["federatedIdentities"] = [{"identityProvider": "acme-entra", "userId": "u1",
                                                         "userName": "m"}]
    legacy.users["kc-owner"]["federatedIdentities"] = [{"identityProvider": "yok", "userId": "u2"}]
    await m.migrate(t.id, lambda e: None)
    assert realms.users[("acme", "kc-member")]["federatedIdentities"][0]["identityProvider"] == "acme-entra"
    assert "federatedIdentities" not in realms.users[("acme", "kc-owner")]
    assert realms.emails == ["kc-owner"]


async def test_email_failure_does_not_stop_migration_and_is_reported_then_resent():
    """TL 2026-11-19: SMTP gönderemezse taşıma sürer; rapor kimlere gitmediğini söyler, sonra yeniden gönderilir."""
    world, t, realms, legacy, m = _setup()
    realms.smtp_down = {"kc-owner"}
    rep = await m.migrate(t.id, lambda e: None)
    assert (rep.moved, rep.setup_emails, rep.email_failed) == (2, 1, ["kc-owner@test"])
    assert set(realms.users) == {("acme", "kc-owner"), ("acme", "kc-member")} and realms.roles["kc-owner"] == "owner"
    realms.smtp_down = set()
    await m.resend_setup_email(t.id, "KC-OWNER@test ")
    assert realms.emails == ["kc-member", "kc-owner"]
    world.add_user(t, "kc-yok", role=Role.MEMBER)
    with pytest.raises(AppError) as e:                                   # taşınmamış üye
        await m.resend_setup_email(t.id, "kc-yok@test")
    assert e.value.status == 404


async def test_restore_puts_account_back_with_same_identity():
    world, t, realms, legacy, m = _setup()
    backups = []
    await m.migrate(t.id, backups.append)
    await m.restore(backups[0])
    sub = backups[0]["user"]["id"]
    assert sub in legacy.users and ("acme", sub) not in realms.users and "access" not in legacy.users[sub]


def test_portable_drops_secrets_and_roles():
    out = portable({"id": "1", "email": "a@b", "credentials": [1], "realmRoles": ["x"], "groups": ["g"]}, set())
    assert out == {"id": "1", "email": "a@b", "requiredActions": []}


async def test_role_projection_follows_keycloak_and_skips_unmigrated():
    from modules.platform.services.realm_migration import RoleProjection

    world, t, realms, legacy, m = _setup()
    world.add_user(t, "kc-eski", role=Role.ADMIN)                    # taşınmamış: Keycloak'ta sistem rolü yok

    async def system_roles(slug, order):
        assert order[0] == "owner"
        return dict(realms.roles)
    realms.system_roles = system_roles
    realms.roles = {"kc-owner": "owner", "kc-member": "admin"}         # rol Keycloak'ta değiştirilmiş
    gained = len(permissions_for_role("admin") - permissions_for_role("member"))
    changes = await RoleProjection(world, realms).reconcile(t.id, "acme")
    users = world.users[t.id]
    assert changes == ["rol: member → admin", f"izin: +{gained} -0"] and users["kc-member"].role is Role.ADMIN
    assert users["kc-member"].can(Perm.APPROVALS_REVIEW)
    assert users["kc-eski"].role is Role.ADMIN and users["kc-eski"].permissions is None     # dokunulmadı
    assert world.audit[-1][1] == "user.role_reconciled"
    assert await RoleProjection(world, realms).reconcile(t.id, "acme") == []


async def test_permission_projection_follows_tenant_roles():
    """Kurum rolüyle (YT2) gelen izin rol adı değişmeden izdüşüme geçer; kod izne bakar."""
    from modules.platform.services.realm_migration import RoleProjection

    world, t, realms, legacy, m = _setup()

    async def system_roles(slug, order):
        return {"kc-member": "member"}
    realms.system_roles = system_roles
    realms.roles = {"kc-member": "member"}
    realms.extra = {"kc-member": frozenset({Perm.ANALYTICS_VIEW.value})}
    assert await RoleProjection(world, realms).reconcile(t.id, "acme") == ["izin: +1 -0"]
    user = world.users[t.id]["kc-member"]
    assert user.role is Role.MEMBER and user.can(Perm.ANALYTICS_VIEW) and not user.can(Perm.USERS_VIEW)


async def test_live_sso_outside_realm_is_reported_for_reapproval():
    from modules.platform.domain.sso import Protocol, Provider, SsoConfig

    world, t, realms, legacy, m = _setup()
    assert (await m.migrate(t.id, lambda e: None)).sso_reapproval is False
    world.sso[t.id] = (SsoConfig(Protocol.OIDC, Provider.ENTRA, "https://idp.example/x", "c", False, "acme.com.tr",
                                 "t" * 24, None, "email", "groups", live=True), None)
    assert (await m.migrate(t.id, lambda e: None)).sso_reapproval is True
    realms.providers = {"sso-acme"}
    assert (await m.migrate(t.id, lambda e: None)).sso_reapproval is False
