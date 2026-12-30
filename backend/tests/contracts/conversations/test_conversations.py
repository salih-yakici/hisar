"""conversations `Conversations`: portal konuşma geçmişi ve sohbet (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek
`ConversationService` (gerçek `ChatService` + `ChatCalls` + `CallSender` ile) iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı (`FakeConversations`, `FakeAttachments`, `FakeQuestions`, studio / knowledge sahteleri)
  + `FakeStorageMasker`;
- gerçek: `PgTenantScope` (Postgres + RLS; konuşma, ileti, özet, ek, soru tabloları; asistan ve koleksiyon gerçek
  depolarından) + guard'ın `StorageUnitMasker`'ı (KVKK desen paketi).
Model çağrısı iki tarafta portal testlerinin sahte geçitleriyle (`FakeAssistantGateway`, `FakeModelGateway`; geçitlerin
sahte ↔ agent-service karşılaştırması test_gateways.py'de); kısa ömürlü çağrı anahtarı platformun `CallKeysAdapter`'i
sahte LiteLLM anahtar geçidiyle (anahtar sözleşmesi platform testlerinde).

Kullanıcı tarafı — portalın Sohbet ekranı, konuşma geçmişi ve geri bildirim şuna dayanır:
- cevap konuşmaya yazılır (soru + cevap, kaynaklar, onay kartı); yeni konuşmanın kimliği cevaptan önce seçilir
  (asistanın kalıcı çalışma alanı bu kimlik); geri bildirim için cevabın sırası (`message_seq`) döner;
- geçmiş modele gider (özet varsa özetten sonrası, özet metniyle); harness'in yenilediği özet saklanır;
- liste en son güncellenen önce, hedef adıyla (asistan / koleksiyon); hedefle süzülür;
- konuşmayı yalnızca sahibi görür / siler (başkası, başka kurum, olmayan, hedefi uyuşmayan `not_found` 404); kurum
  kullanıcısı değilse `forbidden` 403; silme denetime yazılır (içeriksiz, sayı);
- akışta yazma son olayda; cevap gelmezse (geçit kapalı, akış yarıda kesildi) hiçbir şey yazılmaz;
- ekler soru iletisine bağlanır, sonraki turlarda da modele gider, ikinci kez gönderilemez; taslak denemede ekler
  modele gider ama bağlanmaz;
- soru konuları açıksa soru maskelenerek asistanın kısa adıyla yakalanır (koleksiyonda doküman asistanı; genel
  sohbette ve maskeleme portu yokken yakalanmaz);
- onay kararı yalnızca asistan sohbetinde (`validation_error` 422);
- düşünme metni (RE, security koşul 8) konuşmaya yazılmaz: gerçek agent-service istemcisiyle (koşucu yanıtında
  `reasoning_content` / `reasoning`) sorulan ve akışla alınan cevabın saklanan iletisinde yok.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.conversations.contract import (
    GENERAL,
    PORTAL_ASSISTANT,
    ChatAnswer,
    ChatDelta,
    ChatProgress,
    ChatStep,
    Conversations,
    PendingActionInfo,
    Target,
)
from modules.conversations.services.chat import ChatService
from modules.conversations.services.conversations import ConversationService
from modules.guard.adapters.storage_masker import StorageUnitMasker
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.studio.contract import GENERAL_MODEL
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeModelGateway, FakeStorageMasker
from tests.contracts.conversations.support import (
    audit_actions,
    captured,
    fails,
    made,
    make_side,
    set_team,
)
from tests.contracts.conversations.test_gateways import ANSWER, THOUGHT, ThinkingScenario, agent_service
from tests.contracts.conversations.test_storage_masker import PACK
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter
from tests.contracts.studio.support import made as made_assistants


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


def _service(side, assistants, masker):
    keys = CallKeysAdapter(assistants._gateway, FakeChatKeyStore(), FakeRateLimiter())
    return ConversationService(side.scope, ChatService(side.scope, keys, assistants, FakeModelGateway(assistants)),
                               masker)


@pytest.fixture
async def chat(side):
    """→ (yan, servis, sahte geçit). Kurumun model geçidi takımı test boyunca bağlı, sonra geri."""
    assistants = FakeAssistantGateway(FakeApiKeyGateway())
    masker = FakeStorageMasker() if side.fake else StorageUnitMasker(PACK)
    before = await set_team(side, "team-acme")
    try:
        yield SimpleNamespace(side=side, svc=_service(side, assistants, masker), gw=assistants)
    finally:
        await set_team(side, before)


async def _collection_name(side):
    async with side.scope(side.acme) as uow:
        return (await uow.collections.get(side.collection)).name


async def test_thinking_text_is_not_stored(chat):
    """RE: `conversation_messages`'a giden kayıt gerçek yoldan (CallSender → AgentServiceClient → agent-service'in
    Agent Protocol uçları); düşünme metni ne cevapta ne saklanan iletide."""
    side, gateway = chat.side, FakeApiKeyGateway()
    keys = CallKeysAdapter(gateway, FakeChatKeyStore(), FakeRateLimiter())
    on_collection = Target("collection", side.collection)
    async with made(side) as m, agent_service(gateway, ThinkingScenario()) as client:
        svc = ConversationService(side.scope, ChatService(side.scope, keys, client,
                                                          FakeModelGateway(FakeAssistantGateway(gateway))),
                                  FakeStorageMasker() if side.fake else StorageUnitMasker(PACK))
        owner = await m.person()
        asked = await svc.ask(owner, on_collection, None, "Yıllık izin kaç gün?")
        events = [e async for e in await svc.stream(owner, on_collection, asked.conversation_id, "Peki yarım gün?")]
        assert asked.answer == ANSWER and THOUGHT not in repr(events)
        _conv, messages = await svc.get(owner, asked.conversation_id)
    assert [x.content for x in messages if x.role == "assistant"] == [ANSWER, ANSWER]
    assert THOUGHT not in repr(messages)


async def test_ask_saves_turns_lists_and_deletes(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    s: Conversations = svc
    on_collection = Target("collection", side.collection)
    async with made(side) as m, made_assistants(side) as ma:
        owner, someone, other = await m.person(), await m.person(role=Role.MEMBER), await m.person(side.globex)
        a = await ma.new(publish=True)
        first = await s.ask(owner, on_collection, None, "  Yıllık izin   kaç gün? ")
        assert (first.answer, first.message_seq) == ("On dört gün [1].", 1) and first.conversation_id
        call = gw.calls[-1]
        assert (call["assistant"], call["collection_ids"]) == (PORTAL_ASSISTANT, [side.collection])
        conv, messages = await s.get(owner, first.conversation_id)
        assert (conv.target, conv.title, conv.message_count) == (on_collection, "Yıllık izin kaç gün?", 2)
        assert [(x.seq, x.role, x.content) for x in messages] == [(0, "user", "Yıllık izin   kaç gün?"),
                                                                  (1, "assistant", "On dört gün [1].")]
        assert [(x["n"], x["filename"], x["heading_path"], x["page_from"]) for x in messages[1].sources] == [
            (1, "izin.md", ["Madde 2"], 3)] and messages[1].created_at is not None

        second = await s.ask(owner, on_collection, first.conversation_id, "Peki yarım gün?")
        assert (second.conversation_id, second.message_seq) == (first.conversation_id, 3)
        assert [x.content for x in gw.calls[-1]["messages"]] == ["Yıllık izin   kaç gün?", "On dört gün [1].",
                                                                  "Peki yarım gün?"]

        on_assistant = await s.ask(owner, Target("assistant", a.id), None, "Merhaba")
        assert gw.calls[-1]["assistant"] == f"assistant:{a.slug}"
        assert UUID(gw.calls[-1]["metadata"]["hisar_workspace"]) == on_assistant.conversation_id
        general = await s.ask(owner, GENERAL, None, "Selam")
        assert gw.calls[-1]["assistant"] == GENERAL_MODEL

        listed = await s.list(owner, None)
        assert [(c.id, c.target_name, c.message_count) for c in listed] == [
            (general.conversation_id, "Genel asistan", 2), (on_assistant.conversation_id, a.name, 2),
            (first.conversation_id, await _collection_name(side), 4)]
        assert [c.id for c in await s.list(owner, on_collection)] == [first.conversation_id]
        assert [c.id for c in await s.list(owner, GENERAL)] == [general.conversation_id]

        assert await s.list(someone, None) == [] and await s.list(other, None) == []
        for actor in (someone, other):
            await fails(s.get(actor, first.conversation_id), ("not_found", 404))
            await fails(s.delete(actor, first.conversation_id), ("not_found", 404))
            await fails(s.attachments(actor, first.conversation_id), ("not_found", 404))
            await fails(s.ask(actor, on_collection, first.conversation_id, "x"), ("not_found", 404))
        await fails(s.ask(owner, GENERAL, first.conversation_id, "x"), ("not_found", 404))   # hedef uyuşmuyor
        await fails(s.get(owner, uuid4()), ("not_found", 404))

        await s.delete(owner, on_assistant.conversation_id)
        await fails(s.get(owner, on_assistant.conversation_id), ("not_found", 404))
        await fails(s.delete(owner, on_assistant.conversation_id), ("not_found", 404))
        assert await s.delete_all(owner) == 2 and await s.list(owner, None) == []
        assert await s.delete_all(owner) == 0
        assert (await audit_actions(side, side.acme))[-3:] == ["conversation.deleted"] * 3


STEPS = (ChatStep("mcp:Jira/ara", {"jql": "GİZLİ-GİRDİ"}, True, count=2, output="GİZLİ-SONUÇ\x00", duration_ms=40),
         ChatStep("web_search", {"query": "kur"}, True, count=8, output="https://ornek.com"),
         ChatStep("sub_task:general", {"task": "özet"}, True, output="toplu cevap",
                  children=(ChatStep("search_documents", {"query": "izin"}, True, output="doküman metni",
                                     found_titles=("izin.md",)),)))


async def test_own_steps_are_stored_and_read_only_by_the_owner(chat):
    """KAY: sayı ve süre konuşmayla, adımlar ayrı okunur; başkasına (yönetici dahil) 404; konuşmayla silinir. Adımlar
    sonraki turda modele gitmez."""
    side, svc, gw = chat.side, chat.svc, chat.gw
    target = Target("collection", side.collection)
    async with made(side) as m:
        owner, admin, other = await m.person(role=Role.MEMBER), await m.person(), await m.person(side.globex)
        gw.next_answers = [ChatAnswer("Tamam.", (), STEPS)]
        cid = (await svc.ask(owner, target, None, "Kaç kayıt?")).conversation_id
        gw.next_answers = [ChatAnswer("Peki.", (), ())]
        await svc.ask(owner, target, cid, "Devam")
        assert "GİZLİ" not in repr(gw.calls[-1]) and "ornek.com" not in repr(gw.calls[-1])
        _, messages = await svc.get(owner, cid)
        assert [x.step_count for x in messages] == [None, 3, None, None]
        assert messages[1].steps_ms is not None and "GİZLİ" not in repr(messages)
        jira, web, sub = await svc.steps(owner, cid, 1)
        assert jira["output"] == "GİZLİ-SONUÇ" and jira["arguments"] == {"jql": "GİZLİ-GİRDİ"}
        assert web == {"tool": "web_search", "arguments": {"query": "kur"}, "ok": True, "count": 8}
        assert "output" not in sub and sub["steps"][0]["found_titles"] == ["izin.md"]
        assert "doküman metni" not in repr(sub)
        assert await svc.steps(owner, cid, 0) == [] and await svc.steps(owner, cid, 3) == []
        for actor in (admin, other):
            await fails(svc.steps(actor, cid, 1), ("not_found", 404))
        await fails(svc.steps(owner, cid, 9), ("not_found", 404))
        await svc.delete(owner, cid)
        await fails(svc.steps(owner, cid, 1), ("not_found", 404))


async def test_summary_and_action_are_stored(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m, made_assistants(side) as ma:
        owner = await m.person()
        a = await ma.new(publish=True)
        target = Target("assistant", a.id)
        first = await svc.ask(owner, target, None, "Birinci")
        assert gw.calls[-1]["metadata"]["hisar_summary"] == {"text": ""}           # özet kipi açık, özet yok
        gw.next_answers = [ChatAnswer("İkinci cevap", (), (), summary="Kısa özet", summary_covered=2)]
        await svc.ask(owner, target, first.conversation_id, "İkinci")
        await svc.ask(owner, target, first.conversation_id, "Üçüncü")
        sent = gw.calls[-1]
        assert sent["metadata"]["hisar_summary"] == {"text": "Kısa özet"}
        assert [x.content for x in sent["messages"]] == ["İkinci", "İkinci cevap", "Üçüncü"]   # özetten sonrası
        async with side.scope(side.acme) as uow:
            assert await uow.conversations.summary(first.conversation_id) == ("Kısa özet", 1)

        expires = datetime.now(UTC) + timedelta(hours=1)
        pending = PendingActionInfo(uuid4(), "İK sistemi", "izin_gir", {"gun": 2}, expires, ("alt",), four_eyes=True,
                                    outcome_unknown_before=True)
        gw.next_answers = [ChatAnswer("Onayını bekliyorum.", (), (), pending_action=pending)]
        asked = await svc.ask(owner, target, None, "İzin gir")
        _, messages = await svc.get(owner, asked.conversation_id)
        assert messages[1].action == {"pending": {
            "id": str(pending.id), "connection": "İK sistemi", "tool": "izin_gir", "arguments": {"gun": 2},
            "expires_at": expires.isoformat(), "via": ["alt"], "four_eyes": True,
            "outcome_unknown_before": True}}
        decision = {"id": str(pending.id), "decision": "approve"}
        await svc.ask(owner, target, asked.conversation_id, "Onaylıyorum", action=decision)
        assert gw.calls[-1]["metadata"]["hisar_action"] == decision
        await fails(svc.ask(owner, Target("collection", side.collection), None, "x", action=decision),
                    ("validation_error", 422))


async def test_stream_writes_on_final_event_only(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    target = Target("collection", side.collection)
    async with made(side) as m:
        owner = await m.person()
        events = [e async for e in await svc.stream(owner, target, None, "Yıllık izin?")]
        assert isinstance(events[0], ChatProgress) and isinstance(events[-1], ChatAnswer)
        assert "".join(e.text for e in events if isinstance(e, ChatDelta)).strip() == events[-1].answer
        final = events[-1]
        assert final.message_seq == 1 and [c.id for c in await svc.list(owner, None)] == [final.conversation_id]
        more = [e async for e in await svc.stream(owner, target, final.conversation_id, "Devam")]
        assert (more[-1].conversation_id, more[-1].message_seq) == (final.conversation_id, 3)

        gw.fail_mid_stream = True
        with pytest.raises(AppError) as e:
            async for _ in await svc.stream(owner, target, final.conversation_id, "Yarıda"):
                pass
        assert e.value.code == "assistant_unavailable"
        gw.fail_mid_stream, gw.down = False, True
        await fails(svc.ask(owner, target, None, "Kapalı"), ("assistant_unavailable", 502))
        conv, _ = await svc.get(owner, final.conversation_id)
        assert conv.message_count == 4 and len(await svc.list(owner, None)) == 1     # yarım cevap yazılmadı


async def test_attachments_follow_the_question(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    target = Target("collection", side.collection)
    async with side.scope(side.acme) as uow:
        per_message = (await uow.effective_limits())[Limit.CHAT_ATTACHMENTS_PER_MESSAGE]
    async with made(side) as m:
        owner, someone = await m.person(), await m.person(role=Role.MEMBER)
        att = await m.attachment(owner, "Ek metni burada", "not.md")
        first = await svc.ask(owner, target, None, "Eke bak", [att.id])
        assert gw.calls[-1]["metadata"]["attachments"] == [{"name": "not.md", "text": "Ek metni burada"}]
        (linked,) = await svc.attachments(owner, first.conversation_id)
        assert (linked.id, linked.conversation_id, linked.message_seq) == (att.id, first.conversation_id, 0)
        await svc.ask(owner, target, first.conversation_id, "Tekrar bak")
        assert gw.calls[-1]["metadata"]["attachments"] == [{"name": "not.md", "text": "Ek metni burada"}]
        await fails(svc.ask(owner, target, None, "Yine", [att.id]), ("not_found", 404))   # zaten gönderildi
        mine = await m.attachment(owner, "Başkasının değil")
        await fails(svc.ask(someone, target, None, "Onunki", [mine.id]), ("not_found", 404))
        await fails(svc.ask(owner, target, None, "Çok", [uuid4() for _ in range(per_message + 1)]),
                    ("validation_error", 422))

        assert await svc.draft_attachments(owner, [mine.id]) == [{"name": "not.md", "text": "Başkasının değil"}]
        assert await svc.draft_attachments(owner, []) == []
        await fails(svc.draft_attachments(owner, [att.id]), ("not_found", 404))
        async with side.scope(side.acme) as uow:                                  # taslak deneme bağlamaz
            uid = (await uow.users.get_by_subject(owner.subject)).id
            assert [a.id for a in await uow.attachments.pending(uid, [mine.id])] == [mine.id]


async def test_question_capture(chat):
    side, svc, gw = chat.side, chat.svc, chat.gw
    async with made(side) as m, made_assistants(side) as ma:
        m.tenants.add(side.acme)
        owner = await m.person()
        a = await ma.new(publish=True)
        await svc.ask(owner, Target("assistant", a.id), None, "TC 10000000146 için izin?")
        assert await captured(side, side.acme) == []                               # kapalıyken yakalanmaz
        async with side.scope(side.acme) as uow:
            await uow.questions.set_enabled(enabled=True, actor="sahip")
        await svc.ask(owner, Target("assistant", a.id), None, "TC 10000000146 için izin?")
        await svc.ask(owner, Target("collection", side.collection), None, "ali@ornek.com nedir?")
        await svc.ask(owner, GENERAL, None, "Genel soru")
        no_masker = _service(side, gw, None)
        await no_masker.ask(owner, Target("assistant", a.id), None, "Maskesiz soru")
        assert await captured(side, side.acme) == sorted([
            (a.slug, "TC [TCKN_REDACTED] için izin?", False), ("document-assistant", "[EPOSTA_REDACTED] nedir?", False)])


async def test_access_errors(chat):
    side, svc = chat.side, chat.svc
    async with made(side) as m:
        owner = await m.person()
        for call, expected in (
                (svc.ask(side.actor(subject="kc-yok"), GENERAL, None, "x"), ("forbidden", 403)),
                (svc.list(side.actor(subject="kc-yok"), None), ("forbidden", 403)),
                (svc.ask(owner, GENERAL, None, "   "), ("validation_error", 422)),
                (svc.ask(owner, Target("collection", uuid4()), None, "x"), ("not_found", 404)),
                (svc.ask(owner, Target("assistant", uuid4()), None, "x"), ("assistant_not_found", 404))):
            await fails(call, expected)
        assert await svc.list(owner, None) == []


async def test_long_message_up_to_tenant_limit_is_stored(chat):
    """GSA: kurum sınırı 100.000 iken 100.000 karakterlik ileti saklanır (gerçek kapsamda saklama CHECK'i, göçsüz) ve
    sonraki turda modele kesilmeden gider; sınırın bir fazlası `validation_error` 422, hiçbir şey yazılmaz."""
    side, svc, gw = chat.side, chat.svc, chat.gw
    on_collection = Target("collection", side.collection)
    async with side.scope(side.acme) as uow:
        await uow.limits.change(side.acme, Limit.CHAT_MESSAGE_MAX_CHARS, 100_000, "kc-ops", "sözleşme testi")
    try:
        async with made(side) as m:
            owner = await m.person()
            first = await svc.ask(owner, on_collection, None, "x" * 100_000)
            _conv, messages = await svc.get(owner, first.conversation_id)
            assert [(x.role, len(x.content)) for x in messages] == [("user", 100_000), ("assistant", 16)]
            await svc.ask(owner, on_collection, first.conversation_id, "Devam")
            assert [len(x.content) for x in gw.calls[-1]["messages"]] == [100_000, 16, 5]
            calls = len(gw.calls)
            await fails(svc.ask(owner, on_collection, first.conversation_id, "x" * 100_001),
                        ("validation_error", 422))
            assert len(gw.calls) == calls
            _conv, messages = await svc.get(owner, first.conversation_id)
            assert len(messages) == 4
    finally:
        async with side.scope(side.acme) as uow:
            await uow.limits.reset(side.acme, Limit.CHAT_MESSAGE_MAX_CHARS, "kc-ops", "sözleşme testi")
