"""Asistan modül izinlerinin kademe karşılığı (YT3; karar 10, TL 2026-11-21: silme izni düzenleme vermez)."""
import uuid
from dataclasses import dataclass

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.resource_access import Grants, Level
from modules.studio.contract import access_level, module_level, require_level

T = uuid.uuid4()


@dataclass(frozen=True)
class _A:
    grants: Grants


def _p(*perms: str, groups=()):
    return Principal(T, Actor.USER, "s", Role.MEMBER, tuple(groups), permissions=frozenset(perms))


@pytest.mark.parametrize(("perms", "expected"), [
    ((), None),
    (("content.view_all",), Level.USE),
    (("studio.assistants.publish",), Level.VIEW),
    (("studio.assistants.delete",), Level.VIEW),                 # görür; kalıcı silme servis kapısında ayrıca
    (("studio.assistants.manage",), Level.EDIT),
    (("studio.assistants.manage", "studio.assistants.delete"), Level.EDIT),
])
def test_module_level(perms, expected):
    assert module_level(_p(*perms)) == expected


def test_delete_permission_cannot_edit_but_resource_delete_level_can():
    restricted = _A(Grants(("finans",), (), (), ("kurul",)))
    with pytest.raises(AppError) as e:
        require_level(_p("studio.assistants.delete"), restricted, Level.EDIT)
    assert e.value.status == 403
    assert access_level(_p(groups=("kurul",)), restricted) == Level.DELETE    # kaynakta siler düzenlemeyi kapsar
