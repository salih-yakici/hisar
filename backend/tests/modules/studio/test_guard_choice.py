"""KS adım 12: asistan tanımında koruma profili (`guard_profile`) ve anlamsal denetim (`semantic_guard`, K1).
Varsayılanda sözlükte yok (kayıtlı tanımların parmak izi değişmez); profil bu kurumda olmalı (başka kurumun profili
404 `guard_profile_not_found`); taban anlamsal kategori zorluyorken anlamsal denetim kapatılamaz (409
`guard_semantic_required`). Şablon taşımaz, dışa aktarma yazmaz, şablon güncellemesi kurumun seçimini korur.
KYR adım 6: "Koruma kapalı" (`guard_enabled`) aynı kurallarla; kapalıyken profil seçilemez (422), tabanın anlamsal
kilidi engellemez; yetki asistanınki (TL "Asistan yetkisi yeter"), değişiklik `assistant.updated` kaydına girer."""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm
from modules.guard.ports import FloorRecord
from modules.studio.contract import Definition, fingerprint
from modules.studio.domain.template_rules import parse_template
from modules.studio.domain.template_update import apply_template
from modules.studio.services.checks import check_guard
from modules.studio.services.definitions import AssistantDefinitionsService
from tests.contracts.guard.fakes import FakeGuardProfiles, GuardStore
from tests.contracts.world import FakeWorld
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



def test_protection_off_is_stored_only_when_off_and_survives_template_update():
    old = Definition.from_dict(STORED)
    assert old.guard_enabled is True and "guard_enabled" not in old.to_dict()
    assert fingerprint(old, [COLLECTION]) == STORED_FINGERPRINT                 # varsayılan saklanmaz
    off = Definition.from_dict({**STORED, "guard_enabled": False})
    assert off.to_dict()["guard_enabled"] is False and Definition.from_dict(off.to_dict()) == off
    assert off.validated(6) == off
    assert Definition.from_dict({**STORED, "guard_enabled": None}).guard_enabled is True       # boş → açık
    with pytest.raises(AppError) as e:
        parse_template({**RAW, "guard_enabled": False}, max_tools=6, known_skills=set())
    assert (e.value.code, e.value.status) == ("template_invalid", 422)
    template = parse_template(RAW, max_tools=6, known_skills=set()).definition
    assert apply_template(off, template, frozenset()).guard_enabled is False


async def test_protection_off_rejects_a_profile_and_ignores_the_floor_semantic_lock():
    store, acme, now = GuardStore(), uuid4(), datetime.now(UTC)
    store.floors[acme] = FloorRecord({"input": {"threat": "block"}}, now, None)
    with pytest.raises(AppError) as e:
        await _check(store, acme, Definition.from_dict({**STORED, "guard_enabled": False, "guard_profile": PROFILE}))
    assert (e.value.code, e.value.status, e.value.message) == (
        "validation_error", 422, "Koruma kapalı asistanda profil seçilemez.")
    off = Definition.from_dict({**STORED, "guard_enabled": False, "semantic_guard": False})
    await _check(store, acme, off)
    with pytest.raises(AppError) as e:          # kapalı → açık: kayıtlı `semantic_guard: false` yeniden denetlenir
        await _check(store, acme, Definition.from_dict({**STORED, "semantic_guard": False}), off)
    assert e.value.code == "guard_semantic_required"
    await _check(store, acme, Definition.from_dict(STORED), off)                       # anlamsal açık: geçer


def _person(tenant, *perms: Perm) -> Principal:
    return Principal(tenant, Actor.USER, "kc-ozel", Role.MEMBER, permissions=frozenset(p.value for p in perms))


async def test_assistant_permission_alone_turns_protection_off_and_is_audited():
    """TL "Asistan yetkisi yeter": koruma izni olmayan, asistan izni olan özel rol kapatabilir; asistan izni olmayan
    403 (bugünkü kural); değişiklik `assistant.updated` denetim kaydına yazılır."""
    world = FakeWorld()
    acme = world.add_tenant("acme").id
    svc = AssistantDefinitionsService(world, {})
    editor = _person(acme, Perm.ASSISTANTS_MANAGE)
    assert not any(editor.can(p) for p in (Perm.GUARDRAILS_MANAGE, Perm.GUARDRAILS_FLOOR))
    off = Definition.from_dict({**STORED, "guard_enabled": False})
    created = await svc.create(editor, None, "Jira", [], None, None, off)
    updated = await svc.update(editor, created.id, "Jira", None, off, [])
    assert updated.definition.guard_enabled is False
    flags = [(a, r, d["guard_enabled"]) for _, a, r, d in world.audit if a.startswith("assistant.")]
    assert flags == [("assistant.created", str(created.id), False), ("assistant.updated", str(created.id), False)]
    await svc.update(editor, created.id, "Jira", None, Definition.from_dict(STORED), [])
    assert world.audit[-1][1:3] == ("assistant.updated", str(created.id)) and world.audit[-1][3]["guard_enabled"]
    with pytest.raises(AppError) as e:
        await svc.update(_person(acme, Perm.ASSISTANTS_PUBLISH), created.id, "Jira", None,
                         Definition.from_dict(STORED), [])
    assert (e.value.code, e.value.status) == ("forbidden", 403)
