"""evaluation `Comparison.changed_settings` (IAK sürüm 3; ANAYASA §9 sözleşme testi), sahteye ve Postgres'e karşı.

Kullanıcı tarafı (yan yana sonuç ekranı) şuna dayanır:
- yan yana koşuda iki kol arasında değişen ayarların yalnızca adı gelir; taban kayıtlı taslak, test ya da yayın olabilir;
- ayrı koşularda, tanımı görmeye yetmeyen kademede ve kollardan birinin tanımı okunamayınca None (boş liste "fark yok"
  demektir); kademe yetmiyorsa tanım hiç okunmaz ve yanıtın geri kalanı değişmez;
- tanımın metni ve değerleri yanıta, loga ve denetim kaydına girmez.
"""
from __future__ import annotations

import logging
from dataclasses import replace
from uuid import uuid4

import pytest

from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants
from modules.evaluation.contract import EvalTarget, RunActor, RunStatus
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter
from modules.studio.contract import Delegate, FieldType, OutcomeField, OutcomeSchema
from tests.contracts.conversations.support import sql
from tests.contracts.evaluation.test_evaluations import _fails, ev  # noqa: F401  (aynı fikstür)
from tests.contracts.evaluation.test_side_by_side import CASES, Probe, _arms, _ready, _runner
from tests.contracts.studio.support import DEF

BASE_TEXT, FORM_TEXT, WHEN_TEXT = "turkuaz-taban", "lacivert-form", "eflatun-ne-zaman"
SAVED = replace(DEF, system_prompt=BASE_TEXT)
FORM = replace(SAVED, system_prompt=FORM_TEXT, guard_enabled=False, delegates=(Delegate("ik", WHEN_TEXT),),
               outcome=OutcomeSchema(True, "Sonuç", (OutcomeField("mor_alan", FieldType.TEXT, "açıklama"),)))
NAMES = ["delegates", "guard_enabled", "outcome", "system_prompt"]


async def _finished(ev, assistant, base="draft", draft=(FORM, [])):  # noqa: F811
    run = await ev.svc.start(ev.side.actor(), assistant.id, draft=draft, base=base)
    assert await _runner(ev.side, Probe()).execute(ev.side.acme, run.id) is RunStatus.DONE
    form, taban = await _arms(ev.side, run.id)
    return taban, form


def _viewer(ev, *groups: str) -> Principal:  # noqa: F811
    perms = frozenset(p.value for p in (Perm.EVALUATION_VIEW, Perm.ASSISTANTS_VIEW))
    return Principal(ev.side.acme, Actor.USER, "kc-acme", Role.MEMBER, groups, perms)


@pytest.mark.parametrize("base", ["draft", "test", "production"])
async def test_names_for_each_base_and_nothing_else_leaks(ev, base, caplog):  # noqa: F811
    side, owner = ev.side, ev.side.actor()
    a = await _ready(ev, definition=SAVED, publish=True)
    with caplog.at_level(logging.DEBUG, logger="hisar"):
        logging.getLogger("hisar.eval").debug("test.probe")               # yakalama gerçekten açık mı
        old, new = await _finished(ev, a, base, (FORM, [side.collection]))
        c = await ev.svc.compare(owner, a.id, old.id, new.id)
    assert c.changed_settings == [*NAMES, "collections"]
    assert (await ev.svc.compare(owner, a.id, new.id, old.id)).changed_settings == c.changed_settings
    logged = " ".join(str(r.__dict__) for r in caplog.records if r.name.startswith("hisar"))
    assert "test.probe" in logged
    if side.fake:
        details = str([d for t, _, _, d in side.world.audit if t == side.acme])
    else:
        details = str([r.detail for r in await sql(side, side.acme, "SELECT detail FROM audit_log WHERE tenant_id = :t")])
    assert str(new.id) in details
    for text in (BASE_TEXT, FORM_TEXT, WHEN_TEXT, "mor_alan"):
        assert text not in repr(c) and text not in logged and text not in details


async def test_separate_runs_have_no_list(ev):  # noqa: F811
    a = await _ready(ev, definition=SAVED)
    first, _ = await _finished(ev, a)
    _, second = await _finished(ev, a)
    c = await ev.svc.compare(ev.side.actor(), a.id, first.id, second.id)
    assert (c.side_by_side, c.changed_settings) == (False, None)


async def test_only_who_can_see_the_definition_gets_names(ev, monkeypatch):  # noqa: F811
    side = ev.side
    a = await _ready(ev, definition=SAVED, publish=True)
    async with side.scope(side.acme) as uow:
        await uow.assistants.set_access(a.id, Grants(view=("kalite",)))                # kullanır listesi boş: herkes
    old, new = await _finished(ev, a, "production")
    seen = await ev.svc.compare(_viewer(ev, "kalite"), a.id, old.id, new.id)
    assert seen.changed_settings == NAMES

    async def unread(*_):
        raise AssertionError("kademe yetmezken tanım okundu")
    monkeypatch.setattr(AssistantFactsAdapter, "version_definition", unread)
    used = await ev.svc.compare(_viewer(ev), a.id, old.id, new.id)
    assert used == replace(seen, changed_settings=None) and used.side_by_side


@pytest.mark.parametrize("version", [9, None])                                         # olmayan sürüm; kopyasız taslak
async def test_unreadable_definition_is_not_an_empty_list(ev, version):  # noqa: F811
    side = ev.side
    a = await _ready(ev, definition=SAVED)
    copy = {"definition": FORM.to_dict(), "collection_ids": []}
    async with side.scope(side.acme) as uow:
        cases, actor = await uow.evals.cases(a.id), RunActor("kc-acme", "owner", ())
        form = await uow.evals.create_run(a.id, actor, cases, copy, "f")
        base = await uow.evals.create_run(a.id, actor, cases, None, "t", EvalTarget.PRODUCTION, version, 1, form)
        for run in (form, base):
            await uow.evals.set_status(run, RunStatus.DONE)
    for x, y in ((base, form), (form, base)):
        c = await ev.svc.compare(side.actor(), a.id, x, y)
        assert c.side_by_side and c.changed_settings is None


async def test_same_effective_write_set_is_an_empty_list(ev):  # noqa: F811
    """Saklanış farklı (parmak izi başka) ama etkin yazma kümesi aynı: koşu başlar, liste boştur."""
    saved = replace(SAVED, mcp=("crm",), mcp_write=True)
    a = await _ready(ev, definition=saved)
    old, new = await _finished(ev, a, draft=(replace(saved, mcp_write_connections=("crm",)), []))
    c = await ev.svc.compare(ev.side.actor(), a.id, old.id, new.id)
    assert (c.same_settings, c.changed_settings) == (False, [])


async def test_estimate_hides_assistants_the_person_cannot_use(ev):  # noqa: F811
    a = await _ready(ev)
    async with ev.side.scope(ev.side.acme) as uow:
        await uow.assistants.set_access(a.id, Grants(allowed=("ik",)))
    for hidden in (a.id, uuid4()):
        await _fails(ev.svc.estimate(_viewer(ev), hidden, 1), ("assistant_not_found", 404))
    assert (await ev.svc.estimate(_viewer(ev, "ik"), a.id, 1)).questions == len(CASES)
