import uuid
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.knowledge.contract import Collection, can_view, clean_filename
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
