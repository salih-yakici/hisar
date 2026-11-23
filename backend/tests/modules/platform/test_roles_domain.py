"""YT2 K2, K4, K6: kurum rolü kuralları saf — yetki yükseltme yasağı, sistem rolü kilidi, kendi erişimi, sınırlar."""
import uuid

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.platform.domain.roles import (
    TenantRole,
    check_permissions,
    check_role_text,
    custom_role_name,
    is_role,
    require_can_change_group,
    require_can_define,
    require_can_grant_to_user,
    require_can_view,
    require_group_capacity,
    require_mutable,
    require_role_capacity,
)

T = uuid.uuid4()


def _actor(role: Role, subject: str = "kc-me", extra: frozenset[str] = frozenset()) -> Principal:
    return Principal(T, Actor.USER, subject, role, permissions=permissions_for_role(role.value) | extra)


def _code(fn, *args) -> str:
    with pytest.raises(AppError) as exc:
        fn(*args)
    return exc.value.code


def test_custom_role_name_has_own_namespace():
    assert custom_role_name("finans-okur") == "rol:k-finans-okur"
    assert TenantRole("rol:k-finans-okur").key == "finans-okur" and not TenantRole("rol:k-x").system
    assert TenantRole("rol:owner").system and TenantRole("rol:owner").key == "owner"
    assert is_role("rol:member") and is_role("rol:k-a") and not is_role(Perm.CHAT_USE.value)
    for bad in ("", "Finans", "a_b", "-a", "a-", "x" * 41, "rol:owner"):
        assert _code(custom_role_name, bad) == "validation_error", bad


def test_role_text_is_trimmed_and_bounded():
    assert check_role_text("  Finans  ", " okur ") == ("Finans", "okur")
    assert _code(check_role_text, " ", "") == "validation_error"
    assert _code(check_role_text, "x" * 81, "") == "validation_error"


def test_permissions_only_from_catalog_and_within_limit():
    assert check_permissions([Perm.CHAT_USE.value, Perm.CHAT_USE.value], 5) == {Perm.CHAT_USE.value}
    assert _code(check_permissions, ["rol:admin"], 5) == "validation_error"           # rol içinde rol yok (K2)
    assert _code(check_permissions, [p.value for p in list(Perm)[:3]], 2) == "role_permission_limit"


def test_system_roles_are_locked():
    assert _code(require_mutable, TenantRole("rol:admin")) == "system_role_locked"
    require_mutable(TenantRole("rol:k-finans"))


def test_only_owner_defines_roles_by_default_and_never_beyond_own_permissions():
    """K3 varsayılanı: rol tanımı sahipte; K4: kurum rolüyle `roles.manage` almış kişi de taşımadığı izni koyamaz."""
    require_can_define(_actor(Role.OWNER), {Perm.SSO_MANAGE.value})
    assert _code(require_can_define, _actor(Role.ADMIN), set()) == "forbidden"
    delegate = _actor(Role.MEMBER, extra=frozenset({Perm.ROLES_MANAGE.value}))
    require_can_define(delegate, {Perm.CHAT_USE.value})
    assert _code(require_can_define, delegate, {Perm.ASSISTANTS_MANAGE.value}) == "permission_not_held"


def test_granting_a_role_needs_its_permissions_and_not_self():
    admin = _actor(Role.ADMIN)
    require_can_grant_to_user(admin, "kc-other", {Perm.ASSISTANTS_MANAGE.value})
    assert _code(require_can_grant_to_user, admin, "kc-other", {Perm.SSO_MANAGE.value}) == "permission_not_held"
    assert _code(require_can_grant_to_user, admin, "kc-me", {Perm.CHAT_USE.value}) == "self_access_change"
    assert _code(require_can_grant_to_user, _actor(Role.MEMBER), "kc-other", set()) == "forbidden"


def test_implied_permissions_count_as_granted():
    """Rol `x.manage` taşıyorsa kapsadığı `x.view` de verilmiş olur: veren ikisini de taşımalı."""
    narrow = _actor(Role.MEMBER, extra=frozenset({Perm.USERS_MANAGE.value, Perm.ASSISTANTS_PUBLISH.value}))
    require_can_grant_to_user(narrow, "kc-other", {Perm.ASSISTANTS_PUBLISH.value})


def test_group_changes_need_group_permission_and_group_permissions():
    admin = _actor(Role.ADMIN)
    require_can_change_group(admin, {Perm.CHAT_USE.value})
    require_can_change_group(admin, set(), "kc-other")
    assert _code(require_can_change_group, admin, {Perm.TASK_LIMITS.value}) == "permission_not_held"
    assert _code(require_can_change_group, admin, set(), "kc-me") == "self_access_change"
    assert _code(require_can_change_group, _actor(Role.MEMBER), set()) == "forbidden"


def test_viewing_roles_is_admin_default():
    require_can_view(_actor(Role.ADMIN))
    assert _code(require_can_view, _actor(Role.MEMBER)) == "forbidden"


def test_limits():
    require_role_capacity(49, 50)
    assert _code(require_role_capacity, 50, 50) == "role_limit_reached"
    require_group_capacity(49, 50)
    assert _code(require_group_capacity, 50, 50) == "group_limit_reached"
