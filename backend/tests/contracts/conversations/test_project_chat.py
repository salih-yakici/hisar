"""conversations `Conversations`: genel sohbette kişisel proje (KPA adım 4, ADR-110; ANAYASA §9 sözleşme testi,
kullanıcı tarafı: portal koşu bağlamını kurar, harness `hisar_project`'i yalnızca portal sohbet anahtarında okur).
Gerçek `ConversationService` (gerçek `ChatService` ile) sahte `FakeWorld` kapsamı ve `PgTenantScope` (Postgres + RLS;
`projects`, `conversations.project_id`, göç 0128) ile aynı testten geçer.

Kullanıcı tarafı — portalın proje sayfası şuna dayanır:
- `project_id` ile açılan yeni genel sohbet projeye yazılır; çağrı metadata'sında yalnızca
  `hisar_project = {"instructions": …, "shared": false}` (proje adı ve kimliği yok; paylaşılan proje
  `test_shared_project_chat.py`'de); boş talimatta anahtar yok;
- devamda proje konuşmanın kendi kaydından, talimat her turda güncel kayıttan (security §3 şart 5);
- başka kullanıcının (kurum yöneticisi dahil) projesi 404 `project_not_found`; asistan hedefinde ya da devam
  isteğinde `project_id` 422;
- kurum projeleri kapatınca yeni proje sohbeti 403 `projects_disabled`, var olan proje sohbeti talimatsız sürer
  (şart 7); `project_id` süzgeci yalnızca sahibinin o projedeki sohbetleri (kapalıyken 403);
- proje dışı genel sohbetin metadata'sı değişmez.
"""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.conversations.contract import GENERAL, ChatAnswer, Target
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeStorageMasker
from tests.contracts.conversations.support import fails, made, make_side, set_team, user_id
from tests.contracts.conversations.test_conversations import _service
from tests.contracts.conversations.test_general_chat import general
from tests.contracts.platform.fakes import FakeApiKeyGateway

INSTRUCTIONS = "Cevapları madde madde ver."


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


@pytest.fixture
async def chat(side):
    assistants = FakeAssistantGateway(FakeApiKeyGateway())
    before = await set_team(side, "team-acme")
    try:
        async with general(side):
            yield SimpleNamespace(side=side, svc=_service(side, assistants, FakeStorageMasker()), gw=assistants)
    finally:
        await set_team(side, before)


async def _project(side, actor, instructions: str = INSTRUCTIONS):
    async with side.scope(actor.tenant_id) as uow:
        return await uow.projects.create(await user_id(uow, actor), "Bütçe", instructions)


async def _set_instructions(side, actor, project, instructions: str) -> None:
    async with side.scope(actor.tenant_id) as uow:
        owner = await user_id(uow, actor)
        current = await uow.projects.find(project.id, owner)
        await uow.projects.update(project.id, owner, project.name, instructions, version=current.version,
                                  by_other=False)


async def _projects(side, value: int | None) -> None:
    """Kurumun `projects_per_user` değeri; None → varsayılana döner."""
    async with side.scope(side.acme) as uow:
        if value is not None:
            await uow.limits.change(side.acme, Limit.PROJECTS_PER_USER, value, "kc-ops", "sözleşme testi")
        elif Limit.PROJECTS_PER_USER in await uow.limits.overrides(side.acme):
            await uow.limits.reset(side.acme, Limit.PROJECTS_PER_USER, "kc-ops", "sözleşme testi")


async def test_new_project_chat_carries_current_instructions(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        owner = await m.person()
        project = await _project(side, owner)
        first = await svc.ask(owner, GENERAL, None, "Selam", project_id=project.id)
        assert gw.calls[-1]["metadata"]["hisar_project"] == {"instructions": INSTRUCTIONS, "shared": False}
        assert str(project.id) not in repr(gw.calls[-1]["metadata"]) and "Bütçe" not in repr(gw.calls[-1])
        conversation, _ = await svc.get(owner, first.conversation_id)
        assert conversation.project_id == project.id
        await _set_instructions(side, owner, project, "Kısa yaz.")                  # her turda güncel kayıt
        await svc.ask(owner, GENERAL, first.conversation_id, "Devam")
        assert gw.calls[-1]["metadata"]["hisar_project"] == {"instructions": "Kısa yaz.", "shared": False}
        events = [e async for e in await svc.stream(owner, GENERAL, first.conversation_id, "Akış")]
        assert isinstance(events[-1], ChatAnswer) and events[-1].conversation_id == first.conversation_id
        assert gw.calls[-1]["metadata"]["hisar_project"] == {"instructions": "Kısa yaz.", "shared": False}
        await _set_instructions(side, owner, project, "")                            # boş talimat: anahtar yok
        await svc.ask(owner, GENERAL, first.conversation_id, "Son")
        assert "hisar_project" not in gw.calls[-1]["metadata"]
        plain = await svc.ask(owner, GENERAL, None, "Proje dışı")
        assert "hisar_project" not in gw.calls[-1]["metadata"]
        assert [c.id for c in await svc.list(owner, None, project.id)] == [first.conversation_id]
        assert {c.id: c.project_id for c in await svc.list(owner, None)} == {
            first.conversation_id: project.id, plain.conversation_id: None}


async def test_only_owners_project_and_only_new_general_chat(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        owner, admin = await m.person(role=Role.MEMBER), await m.person(role=Role.ADMIN)
        project = await _project(side, owner)
        calls = len(gw.calls)
        for call in (svc.ask(admin, GENERAL, None, "x", project_id=project.id),
                     svc.ask(owner, GENERAL, None, "x", project_id=uuid4()),
                     svc.list(admin, None, project.id)):
            await fails(call, ("project_not_found", 404))
        await fails(svc.ask(owner, Target("assistant", uuid4()), None, "x", project_id=project.id),
                    ("validation_error", 422))
        first = await svc.ask(owner, GENERAL, None, "Selam", project_id=project.id)
        await fails(svc.ask(owner, GENERAL, first.conversation_id, "x", project_id=project.id),
                    ("validation_error", 422))
        assert len(gw.calls) == calls + 1                                           # reddedilenler modele gitmedi


async def test_disabled_projects_keep_chat_without_instructions(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        owner = await m.person()
        project = await _project(side, owner)
        first = await svc.ask(owner, GENERAL, None, "Selam", project_id=project.id)
        await _projects(side, 0)
        try:
            await fails(svc.ask(owner, GENERAL, None, "Yeni", project_id=project.id), ("projects_disabled", 403))
            await fails(svc.list(owner, None, project.id), ("projects_disabled", 403))
            await svc.ask(owner, GENERAL, first.conversation_id, "Devam")             # talimatsız sürer
            assert "hisar_project" not in gw.calls[-1]["metadata"]
            conversation, messages = await svc.get(owner, first.conversation_id)
            assert conversation.project_id == project.id and len(messages) == 4
        finally:
            await _projects(side, None)
        await svc.ask(owner, GENERAL, first.conversation_id, "Açıldı")
        assert gw.calls[-1]["metadata"]["hisar_project"] == {"instructions": INSTRUCTIONS, "shared": False}
