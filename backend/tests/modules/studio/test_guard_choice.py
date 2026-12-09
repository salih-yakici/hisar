"""KS adım 12: asistan tanımında koruma profili (`guard_profile`) ve anlamsal denetim (`semantic_guard`, K1).
Varsayılanda sözlükte yok (kayıtlı tanımların parmak izi değişmez); profil bu kurumda olmalı (başka kurumun profili
404 `guard_profile_not_found`); taban anlamsal kategori zorluyorken anlamsal denetim kapatılamaz (409
`guard_semantic_required`). Şablon taşımaz, dışa aktarma yazmaz, şablon güncellemesi kurumun seçimini korur."""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.guard.ports import FloorRecord
from modules.studio.contract import Definition, fingerprint
from modules.studio.domain.template_rules import parse_template
from modules.studio.domain.template_update import apply_template
from modules.studio.services.checks import check_guard
from tests.contracts.guard.fakes import FakeGuardProfiles, GuardStore
from tests.modules.studio.test_retrieval_mode import COLLECTION, STORED, STORED_FINGERPRINT
from tests.modules.studio.test_sampling import RAW

PROFILE = "8a6f3f3e-6c5c-4d3a-9b1e-2f0b4b5c6d7e"


def test_defaults_stay_out_of_the_dict_and_fingerprint():
    old = Definition.from_dict(STORED)
    assert (old.guard_profile, old.semantic_guard) == (None, True)
    assert "guard_profile" not in old.to_dict() and "semantic_guard" not in old.to_dict()
    assert fingerprint(old, [COLLECTION]) == STORED_FINGERPRINT
    chosen = Definition.from_dict({**STORED, "guard_profile": PROFILE, "semantic_guard": False})
    assert chosen.to_dict()["guard_profile"] == PROFILE and chosen.to_dict()["semantic_guard"] is False
    assert Definition.from_dict(chosen.to_dict()) == chosen
    assert chosen.validated(6) == chosen                              # doğrulama alanları korur
    assert Definition.from_dict({**STORED, "semantic_guard": None}).semantic_guard is True     # boş → açık


def test_template_carries_no_guard_choice_and_update_keeps_it():
    for extra in ({"guard_profile": PROFILE}, {"semantic_guard": False}):
        with pytest.raises(AppError) as e:
            parse_template({**RAW, **extra}, max_tools=6, known_skills=set())
        assert e.value.code == "template_invalid"
    template = parse_template({**RAW, "guard_profile": None}, max_tools=6, known_skills=set()).definition
    mine = Definition.from_dict({**STORED, "guard_profile": PROFILE, "semantic_guard": False})
    updated = apply_template(mine, template, frozenset())
    assert (updated.guard_profile, updated.semantic_guard) == (PROFILE, False)


class _Unit:
    def __init__(self, store: GuardStore) -> None:
        self.guard_reader = FakeGuardProfiles(store)


async def _check(store: GuardStore, tenant, definition: Definition, previous: Definition | None = None) -> None:
    await check_guard(_Unit(store), tenant, definition, previous)    # type: ignore[arg-type]


async def test_profile_must_belong_to_the_tenant_and_floor_locks_semantic():
    from modules.guard.ports import ProfileRecord
    store, acme, globex = GuardStore(), uuid4(), uuid4()
    now = datetime.now(UTC)
    mine, theirs = uuid4(), uuid4()
    store.profiles[mine] = (acme, ProfileRecord(mine, "Benim", False, {}, now, now, None))
    store.profiles[theirs] = (globex, ProfileRecord(theirs, "Onların", False, {}, now, now, None))
    await _check(store, acme, Definition.from_dict({**STORED, "guard_profile": str(mine), "semantic_guard": False}))
    for bad, code in ((str(theirs), "guard_profile_not_found"), (str(uuid4()), "guard_profile_not_found"),
                      ("profil", "validation_error")):
        with pytest.raises(AppError) as e:
            await _check(store, acme, Definition.from_dict({**STORED, "guard_profile": bad}))
        assert e.value.code == code
    store.floors[acme] = FloorRecord({"input": {"threat": "block"}, "output": {"hate": "flag"}}, now, None)
    await _check(store, acme, Definition.from_dict(STORED))         # anahtar açıkken taban sorun değil
    with pytest.raises(AppError) as e:
        await _check(store, acme, Definition.from_dict({**STORED, "semantic_guard": False}))
    assert (e.value.code, e.value.status) == ("guard_semantic_required", 409)
    assert [d["issue"] for d in e.value.details] == ["hate", "threat"]
    await _check(store, globex, Definition.from_dict({**STORED, "semantic_guard": False}))   # öteki kurumun tabanı yok


async def test_only_changed_guard_fields_are_checked_against_the_saved_draft():
    """KS inceleme madde 9: silinmiş profil ve sonradan anlamsal isteyen taban, değişmeyen alanı reddetmez; değişen alan
    (yeni profil, anlamsalın kapatılması) yine denetlenir."""
    store, acme, now = GuardStore(), uuid4(), datetime.now(UTC)
    store.floors[acme] = FloorRecord({"input": {"threat": "block"}}, now, None)
    saved = Definition.from_dict({**STORED, "guard_profile": str(uuid4()), "semantic_guard": False})   # yetim, kapalı
    await _check(store, acme, saved, saved)
    with pytest.raises(AppError) as e:
        await _check(store, acme, Definition.from_dict({**saved.to_dict(), "guard_profile": str(uuid4())}), saved)
    assert e.value.code == "guard_profile_not_found"
    on = Definition.from_dict({**STORED, "semantic_guard": True})
    with pytest.raises(AppError) as e:
        await _check(store, acme, Definition.from_dict({**STORED, "semantic_guard": False}), on)
    assert e.value.code == "guard_semantic_required"

