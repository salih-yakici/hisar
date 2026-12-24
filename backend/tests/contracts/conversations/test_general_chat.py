"""conversations `Conversations`: genel sohbetin kurum anahtarları (GY; ANAYASA §9 sözleşme testi). Gerçek
`ConversationService` (gerçek `ChatService` ile) iki bileşimle aynı testten geçer: sahte `FakeWorld` kapsamı ve
`PgTenantScope` (Postgres + RLS; genel asistan ayarı ve bağı studio'nun gerçek deposundan).

Kullanıcı tarafı — portalın Sohbet ekranı şuna dayanır:
- genel sohbette konuşma kimliği kalıcı çalışma alanının anahtarıdır (asistan sohbetiyle aynı, ADR-053);
- belge araması (`documents`) açıksa çağrı anahtarının grupları asistan kuralıyla (kullanıcının grupları ve bağlı
  koleksiyonlar), kapalıysa boş;
- dosya ekleme (`file_upload`) kapalıyken yeni ek 403 `general_attachments_disabled` (karar ek aranmadan: olmayan
  ya da başkasının ek kimliği de aynı yanıtı alır); konuşmanın önceki ekleri ne metin ne ham dosya (sandbox girdisi)
  olarak modele gider; silinmez, anahtar açılınca geri gelir.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from hisar_core.identity import Role
from modules.conversations.contract import GENERAL, ChatAnswer, Target
from modules.studio.contract import GENERAL_MODEL, GeneralSwitch
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeStorageMasker
from tests.contracts.conversations.support import fails, made, make_side, set_team
from tests.contracts.conversations.test_conversations import _service
from tests.contracts.platform.fakes import FakeApiKeyGateway

OFF = ("general_attachments_disabled", 403)


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


@pytest.fixture
async def chat(side):
    """→ (yan, servis, sahte geçit). Kurumun model geçidi takımı test boyunca bağlı, sonra geri."""
    assistants = FakeAssistantGateway(FakeApiKeyGateway())
    before = await set_team(side, "team-acme")
    try:
        yield SimpleNamespace(side=side, svc=_service(side, assistants, FakeStorageMasker()), gw=assistants)
    finally:
        await set_team(side, before)


@asynccontextmanager
async def general(side, collections: tuple[UUID, ...] = (), **switches: bool) -> AsyncIterator[None]:
    """acme'nin genel sohbet anahtarları ve bağı test boyunca verilen değerde, sonra önceki hâline."""
    async with side.scope(side.acme) as uow:
        before, linked = await uow.general_assistant.get(), await uow.general_assistant.collection_ids()
        await uow.general_assistant.save(enabled=True, instructions=before.instructions, actor="test",
                                         switches={GeneralSwitch(k): v for k, v in switches.items()})
        await uow.general_assistant.set_collections(collections)
    try:
        yield
    finally:
        async with side.scope(side.acme) as uow:
            await uow.general_assistant.save(enabled=before.enabled, instructions=before.instructions,
                                             actor=before.changed_by or "test", switches=before.switches())
            await uow.general_assistant.set_collections(linked)


async def _raw_attachment(side, m, actor, content: str, filename: str):
    """Kişinin ham dosyalı (sandbox girdisi) gönderilmemiş eki."""
    att = await m.attachment(actor, content, filename)
    key = f"attachments/{side.acme}/{att.id}"
    async with side.scope(side.acme) as uow:
        await uow.attachments.set_raw(att.id, key, 24)
    return att, key


async def test_general_chat_uses_conversation_workspace(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        owner = await m.person()
        first = await svc.ask(owner, GENERAL, None, "Selam")
        assert gw.calls[-1]["assistant"] == GENERAL_MODEL
        assert UUID(gw.calls[-1]["metadata"]["hisar_workspace"]) == first.conversation_id
        await svc.ask(owner, GENERAL, first.conversation_id, "Devam")
        assert UUID(gw.calls[-1]["metadata"]["hisar_workspace"]) == first.conversation_id
        events = [e async for e in await svc.stream(owner, GENERAL, None, "Akış")]
        final = events[-1]
        assert isinstance(final, ChatAnswer)
        assert UUID(gw.calls[-1]["metadata"]["hisar_workspace"]) == final.conversation_id


async def test_general_chat_groups_follow_documents_switch(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        member = await m.person(role=Role.MEMBER, groups=("ik",))
        async with general(side, (side.collection,), documents=True):
            await svc.ask(member, GENERAL, None, "Yıllık izin?")
            assert gw.calls[-1]["groups"] == ("ik",)                        # asistan kuralı: kendi grupları
        async with general(side, (side.collection,), documents=False):
            await svc.ask(member, GENERAL, None, "Yıllık izin?")
            assert gw.calls[-1]["groups"] == ()                             # belge kapalı: hiçbir koleksiyon


async def test_attachments_off_rejects_any_attachment_id_alike(chat):
    """Koşul 9: karar ek aranmadan, yalnızca kurumun anahtarıyla; kendi, başkasının ve olmayan ek kimliği aynı 403."""
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        owner, someone = await m.person(), await m.person(role=Role.MEMBER)
        first = await svc.ask(owner, GENERAL, None, "Selam")
        mine = await m.attachment(owner, "Yeni ek")
        theirs = await m.attachment(someone, "Başkasının eki")
        async with general(side, file_upload=False):
            calls = len(gw.calls)
            for ids in ([mine.id], [theirs.id], [uuid4()]):
                await fails(svc.ask(owner, GENERAL, None, "x", ids), OFF)
                await fails(svc.stream(owner, GENERAL, first.conversation_id, "x", ids), OFF)
            assert len(gw.calls) == calls                                   # modele gitmedi


async def test_attachments_off_hides_earlier_without_deleting(chat):
    """Koşul 4: kapalıyken önceki ek ne metin ne ham dosya (sandbox `input/`) olarak gider; silinmez."""
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m:
        owner = await m.person()
        old, key = await _raw_attachment(side, m, owner, "Eski ek metni", "eski.md")
        async with general(side, file_upload=True):
            first = await svc.ask(owner, GENERAL, None, "Eke bak", [old.id])
            assert gw.calls[-1]["metadata"]["attachments"] == [{"name": "eski.md", "text": "Eski ek metni",
                                                                "raw_key": key}]
        async with general(side, file_upload=False):
            await svc.ask(owner, GENERAL, first.conversation_id, "Tekrar bak")
            assert "attachments" not in gw.calls[-1]["metadata"]
            events = [e async for e in await svc.stream(owner, GENERAL, first.conversation_id, "Akışta bak")]
            assert isinstance(events[-1], ChatAnswer) and "attachments" not in gw.calls[-1]["metadata"]
            assert [a.id for a in await svc.attachments(owner, first.conversation_id)] == [old.id]   # silinmedi
        async with general(side, file_upload=True):                         # anahtar açılınca geri gelir
            await svc.ask(owner, GENERAL, first.conversation_id, "Şimdi bak")
            assert [a["name"] for a in gw.calls[-1]["metadata"]["attachments"]] == ["eski.md"]
        async with general(side, file_upload=False):                        # yalnızca genel hedef
            more = await m.attachment(owner, "Koleksiyon eki", "kol.md")
            await svc.ask(owner, Target("collection", side.collection), None, "Eke bak", [more.id])
            assert gw.calls[-1]["metadata"]["attachments"] == [{"name": "kol.md", "text": "Koleksiyon eki"}]
