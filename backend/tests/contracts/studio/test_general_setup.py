"""studio sözleşmesi: kurumun ilk kurulumu, genel asistanın adı ve simgesi (IKK, ANAYASA §9 — sahte ve Postgres).

Kurulum tek koşullu yazımdır: iki yöneticiden ilkinin metni kalır, ikinci 409 alır (satır yokken de). Hatırlatma
(`reminder`) yalnızca ad ya da talimat gerçekten değişince kapanır. Gönderilmeyen talimat değişmez, boş metin
boşaltır. Denetim kaydında ad ve metin yok."""
import asyncio

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.studio.contract import GeneralAssistant, GeneralAssistantSettings, GeneralSetupState, GeneralSwitch
from modules.studio.services.settings import GeneralAssistantService

PENDING, REMINDER, DONE = GeneralSetupState.PENDING, GeneralSetupState.REMINDER, GeneralSetupState.DONE
DEFAULT = GeneralAssistantSettings().instructions


@pytest.fixture
async def setup(scope):
    """(servis, sahip, durum yazıcı); kurumun ayar satırı başta ve sonda yok."""
    async def write(sql: str, **params) -> None:
        async with tenant_session(scope.sessions, scope.acme) as s:
            await s.execute(text(sql), {"t": scope.acme, **params})

    async def forget() -> None:
        if scope.fake:
            scope.world.__dict__.get("general_assistant", {}).pop(scope.acme, None)
        else:
            await write("DELETE FROM tenant_general_assistant WHERE tenant_id = :t")

    async def remind(instructions: str = DEFAULT) -> None:
        if scope.fake:
            scope.world.__dict__.setdefault("general_assistant", {})[scope.acme] = GeneralAssistantSettings(
                instructions=instructions, setup_state=REMINDER)
        else:
            await write("INSERT INTO tenant_general_assistant (tenant_id, instructions, setup_state) "
                        "VALUES (:t, :i, 'reminder')", i=instructions)
    await forget()
    svc: GeneralAssistant = GeneralAssistantService(scope.scope)
    yield svc, scope.actor(subject=scope.subject()), remind
    await forget()


async def _audits(scope, action: str) -> list[dict]:
    if scope.fake:
        return [d for t, a, _r, d in scope.world.audit if t == scope.acme and a == action]
    async with tenant_session(scope.sessions, scope.acme) as s:
        return list((await s.execute(text("SELECT detail FROM audit_log WHERE tenant_id = :t AND action = :a "
                                          "ORDER BY id"), {"t": scope.acme, "a": action})).scalars())


async def test_setup_writes_once_and_touches_nothing_else(scope, setup):
    svc, owner, _ = setup
    assert (await svc.get(owner)).setup_state is PENDING                         # satırsız kurum
    before = await svc.save(owner, enabled=False, instructions="Eski", switches={GeneralSwitch.CHARTS: False})
    assert before.setup_state is PENDING                                         # ayar kaydı kurulumu bitirmez
    saved = await svc.complete_setup(owner, name="  Ada   Asistan ", instructions=" Gizli kimlik ", avatar="orbit-teal")
    assert (saved.name, saved.instructions, saved.avatar, saved.setup_state) == (
        "Ada Asistan", "Gizli kimlik", "preset:orbit-teal", DONE)
    assert (saved.enabled, saved.switches(), saved.changed_by) == (False, before.switches(), scope.email())
    with pytest.raises(AppError) as e:
        await svc.complete_setup(owner, name="İkinci", instructions="Başka")
    assert (e.value.code, e.value.status) == ("general_setup_done", 409)
    assert await svc.get(owner) == saved                                         # ikincinin metni yazılmadı
    assert (await svc.get(scope.actor(scope.globex))).name is None               # kurum başına
    detail = (await _audits(scope, "general_assistant.setup_completed"))[-1]
    assert (detail["name"], detail["instructions"], detail["setup_state"]) == (True, True, "done")
    assert not {"Gizli", "Ada", "orbit"} & set(str(detail).replace("'", " ").split())


async def test_two_admins_without_a_row_only_first_wins(scope, setup):
    svc, owner, _ = setup
    results = await asyncio.gather(*(svc.complete_setup(owner, name=f"Ad {i}", instructions=f"Metin {i}")
                                     for i in range(2)), return_exceptions=True)
    won = [r for r in results if isinstance(r, GeneralAssistantSettings)]
    lost = [r for r in results if isinstance(r, AppError)]
    assert (len(won), [e.code for e in lost]) == (1, ["general_setup_done"])
    assert await svc.get(owner) == won[0]


@pytest.mark.parametrize("change", [{"instructions": "Yeni metin"}, {"instructions": ""},
                                    {"instructions": None, "identity": {"name": "Ada"}}])
async def test_reminder_closes_when_text_or_name_changes(setup, change):
    svc, owner, remind = setup
    await remind()
    assert (await svc.save(owner, enabled=True, **change)).setup_state is DONE


async def test_reminder_stays_without_a_real_change_and_setup_closes_it(setup):
    svc, owner, remind = setup
    await remind()
    for change in ({"instructions": DEFAULT}, {"instructions": None, "switches": {GeneralSwitch.CHARTS: False}},
                   {"instructions": None, "identity": {"avatar": "cpu-purple"}},
                   {"instructions": None, "identity": {"name": None}}):
        assert (await svc.save(owner, enabled=True, **change)).setup_state is REMINDER, change
    saved = await svc.complete_setup(owner, name="Ada", instructions="Metin")
    assert (saved.setup_state, saved.avatar) == (DONE, "preset:cpu-purple")      # gönderilmeyen simge korunur


async def test_omitted_fields_stay_and_null_clears(setup):
    svc, owner, _ = setup
    named = await svc.save(owner, enabled=True, instructions=None, identity={"name": "Ada", "avatar": "spark-navy"})
    assert (named.name, named.avatar, named.instructions) == ("Ada", "preset:spark-navy", DEFAULT)   # satırsızken
    own = await svc.save(owner, enabled=True, instructions="Resmi yaz.")
    assert (own.name, own.avatar) == ("Ada", "preset:spark-navy")
    renamed = await svc.save(owner, enabled=True, instructions=None, identity={"name": "Bilge"})
    assert (renamed.name, renamed.instructions, renamed.avatar) == ("Bilge", "Resmi yaz.", "preset:spark-navy")
    cleared = await svc.save(owner, enabled=True, instructions="", identity={"name": None, "avatar": None})
    assert (cleared.name, cleared.avatar, cleared.instructions) == (None, None, "")
    assert "Bilge" not in str(renamed.switches())


@pytest.mark.parametrize(("name", "code"), [("", "validation_error"), ("   ", "validation_error"),
                                            ("a" * 41, "validation_error"), ("Ad\u202emin", "validation_error"),
                                            ("A\u200bda", "validation_error"), ("A\x00da", "validation_error")])
async def test_bad_names_are_rejected_everywhere(setup, name, code):
    svc, owner, _ = setup
    for call in (svc.complete_setup(owner, name=name, instructions="Metin"),
                 svc.save(owner, enabled=True, instructions=None, identity={"name": name})):
        with pytest.raises(AppError) as e:
            await call
        assert (e.value.code, e.value.status) == (code, 422)
    assert await svc.get(owner) == GeneralAssistantSettings()


async def test_blank_text_bad_avatar_and_permission(scope, setup):
    svc, owner, _ = setup
    member = scope.actor(role=Role.MEMBER, subject="kc-uye")
    for actor, body, expected in (
            (owner, {"name": "Ada", "instructions": " \n "}, ("validation_error", 422)),
            (owner, {"name": "Ada", "instructions": "x" * 4001}, ("validation_error", 422)),
            (owner, {"name": "Ada", "instructions": "x", "avatar": "upload"}, ("avatar_invalid", 422)),
            (member, {"name": "Ada", "instructions": "x"}, ("forbidden", 403))):
        with pytest.raises(AppError) as e:
            await svc.complete_setup(actor, **body)
        assert (e.value.code, e.value.status) == expected
    assert await svc.get(owner) == GeneralAssistantSettings()
