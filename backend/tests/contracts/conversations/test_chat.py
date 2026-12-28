"""conversations `Chat`: durumsuz asistan / koleksiyon / genel asistan çağrısı (ANAYASA §9 sözleşme testi; DZ3 H1).
Gerçek `ChatService` iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı (studio / knowledge sahteleri, kurumun takımı ve genel asistan ayarı);
- gerçek: `PgTenantScope` (Postgres + RLS; asistan, koleksiyon, genel asistan ayarı ve kurum gerçek depolarından).
Model çağrısı iki tarafta portal testlerinin sahte geçitleriyle (`FakeAssistantGateway`, `FakeModelGateway`; geçitlerin
sahte ↔ agent-service karşılaştırması test_gateways.py'de); kısa ömürlü çağrı anahtarı platformun `CallKeysAdapter`'i
sahte LiteLLM anahtar geçidiyle (`FakeChatKeyStore`, `FakeRateLimiter`; anahtar sözleşmesi platform testlerinde).
Sahte `Chat` yoktur: router testleri gerçek `ChatService`'i sahte geçitlerle kullanır.

Kullanıcı tarafı — portal router'ları şuna dayanır:
- koleksiyonda "Asistana sor" (`api/knowledge/collections.py` `ask` / `stream`): yerleşik doküman asistanı o
  koleksiyonla çağrılır; akış önce adım, sonra metin parçaları, sonda yetkili cevap (parçaların toplamı cevap);
- asistan sohbeti (`api/studio/assistants.py` `ask_assistant` / `stream_assistant`): yayın sürümü asistanın kısa
  adıyla çalışır; taslak (kaydedilmemiş form, yalnızca owner/admin) taslak kısa adıyla, tanım, koleksiyonlar ve denenen
  asistanın kısa adı (KGD; araç kuralı onunla eşleşir) metadata'da, ekler modele gider; taslak yayınlanmamış asistanda da çalışır;
- adım adım formun "Dene"si (`ask_preview` / `stream_preview`): kaydedilmemiş tanım taslak kısa adıyla, asistan
  adı olmadan, yalnızca owner/admin;
- genel asistan (`ask_general` / `stream_general`, konuşma servisi üzerinden): genel model, koleksiyonsuz;
- erişim hataları: olmayan / başka kurumun koleksiyonu `not_found`, asistanı `assistant_not_found` 404; arşivdeki asistan
  `assistant_archived` 409; yayınlanmamış asistan (taslaksız) `assistant_not_published` 409; kullanır listesi dışı
  üye `assistant_access_removed` 403; üyenin taslağı / denemesi `forbidden` 403; boş ya da asistanla biten ileti
  listesi `validation_error` 422; takımı olmayan kurum `tenant_not_active` 403; kapalı genel asistan
  `general_assistant_disabled` 403. Akışlı eşlerde hata akış başlamadan atılır;
- "Koruma kapalı" taslak (deneme ve taslakla sohbet; KYR sürüm 5): taslak izni yetmez, ayrıca
  `studio.assistants.manage` aranır, yoksa `forbidden` 403 ve asistana çağrı gitmez; açık taslak bugünkü gibi.
"""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants
from modules.conversations.contract import (
    PORTAL_ASSISTANT,
    Chat,
    ChatAnswer,
    ChatDelta,
    ChatMessage,
    ChatProgress,
)
from modules.conversations.services.chat import ChatService
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.studio.contract import DRAFT_SLUG, GENERAL_MODEL, Definition
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeModelGateway
from tests.contracts.conversations.support import fails, made, make_side, set_team
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter
from tests.contracts.studio.support import made as made_assistants

ASK = [ChatMessage("user", "Yıllık izin kaç gün?")]
DRAFT = Definition("strong", "Taslak talimatı", ())
GUARD_OFF = Definition("strong", "Taslak talimatı", (), guard_enabled=False)


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


@pytest.fixture
async def chat(side):
    """→ (yan, servis, sahte geçit). Kurumun model geçidi takımı test boyunca bağlı, sonra geri."""
    assistants = FakeAssistantGateway(FakeApiKeyGateway())
    keys = CallKeysAdapter(assistants._gateway, FakeChatKeyStore(), FakeRateLimiter())
    before = await set_team(side, "team-acme")
    try:
        yield SimpleNamespace(side=side, svc=ChatService(side.scope, keys, assistants, FakeModelGateway(assistants)),
                              gw=assistants)
    finally:
        await set_team(side, before)


async def _streamed(events) -> list:
    return [e async for e in await events]


def _assert_stream(events: list) -> ChatAnswer:
    """Akış sözü: son olay yetkili cevap, metin parçalarının toplamı cevabın kendisi."""
    assert isinstance(events[-1], ChatAnswer)
    assert "".join(e.text for e in events if isinstance(e, ChatDelta)).strip() == events[-1].answer
    return events[-1]


async def test_collection_ask_and_stream(chat):
    side, gw = chat.side, chat.gw
    s: Chat = chat.svc
    owner = side.actor()
    answer = await s.ask(owner, side.collection, ASK)
    assert answer.answer == "On dört gün [1]." and [x.filename for x in answer.sources] == ["izin.md"]
    call = gw.calls[-1]
    assert (call["assistant"], call["collection_ids"]) == (PORTAL_ASSISTANT, [side.collection])
    assert [m.content for m in call["messages"]] == ["Yıllık izin kaç gün?"]

    events = await _streamed(s.stream(owner, side.collection, ASK, attachments=[{"name": "a.md", "text": "Ek"}]))
    assert isinstance(events[0], ChatProgress)
    assert _assert_stream(events).answer == answer.answer
    assert gw.calls[-1]["metadata"]["attachments"] == [{"name": "a.md", "text": "Ek"}]


async def test_assistant_published_and_draft(chat):
    side, gw = chat.side, chat.gw
    s: Chat = chat.svc
    owner = side.actor()
    async with made_assistants(side) as ma:
        a = await ma.new(publish=True)
        assert (await s.ask_assistant(owner, a.id, ASK)).answer == "On dört gün [1]."
        assert gw.calls[-1]["assistant"] == f"assistant:{a.slug}" and "draft" not in gw.calls[-1]["metadata"]
        _assert_stream(await _streamed(s.stream_assistant(owner, a.id, ASK)))
        assert gw.calls[-1]["assistant"] == f"assistant:{a.slug}"

        unpublished = await ma.new()
        attachments = [{"name": "not.md", "text": "Ek metni"}]
        await s.ask_assistant(owner, unpublished.id, ASK, (DRAFT, [side.collection]), attachments=attachments)
        call = gw.calls[-1]
        assert call["assistant"] == f"assistant:{DRAFT_SLUG}"
        assert call["metadata"]["draft"]["definition"]["system_prompt"] == "Taslak talimatı"
        assert call["metadata"]["draft"]["collection_ids"] == [str(side.collection)]
        assert call["metadata"]["draft"]["assistant"] == unpublished.slug
        assert call["metadata"]["attachments"] == attachments
        _assert_stream(await _streamed(s.stream_assistant(owner, unpublished.id, ASK, (DRAFT, []))))
        assert gw.calls[-1]["metadata"]["draft"]["collection_ids"] == []
        assert gw.calls[-1]["metadata"]["draft"]["assistant"] == unpublished.slug


async def test_preview_and_general(chat):
    side, gw = chat.side, chat.gw
    s: Chat = chat.svc
    owner = side.actor()
    await s.ask_preview(owner, DRAFT, [side.collection, uuid4()], ASK)          # olmayan koleksiyon düşer
    call = gw.calls[-1]
    assert call["assistant"] == f"assistant:{DRAFT_SLUG}"
    assert call["metadata"]["draft"]["collection_ids"] == [str(side.collection)]
    assert "assistant" not in call["metadata"]["draft"]                          # kayıtlı asistan yok
    _assert_stream(await _streamed(s.stream_preview(owner, DRAFT, [], ASK)))
    assert "assistant" not in gw.calls[-1]["metadata"]["draft"]
    assert gw.calls[-1]["metadata"]["draft"]["definition"]["system_prompt"] == "Taslak talimatı"

    await s.ask_general(owner, ASK)
    assert gw.calls[-1]["assistant"] == GENERAL_MODEL and gw.calls[-1]["collection_ids"] == []
    _assert_stream(await _streamed(s.stream_general(owner, ASK)))
    assert gw.calls[-1]["assistant"] == GENERAL_MODEL


async def test_access_errors(chat):
    side, gw = chat.side, chat.gw
    s: Chat = chat.svc
    owner, other = side.actor(), side.actor(side.globex)
    async with made(side) as m, made_assistants(side) as ma:
        member = await m.person(role=Role.MEMBER)
        a, unpublished, foreign = await ma.new(publish=True), await ma.new(), await ma.new(side.globex, publish=True)
        archived, restricted = await ma.new(publish=True), await ma.new(publish=True)
        async with side.scope(side.acme) as uow:
            await uow.assistants.set_archived(archived.id, "test")
            await uow.assistants.set_access(restricted.id, Grants(allowed=("yalnizca-ik",)))
        calls = len(gw.calls)
        for call, expected in (
                (s.ask(owner, uuid4(), ASK), ("not_found", 404)),
                (s.ask(other, side.collection, ASK), ("not_found", 404)),            # başka kurum
                (s.stream(other, side.collection, ASK), ("not_found", 404)),
                (s.ask(owner, side.collection, []), ("validation_error", 422)),
                (s.ask(owner, side.collection, [ChatMessage("assistant", "x")]), ("validation_error", 422)),
                (s.ask_assistant(owner, uuid4(), ASK), ("assistant_not_found", 404)),
                (s.ask_assistant(owner, foreign.id, ASK), ("assistant_not_found", 404)),
                (s.stream_assistant(owner, foreign.id, ASK), ("assistant_not_found", 404)),
                (s.ask_assistant(owner, archived.id, ASK), ("assistant_archived", 409)),
                (s.ask_assistant(owner, unpublished.id, ASK), ("assistant_not_published", 409)),
                (s.stream_assistant(owner, unpublished.id, ASK), ("assistant_not_published", 409)),
                (s.ask_assistant(member, restricted.id, ASK), ("assistant_access_removed", 403)),
                (s.ask_assistant(member, a.id, ASK, (DRAFT, [])), ("forbidden", 403)),
                (s.stream_assistant(member, a.id, ASK, (DRAFT, [])), ("forbidden", 403)),
                (s.ask_preview(member, DRAFT, [], ASK), ("forbidden", 403)),
                (s.stream_preview(member, DRAFT, [], ASK), ("forbidden", 403))):
            await fails(call, expected)
        assert len(gw.calls) == calls                                             # hiçbiri geçide gitmedi
        assert (await s.ask_assistant(member, a.id, ASK)).answer                  # üye yayın sürümünü kullanır


def _with(side, *perms: Perm) -> Principal:
    """Özel izin kümesi: varsayılan rollerde taslak izni ile asistan izni hep birlikte gelir (ayırt edici değil)."""
    return Principal(side.acme, Actor.USER, "kc-acme", Role.MEMBER, permissions=frozenset(p.value for p in perms))


async def test_guard_off_draft_requires_assistant_permission(chat):
    side, gw = chat.side, chat.gw
    s: Chat = chat.svc
    drafter = _with(side, Perm.CHAT_USE, Perm.CHAT_DRAFT)
    editor = _with(side, Perm.CHAT_USE, Perm.CHAT_DRAFT, Perm.ASSISTANTS_MANAGE)
    async with made_assistants(side) as ma:
        a = await ma.new(publish=True)
        calls = len(gw.calls)
        for call in (s.ask_preview(drafter, GUARD_OFF, [], ASK),
                     s.stream_preview(drafter, GUARD_OFF, [], ASK),
                     s.ask_assistant(drafter, a.id, ASK, (GUARD_OFF, [])),
                     s.stream_assistant(drafter, a.id, ASK, (GUARD_OFF, []))):
            await fails(call, ("forbidden", 403))
        assert len(gw.calls) == calls                                             # asistana çağrı gitmedi

        await s.ask_preview(drafter, DRAFT, [], ASK)                              # açık taslak: bugünkü gibi
        assert gw.calls[-1]["metadata"]["draft"]["definition"]["system_prompt"] == "Taslak talimatı"
        _assert_stream(await _streamed(s.stream_assistant(drafter, a.id, ASK, (DRAFT, []))))
        assert len(gw.calls) == calls + 2

        await s.ask_preview(editor, GUARD_OFF, [], ASK)                           # asistan izniyle geçer
        assert gw.calls[-1]["metadata"]["draft"]["definition"]["guard_enabled"] is False
        _assert_stream(await _streamed(s.stream_preview(editor, GUARD_OFF, [], ASK)))
        await s.ask_assistant(editor, a.id, ASK, (GUARD_OFF, []))
        assert gw.calls[-1]["metadata"]["draft"]["definition"]["guard_enabled"] is False
        _assert_stream(await _streamed(s.stream_assistant(editor, a.id, ASK, (GUARD_OFF, []))))
        assert gw.calls[-1]["metadata"]["draft"]["definition"]["guard_enabled"] is False


async def test_tenant_and_general_switches(chat):
    side = chat.side
    s: Chat = chat.svc
    owner = side.actor()
    async with side.scope(side.acme) as uow:
        before = await uow.general_assistant.get()
    try:
        async with side.scope(side.acme) as uow:
            await uow.general_assistant.save(enabled=False, instructions=before.instructions, actor="test")
        await fails(s.ask_general(owner, ASK), ("general_assistant_disabled", 403))
        await fails(s.stream_general(owner, ASK), ("general_assistant_disabled", 403))
    finally:
        async with side.scope(side.acme) as uow:
            await uow.general_assistant.save(enabled=before.enabled, instructions=before.instructions,
                                             actor=before.changed_by or "test")
    await set_team(side, None)                                                    # fikstür geri koyar
    await fails(s.ask(owner, side.collection, ASK), ("tenant_not_active", 403))
    await fails(s.stream_preview(owner, DRAFT, [], ASK), ("tenant_not_active", 403))
