import uuid
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.resource_access import Level
from modules.knowledge.contract import (
    Collection,
    access_level,
    acl_groups,
    can_view,
    clean_filename,
    require_level,
    search_groups,
)
from modules.knowledge.domain.collection import clean_name

T = uuid.uuid4()
NOW = datetime.now(UTC)


def _col(groups=()):
    return Collection(uuid.uuid4(), T, "İK", None, tuple(groups), NOW, NOW)


def _p(role, groups=()):
    return Principal(T, Actor.USER, "s", role, tuple(groups))


@pytest.mark.parametrize(("role", "user_groups", "col_groups", "visible"), [
    (Role.OWNER, (), ("hukuk",), True),
    (Role.ADMIN, (), ("hukuk",), True),
    (Role.MEMBER, (), (), True),                       # grupsuz = herkes
    (Role.MEMBER, ("ik",), ("hukuk",), False),
    (Role.MEMBER, ("ik", "hukuk"), ("hukuk",), True),
])
def test_visibility(role, user_groups, col_groups, visible):
    assert can_view(_p(role, user_groups), _col(col_groups)) is visible


def _levels(allowed=(), view=(), edit=(), delete=()):
    return replace(_col(allowed), view_groups=tuple(view), edit_groups=tuple(edit), delete_groups=tuple(delete))


@pytest.mark.parametrize(("role", "groups", "expected"), [
    (Role.MEMBER, ("satis",), None),                   # grup dışı
    (Role.MEMBER, ("finans",), Level.USE),
    (Role.MEMBER, ("denetim",), Level.VIEW),           # görür kullanmayı kapsar
    (Role.MEMBER, ("finans", "finans/yonetim"), Level.EDIT),
    (Role.MEMBER, ("kurul",), Level.DELETE),
    (Role.ADMIN, (), Level.EDIT),                      # modül izni (manage) bütün koleksiyonları kapsar
    (Role.ADMIN, ("kurul",), Level.DELETE),            # kaynak bağı ek yetki verir, eksiltmez
])
def test_access_level_table(role, groups, expected):
    col = _levels(("finans",), ("denetim",), ("finans/yonetim",), ("kurul",))
    assert access_level(_p(role, groups), col) == expected


def test_delete_permission_alone_sees_but_does_not_edit():
    """Karar 10 (TL 2026-11-21): modül silme izni düzenleme vermez; bütün koleksiyonları görür, kalıcı silme ayrıca."""
    deleter = Principal(T, Actor.USER, "s", Role.MEMBER, (), permissions=frozenset({"knowledge.collections.delete"}))
    col = _levels(("finans",), ("denetim",), ("finans/yonetim",), ("kurul",))
    assert access_level(deleter, col) == Level.VIEW
    with pytest.raises(AppError) as e:
        require_level(deleter, col, Level.EDIT)
    assert e.value.status == 403


def test_require_level_hides_then_forbids_and_acl_is_union():
    col = _levels(("finans",), ("denetim",), ("finans/yonetim",))
    with pytest.raises(AppError) as e:
        require_level(_p(Role.MEMBER, ("satis",)), col, Level.VIEW)
    assert e.value.status == 404
    with pytest.raises(AppError) as e:
        require_level(_p(Role.MEMBER, ("finans",)), col, Level.VIEW)
    assert (e.value.status, e.value.code) == (403, "forbidden")
    assert require_level(_p(Role.MEMBER, ("denetim",)), col, Level.VIEW) is col
    assert acl_groups(col) == ("finans", "denetim", "finans/yonetim")
    assert acl_groups(_levels((), ("denetim",))) == ()          # kullanır boş: herkes
    assert search_groups(_p(Role.MEMBER, ("denetim",)), col) == ("denetim",)
    assert set(search_groups(_p(Role.ADMIN), col)) == {"finans", "denetim", "finans/yonetim"}


def test_name_is_normalized_and_bounded():
    assert clean_name("  Sözleşmeler   2024 ") == "Sözleşmeler 2024"
    with pytest.raises(AppError):
        clean_name("   ")
    with pytest.raises(AppError):
        clean_name("x" * 81)


@pytest.mark.parametrize(("raw", "clean"), [
    ("../../etc/passwd", "passwd"),
    ("C:\\Users\\ali\\Rapor.pdf", "Rapor.pdf"),
    ("sözleşme\x00\x1f.pdf", "sözleşme.pdf"),
])
def test_filename_strips_path_and_control_chars(raw, clean):
    assert clean_filename(raw) == clean


def test_long_filename_keeps_extension():
    name = clean_filename("a" * 300 + ".pdf")
    assert len(name) == 200 and name.endswith(".pdf")
