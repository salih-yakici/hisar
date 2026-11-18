"""YT0 (ADR-092, ANAYASA §7.18): izin kataloğu tek kaynak; yetki rol adıyla değil izinle denetlenir; geçişte sistem
rollerinin varsayılanı bugünkü davranışla birebir aynı."""
import re
from pathlib import Path

from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import CATALOG, IMPLIES, SYSTEM_ROLES, Perm, expand, permissions_for_role, role_can

BACKEND = Path(__file__).resolve().parents[1]
CODE = [f for d in ("apps", "modules") for f in (BACKEND / d).rglob("*.py")]
# Rolün veri olarak kullanıldığı yerler (atama, kayıt, bildirim alıcısı) — yetki kararı değil
ROLE_DATA = re.compile(r"\.role\s+(?:in|not in|==|!=|is|is not)\s+\(?\s*Role\.")


def test_every_permission_is_described_and_has_system_defaults():
    assert set(CATALOG) == set(Perm)
    for perm, info in CATALOG.items():
        assert info.description and set(info.roles) <= set(SYSTEM_ROLES), perm
        assert re.fullmatch(r"[a-z_]+(\.[a-z_]+)+", perm.value), perm


def test_every_permission_is_used_in_code():
    text = "\n".join(f.read_text(encoding="utf-8") for f in CODE)
    unused = [p.name for p in Perm if f"Perm.{p.name}" not in text]
    assert not unused, f"katalogda olup kodda denetlenmeyen izin: {unused}"


def test_no_role_name_authorization_left():
    """Yetki `require(Perm…)` / `can(Perm…)` ile; `require_role` ve rol adı karşılaştırması geri gelmez."""
    bad = [f"{f.relative_to(BACKEND)}:{i}" for f in CODE for i, line in enumerate(f.read_text().splitlines(), 1)
           if "require_role(" in line or ROLE_DATA.search(line)]
    assert not bad, bad


def test_system_role_defaults_match_todays_behaviour():
    """Üye yalnızca kullanım / görme izinlerini alır (TL 2026-11-18); yönetim sahip ve yöneticide."""
    assert permissions_for_role("member") == {p.value for p in (
        Perm.CHAT_USE, Perm.ASSISTANTS_VIEW, Perm.COLLECTIONS_VIEW, Perm.CATALOG_VIEW, Perm.TASKS_CREATE,
        Perm.MEMORY_PERSONAL, Perm.VOICE_USE, Perm.CONNECTIONS_LINK)}
    owner_only = {p for p, i in CATALOG.items() if i.roles == ("owner",)}
    assert owner_only == {Perm.USERS_OWNER, Perm.SSO_MANAGE, Perm.ASSISTANTS_DELETE, Perm.INSIGHTS_MANAGE,
                          Perm.TASK_FULL_AUTONOMY, Perm.TASK_LIMITS}
    assert permissions_for_role("owner") == frozenset(p.value for p in Perm)


def test_principal_permissions_from_token_override_role():
    import uuid
    t = uuid.uuid4()
    member = Principal(t, Actor.USER, "u", Role.MEMBER)
    assert not member.can(Perm.ASSISTANTS_MANAGE)
    granted = Principal(t, Actor.USER, "u", Role.MEMBER, permissions=frozenset({Perm.ASSISTANTS_MANAGE.value}))
    assert granted.can(Perm.ASSISTANTS_MANAGE) and not granted.can(Perm.ASSISTANTS_PUBLISH)
    assert role_can(Role.ADMIN, Perm.APPROVALS_REVIEW) and not role_can("member", Perm.APPROVALS_REVIEW)


def test_manage_implies_view():
    """Yönetme okumayı kapsar: `x.manage` varsa ve `x.view` varsa bağ IMPLIES'ta (kurum rolü yalnızca yönetmeyi
    seçse de ekranı açılır)."""
    values = {p.value: p for p in Perm}
    for perm in Perm:
        head, _, verb = perm.value.rpartition(".")
        view = values.get(f"{head}.view")
        if verb == "manage" and view:
            assert view in IMPLIES.get(perm, ()), perm
    for perm, implied in IMPLIES.items():
        for other in implied:
            assert set(CATALOG[perm].roles) <= set(CATALOG[other].roles), (perm, other)


def test_expand_closes_over_implies_and_ignores_unknown():
    assert expand({Perm.TASK_FULL_AUTONOMY.value}) == {Perm.TASK_FULL_AUTONOMY.value, Perm.TASK_AUTONOMY.value}
    assert expand({"bilinmeyen.izin"}) == {"bilinmeyen.izin"}
