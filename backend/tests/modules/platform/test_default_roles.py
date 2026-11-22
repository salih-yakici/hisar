"""RS (TL 2026-11-21): hazır roller — tanım kuralları ve bir kez açılış (silinen / değiştirilen geri gelmez)."""
import re
from dataclasses import replace

import pytest

from hisar_core.permissions import ALL, Perm, expand
from modules.platform.domain.default_roles import (
    AUDITOR_EXCLUDED,
    AUDITOR_VIEWS,
    DEFAULT_ROLES,
    DEFAULT_ROLES_MARKER,
    plan_seed,
)
from modules.platform.domain.roles import ROLE_KEY_PATTERN, TenantRole
from modules.platform.services.realm_members import seed_default_roles
from tests.contracts.platform.fakes import FakeTenantRealms
from tests.portal_api.fakes import FakeWorld

WRITE = re.compile(r"\.(manage|create|delete|owner|publish|own|use|draft|autonomy|full_autonomy|limits|review|groups|"
                   r"personal|shared|manage_all)$")


def test_definitions_follow_catalog_and_rules():
    keys = [r.key for r in DEFAULT_ROLES]
    assert keys == ["asistan-tasarimcisi", "ses-editoru", "bilgi-tabani-yoneticisi", "entegrasyon-yoneticisi",
                    "kalite-sorumlusu", "gorev-operatoru", "denetci"]
    for role in DEFAULT_ROLES:
        assert role.permissions <= ALL and re.fullmatch(ROLE_KEY_PATTERN, role.key), role.name
        assert not role.system and role.display_name and len(role.description) <= 300
        assert Perm.CHAT_USE in role.permissions                                    # sohbet hepsinde
        granted = expand(role.permissions)
        assert not any(p.endswith(".delete") for p in granted), role.name           # kalıcı silme yok
        assert Perm.USERS_OWNER not in granted and Perm.TASK_FULL_AUTONOMY not in granted
        assert not any(p.endswith("view_all") for p in granted), role.name          # geniş içerik erişimi yok


def test_every_view_permission_is_decided_for_auditor():
    """Denetim önerisi: yeni `.view` izni denetçiye habersiz girmez — ya AUDITOR_VIEWS'a ya AUDITOR_EXCLUDED'a yazılır."""
    views = {p for p in Perm if p.value.endswith(".view")}
    assert views == set(AUDITOR_VIEWS) | AUDITOR_EXCLUDED and not set(AUDITOR_VIEWS) & AUDITOR_EXCLUDED


def test_plan_respects_tenant_limits():
    """Denetim bulgusu 1: açılış kurumun rol ve rol başına izin sınırlarını aşmaz; aynı adlıya dokunulmaz."""
    create, skipped = plan_seed(["rol:k-denetci", "rol:owner"], custom_count=48, roles_max=50, permissions_max=8)
    assert [r.key for r in create] == ["asistan-tasarimcisi", "ses-editoru"]
    assert dict(skipped) == {"rol:k-denetci": "exists", "rol:k-bilgi-tabani-yoneticisi": "role_limit_reached",
                             "rol:k-entegrasyon-yoneticisi": "role_limit_reached",
                             "rol:k-kalite-sorumlusu": "role_limit_reached",
                             "rol:k-gorev-operatoru": "role_limit_reached"}
    create, skipped = plan_seed([], custom_count=0, roles_max=50, permissions_max=7)
    assert ("rol:k-denetci", "role_permission_limit") in skipped and ("rol:k-asistan-tasarimcisi",
                                                                       "role_permission_limit") in skipped


def test_auditor_is_read_only():
    auditor = next(r for r in DEFAULT_ROLES if r.key == "denetci")
    writes = {p for p in auditor.permissions if WRITE.search(p)} - {Perm.CHAT_USE}
    assert writes == set() and {Perm.USERS_VIEW, Perm.ANALYTICS_VIEW, Perm.ROLES_VIEW} <= auditor.permissions


async def test_seed_once_keeps_tenant_changes_and_own_roles():
    world, realms = FakeWorld(), FakeTenantRealms()
    t = world.add_tenant("acme")
    own = TenantRole("rol:k-denetci", "Bizim denetçi", "", frozenset({Perm.USERS_VIEW.value}))
    realms.roles["acme"] = {own.name: own}                                       # aynı anahtarlı kurum rolü
    changes = await seed_default_roles(world, realms, t.id, "acme")
    assert len(changes) == 6 and realms.roles["acme"]["rol:k-denetci"] is own    # kurum rolüne dokunulmaz
    assert realms.markers["acme"][DEFAULT_ROLES_MARKER] == "1"
    audit = [a for a in world.audit if a[1] == "tenant.default_roles_seeded"]
    assert len(audit) == 1 and "rol:k-denetci" not in audit[0][3]["roles"]
    assert audit[0][3]["skipped"] == [{"role": "rol:k-denetci", "reason": "exists"}]

    del realms.roles["acme"]["rol:k-ses-editoru"]                                # kurum siler
    changed = replace(realms.roles["acme"]["rol:k-kalite-sorumlusu"], permissions=frozenset())
    realms.roles["acme"][changed.name] = changed                                 # kurum değiştirir
    assert await seed_default_roles(world, realms, t.id, "acme") == []           # eşitleme: geri gelmez, ezilmez
    assert "rol:k-ses-editoru" not in realms.roles["acme"]
    assert realms.roles["acme"]["rol:k-kalite-sorumlusu"].permissions == frozenset()
    assert len([a for a in world.audit if a[1] == "tenant.default_roles_seeded"]) == 1


async def test_seed_other_tenant_independent():
    world, realms = FakeWorld(), FakeTenantRealms()
    a, b = world.add_tenant("a1"), world.add_tenant("b2")
    await seed_default_roles(world, realms, a.id, "a1")
    assert len(await seed_default_roles(world, realms, b.id, "b2")) == 7


async def test_marker_written_after_audit_so_failure_retries(monkeypatch):
    """Denetim bulgusu 3: denetim kaydı yazılamazsa işaret yazılmaz; sonraki eşitleme kalanı tamamlar ve kaydeder."""
    from tests.contracts.platform import fakes
    world, realms = FakeWorld(), FakeTenantRealms()
    t = world.add_tenant("acme")
    original = fakes.FakeAudit.append

    async def failing(self, action, *a, **kw):
        raise RuntimeError("db")
    monkeypatch.setattr(fakes.FakeAudit, "append", failing)
    with pytest.raises(RuntimeError):
        await seed_default_roles(world, realms, t.id, "acme")
    assert DEFAULT_ROLES_MARKER not in realms.markers.get("acme", {}) and len(realms.roles["acme"]) == 7
    monkeypatch.setattr(fakes.FakeAudit, "append", original)
    assert await seed_default_roles(world, realms, t.id, "acme") == []            # roller var: yeniden açılmaz
    assert realms.markers["acme"][DEFAULT_ROLES_MARKER] == "1"
    [entry] = [a for a in world.audit if a[1] == "tenant.default_roles_seeded"]
    assert {x["reason"] for x in entry[3]["skipped"]} == {"exists"}               # kayıt yine düşer
