"""conversations `Conversations`: paylaşılan projede sohbet (PPY adım 9, ADR-110 Ek 1; ANAYASA §9 sözleşme testi,
kullanıcı tarafı: portal talimatı ve `shared` işaretini kurar, harness kişisel belleği buna göre kapatır —
`tests/modules/harness/test_shared_project.py`). Gerçek servisler sahte (`FakeWorld`) ve gerçek (`PgTenantScope`;
Postgres + RLS) bileşimle aynı testten geçer.

Portalın sohbet ve proje sayfaları şuna dayanır (security §5 şart 2.3, 2.5–2.7; denetmen §10 not 15):
- talimat giden her koşuda `shared` açıkça true ya da false: çağıran sahibi değilse, düzenleme yetkisi verilmiş biri
  varsa ya da metni son değiştiren sahibi değilse true. Düzenleyenin ayrılması, yetkisinin, hesabının ya da grubunun
  gitmesi işareti kaldırmaz; yalnızca sahibin talimatı değiştirmesi kaldırır;
- yetki her iletide yeniden okunur: erişim kalkınca ilk iletide `hisar_project` yok, yeniden paylaşılınca geri gelir;
- erişimi kalkan sohbet geçmişte kalır: proje kimliği ve adı boş, `project_lost` doğru; silinen projede ikisi de yok;
- cevap beklenirken erişim kalkarsa ya da proje silinirse başkasının sohbeti projesiz kaydedilir; kendi projesini
  silen 404 alır ve sohbeti yazılmaz;
- portalın ürettiği metadata harness'in kendi okuyucusundan (`run_context`) aynı talimat ve işaretle çıkar: alan adı
  bir tarafta değişirse bellek sessizce açık kalırdı.
"""
from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.resource_access import effective_groups
from modules.conversations.contract import GENERAL, ChatAnswer, ProjectShare, ShareLevel
from modules.conversations.services.project_shares import ProjectShareService
from modules.conversations.services.projects import ProjectService
from modules.harness.domain.assistant import ProjectInstructions as RunInstructions
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.run_context import run_context
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeGuardChecks, FakeStorageMasker
from tests.contracts.conversations.support import fails, made, make_side, set_team
from tests.contracts.conversations.test_conversations import _service
from tests.contracts.conversations.test_general_chat import general
from tests.contracts.conversations.test_project_shares import EDIT, EVERYONE, MISSING, VIEW, _limit, _share, _uid
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeRateLimiter

TEXT = "Cevapları madde madde ver."


@pytest.fixture(params=["sahte", "postgres"])
async def app(request):
    side = make_side(request)
    gw = FakeAssistantGateway(FakeApiKeyGateway())
    before = await set_team(side, "team-acme")
    try:
        async with general(side):
            yield SimpleNamespace(side=side, gw=gw, chats=_service(side, gw, FakeStorageMasker()),
                                  projects=ProjectService(side.scope, FakeGuardChecks()),
                                  shares=ProjectShareService(side.scope, FakeRateLimiter()))
    finally:
        await set_team(side, before)


async def _sent(app, who, conversation_id=None, project_id=None) -> tuple[object, dict | None]:
    """İleti gönderir: (sohbet kimliği, koşuya giden `hisar_project` ya da yoksa None)."""
    answer = await app.chats.ask(who, GENERAL, conversation_id, "Selam", project_id=project_id)
    return answer.conversation_id, app.gw.calls[-1]["metadata"].get("hisar_project")


async def _flag(app, who, conversation_id) -> bool:
    _, sent = await _sent(app, who, conversation_id)
    assert sent is not None and set(sent) == {"instructions", "shared"}
    return sent["shared"]


async def _seen(app, who, conversation_id) -> tuple[object, str | None, bool]:
    """Sohbetin geçmişteki proje bilgisi; liste ve ayrıntı aynı."""
    [listed] = [c for c in await app.chats.list(who, None) if c.id == conversation_id]
    one, _ = await app.chats.get(who, conversation_id)
    fields = (one.project_id, one.project_name, one.project_lost)
    assert (listed.project_id, listed.project_name, listed.project_lost) == fields
    return fields


async def test_shared_flag_is_always_sent(app):
    async with made(app.side) as m:
        owner, friend = await m.person(role=Role.ADMIN), await m.person(role=Role.MEMBER)
        project = await app.projects.create(owner, "Gizli bütçe", TEXT)
        chat, sent = await _sent(app, owner, project_id=project.id)
        assert sent == {"instructions": TEXT, "shared": False}
        friend_id = await _uid(app, friend)
        for shares, for_owner in (([EVERYONE], False), ([ProjectShare(VIEW, friend_id)], False),
                                  ([ProjectShare(EDIT, friend_id)], True),
                                  ([EVERYONE, ProjectShare(EDIT, friend_id)], True), ([], False)):
            await _share(app, owner, project.id, *shares)
            assert await _flag(app, owner, chat) is for_owner, shares
            if shares:                                                            # çağıran sahibi değil
                _, sent = await _sent(app, friend, project_id=project.id)
                assert sent == {"instructions": TEXT, "shared": True}
                call = repr(app.gw.calls[-1])
                assert not any(x in call for x in ("Gizli", owner.subject, str(project.id)))
        await _share(app, owner, project.id, ProjectShare(EDIT, friend_id))
        events = [e async for e in await app.chats.stream(friend, GENERAL, None, "Akış", project_id=project.id)]
        assert isinstance(events[-1], ChatAnswer)
        assert app.gw.calls[-1]["metadata"]["hisar_project"] == {"instructions": TEXT, "shared": True}
        await app.projects.update(friend, project.id, instructions="")            # boş talimat: işaret de yok
        for who, conversation in ((owner, chat), (friend, events[-1].conversation_id)):
            assert await _sent(app, who, conversation) == (conversation, None)


async def test_harness_reads_what_the_portal_sends(app):
    """Sözleşme bağı: gövde elle kurulmaz; portalın gönderdiği, JSON'dan geçip harness'in okuyucusuna girer."""
    async with made(app.side) as m:
        owner, friend = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe", TEXT)
        plain = await app.projects.create(owner, "Talimatsız")
        await _share(app, owner, project.id, EVERYONE)
        for who, project_id, expected in ((owner, project.id, RunInstructions(TEXT, shared=False)),
                                          (friend, project.id, RunInstructions(TEXT, shared=True)),
                                          (owner, plain.id, None), (owner, None, None)):
            await _sent(app, who, project_id=project_id)
            sent = app.gw.calls[-1]
            body = json.loads(json.dumps({"model": sent["assistant"], "metadata": sent["metadata"]}))
            caller = CallerKey(key="sk", tenant_id=app.side.acme, alias="acme/portal", team_id="t",
                               purpose="portal-chat", user=who.subject)
            assert run_context(caller, body, approvals_possible=False).project_instructions == expected


@pytest.mark.parametrize("gone", ["ayrılır", "yetkisi düşer", "yetkisi kalkar", "hesabı silinir", "grubu silinir"])
async def test_editors_text_stays_shared_until_the_owner_rewrites(app, gone):
    """security bulgu 1: düzenleyen gitse de yazdığı metin sahibin koşusunda paylaşılmış sayılır."""
    async with made(app.side) as m:
        group = f"{uuid4().hex[:8]}/ik"
        owner, editor = await m.person(), await m.person(groups=effective_groups([group]))
        project = await app.projects.create(owner, "Bütçe", TEXT)
        chat, _ = await _sent(app, owner, project_id=project.id)
        editor_id = await _uid(app, editor)
        subject = ProjectShare(EDIT, group_path=group) if gone == "grubu silinir" else ProjectShare(EDIT, editor_id)
        await _share(app, owner, project.id, subject)
        await app.projects.update(editor, project.id, instructions="Düzenleyenin metni")
        match gone:
            case "ayrılır":
                await app.shares.leave(editor, project.id)
            case "yetkisi düşer":
                await _share(app, owner, project.id, replace(subject, level=ShareLevel.VIEW))
            case "yetkisi kalkar":
                await _share(app, owner, project.id)
            case _:
                async with app.side.scope(app.side.acme) as uow:
                    if gone == "hesabı silinir":
                        await uow.users.delete(editor_id)
                    else:
                        [refs] = [r for r in uow.group_references if r.kind == "project"]
                        assert await refs.remove(group) == 1
        left = (await app.shares.list(owner, project.id)).shares
        assert not any(s.level is EDIT for s in left)                             # işaret artık yalnızca metinden
        assert await _flag(app, owner, chat)
        await app.projects.update(owner, project.id, name="Yeni ad")
        await app.projects.update(owner, project.id, instructions="Düzenleyenin metni")       # değişmedi
        assert await _flag(app, owner, chat)
        await app.projects.update(owner, project.id, instructions="Sahibin metni")
        assert not await _flag(app, owner, chat)
        await app.projects.update(owner, project.id, name="Son ad")
        assert not await _flag(app, owner, chat)


async def test_closed_sharing_ignores_editors_but_not_their_text(app):
    """Denetmen §10 not 15: `project_shares_max = 0` düzenleme satırını etkisizleştirir, başkasının metnini değil."""
    async with made(app.side) as m:
        owner, editor = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe", TEXT)
        await _share(app, owner, project.id, ProjectShare(EDIT, await _uid(app, editor)))
        mine, _ = await _sent(app, owner, project_id=project.id)
        theirs, _ = await _sent(app, editor, project_id=project.id)
        for written_by_editor in (False, True):
            if written_by_editor:
                await app.projects.update(editor, project.id, instructions="Düzenleyenin metni")
            await _limit(app, Limit.PROJECT_SHARES_MAX, 0)
            try:
                assert await _flag(app, owner, mine) is written_by_editor
                assert await _sent(app, editor, theirs) == (theirs, None)          # aynı turda etkili
                assert await _seen(app, editor, theirs) == (None, None, True)
                await fails(app.chats.ask(editor, GENERAL, None, "x", project_id=project.id), MISSING)
            finally:
                await _limit(app, Limit.PROJECT_SHARES_MAX, None)
            assert await _flag(app, owner, mine) and await _flag(app, editor, theirs)
            assert await _seen(app, editor, theirs) == (project.id, "Bütçe", False)


async def test_access_is_read_on_every_message(app):
    async with made(app.side) as m:
        group = f"{uuid4().hex[:8]}/satis"
        owner = await m.person()
        friend, member = await m.person(role=Role.MEMBER), await m.person(role=Role.MEMBER,
                                                                          groups=effective_groups([group]))
        project = await app.projects.create(owner, "Bütçe", TEXT)
        both = (ProjectShare(VIEW, await _uid(app, friend)), ProjectShare(VIEW, group_path=group))
        await _share(app, owner, project.id, *both)
        chats = {who: (await _sent(app, who, project_id=project.id))[0] for who in (friend, member)}
        calls = len(app.gw.calls)
        await _share(app, owner, project.id)                                      # paylaşım kalktı
        for who, chat in chats.items():
            await fails(app.chats.ask(who, GENERAL, None, "x", project_id=project.id), MISSING)
            assert len(app.gw.calls) == calls                                     # yeni sohbet modele gitmedi
            assert await _seen(app, who, chat) == (None, None, True)
        for n, (who, chat) in enumerate(chats.items(), 1):                        # ilk ileti: talimatsız sürer
            assert await _sent(app, who, chat) == (chat, None) and len(app.gw.calls) == calls + n
            assert len((await app.chats.get(who, chat))[1]) == 4
        await _share(app, owner, project.id, *both)                               # yeniden paylaşıldı
        for who, chat in chats.items():
            assert await _flag(app, who, chat)
            assert await _seen(app, who, chat) == (project.id, "Bütçe", False)
        outside = replace(member, groups=())                                      # gruptan çıktı: belirteç yenilendi
        assert await _sent(app, outside, chats[member]) == (chats[member], None)
        assert await _seen(app, outside, chats[member]) == (None, None, True)
        await _limit(app, Limit.PROJECTS_PER_USER, 0)                             # projeler kapalı: kayıp değil
        try:
            assert await _sent(app, friend, chats[friend]) == (chats[friend], None)
            assert await _seen(app, friend, chats[friend]) == (project.id, "Bütçe", False)
        finally:
            await _limit(app, Limit.PROJECTS_PER_USER, None)
        assert await app.projects.delete(owner, project.id) == 0
        for who, chat in chats.items():                                           # silinen proje: olağan sohbet
            assert await _seen(app, who, chat) == (None, None, False)
            assert await _sent(app, who, chat) == (chat, None)


@pytest.mark.parametrize("deleted", [False, True])
async def test_access_lost_while_answering(app, deleted):
    """security şart 2.3: erişim cevap beklenirken kalkar — başkasının cevabı kaybolmaz, sohbeti projesiz yazılır."""
    async with made(app.side) as m:
        owner, friend = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe", TEXT)
        await _share(app, owner, project.id, ProjectShare(EDIT, await _uid(app, friend)))
        removed, _ = await _sent(app, friend, project_id=project.id)
        kept, _ = await _sent(app, friend, project_id=project.id)
        started = {}
        for name, conversation, new_in in (("yeni", None, project.id), ("silinen", removed, None),
                                           ("süren", kept, None)):
            events = await app.chats.stream(friend, GENERAL, conversation, "Akış", project_id=new_in)
            await anext(events)
            started[name] = events
            assert app.gw.calls[-1]["metadata"]["hisar_project"] == {"instructions": TEXT, "shared": True}
        await app.chats.delete(friend, removed)                                   # cevabı yeni sohbete yazılır
        if deleted:
            await app.projects.delete(owner, project.id)
        else:
            await _share(app, owner, project.id)
        saved = {name: [e async for e in events][-1] for name, events in started.items()}
        assert all(isinstance(a, ChatAnswer) for a in saved.values())
        for name in ("yeni", "silinen"):
            assert await _seen(app, friend, saved[name].conversation_id) == (None, None, False)
            assert len((await app.chats.get(friend, saved[name].conversation_id))[1]) == 2
        assert saved["süren"].conversation_id == kept
        assert await _seen(app, friend, kept) == (None, None, not deleted)
        if not deleted:                                                           # yazılan bağ yok, geri gelmez
            await _share(app, owner, project.id, EVERYONE)
            assert [c.id for c in await app.chats.list(friend, None, project.id)] == [kept]


async def test_owner_who_deletes_the_project_while_answering_gets_404(app):
    async with made(app.side) as m:
        owner = await m.person()
        project = await app.projects.create(owner, "Bütçe", TEXT)
        old, _ = await _sent(app, owner, project_id=project.id)
        started = [await app.chats.stream(owner, GENERAL, conversation, "Akış", project_id=new_in)
                   for conversation, new_in in ((None, project.id), (old, None))]
        for events in started:
            await anext(events)
        assert await app.projects.delete(owner, project.id) == 1
        for events in started:
            await fails(_drained(events), MISSING)
        assert await app.chats.list(owner, None) == []


async def _drained(events) -> None:
    async for _ in events:
        pass
