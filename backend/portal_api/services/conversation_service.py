"""Portal konuşma geçmişi (ADR-032): soru + cevap kullanıcının konuşmasına yazılır; geçmiş sunucudan gelir.

Yalnızca portal: API ve gömülü pencere durumsuz kalır. Konuşmayı yalnızca sahibi görür (kurum yöneticisi
dahil başkası 404). Cevap başarılı olmadan hiçbir şey yazılmaz; akışta yazma son olayda (`ChatAnswer`).
İçerik loglanmaz (kural 4); denetim kaydında yalnızca silme sayısı.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from portal_api.domain.chat import PORTAL_ASSISTANT, ChatAnswer, ChatEvent
from portal_api.domain.conversation import (
    LIST_LIMIT,
    Conversation,
    StoredMessage,
    Target,
    clean_message,
    history_for_model,
    title_of,
)
from portal_api.domain.guardrails import GuardrailSettings, Pack
from portal_api.domain.question_insights import mask_for_storage, person_key
from portal_api.ports import TenantScope
from portal_api.services.chat_service import ChatService

_NOT_FOUND = ("not_found", 404, "Konuşma bulunamadı")


class ConversationService:
    def __init__(self, scope: TenantScope, chat: ChatService, guardrail_pack: Pack | None = None) -> None:
        """`guardrail_pack`: soru konuları açıksa soru saklanmadan önce bu desenlerle maskelenir (ADR-033)."""
        self._scope, self._chat, self._pack = scope, chat, guardrail_pack

    # --- okuma / silme ----------------------------------------------------------------------------------
    async def list(self, actor: Principal, target: Target | None) -> list[Conversation]:
        """`target` yoksa bütün konuşmalar (Sohbet ekranı geçmişi, ADR-037)."""
        async with self._scope(actor.tenant_id) as uow:
            return await uow.conversations.list(await _user_id(uow, actor), target, LIST_LIMIT)

    async def get(self, actor: Principal, conversation_id: UUID) -> tuple[Conversation, list[StoredMessage]]:
        async with self._scope(actor.tenant_id) as uow:
            conversation = await uow.conversations.get(await _user_id(uow, actor), conversation_id)
            if conversation is None:
                raise AppError(*_NOT_FOUND)
            return conversation, await uow.conversations.messages(conversation.id)

    async def delete(self, actor: Principal, conversation_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            if not await uow.conversations.delete(user_id, conversation_id):
                raise AppError(*_NOT_FOUND)
            await uow.audit.append("conversation.deleted", detail={"count": 1}, actor_type="user", user_id=user_id)

    async def delete_all(self, actor: Principal) -> int:
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            n = await uow.conversations.delete_all(user_id)
            await uow.audit.append("conversation.deleted", detail={"count": n, "all": True}, actor_type="user",
                                   user_id=user_id)
            return n

    # --- sohbet -------------------------------------------------------------------------------------------
    async def ask(self, actor: Principal, target: Target, conversation_id: UUID | None, message: str) -> ChatAnswer:
        question, history = await self._prepare(actor, target, conversation_id, message)
        messages = history_for_model(history, question)
        if target.kind == "general":
            answer = await self._chat.ask_general(actor, messages)
        elif target.kind == "assistant":
            answer = await self._chat.ask_assistant(actor, target.id, messages)
        else:
            answer = await self._chat.ask(actor, target.id, messages)
        saved, seq = await self._save(actor, target, conversation_id, question, answer)
        return replace(answer, conversation_id=saved, message_seq=seq)

    async def stream(self, actor: Principal, target: Target, conversation_id: UUID | None,
                     message: str) -> AsyncIterator[ChatEvent]:
        question, history = await self._prepare(actor, target, conversation_id, message)
        messages = history_for_model(history, question)
        if target.kind == "general":
            events = await self._chat.stream_general(actor, messages)
        elif target.kind == "assistant":
            events = await self._chat.stream_assistant(actor, target.id, messages)
        else:
            events = await self._chat.stream(actor, target.id, messages)

        async def relay() -> AsyncIterator[ChatEvent]:
            async for event in events:
                if isinstance(event, ChatAnswer):
                    saved, seq = await self._save(actor, target, conversation_id, question, event)
                    event = replace(event, conversation_id=saved, message_seq=seq)
                yield event
        return relay()

    async def _prepare(self, actor: Principal, target: Target, conversation_id: UUID | None,
                       message: str) -> tuple[str, list[StoredMessage]]:
        question = clean_message(message)
        if conversation_id is None:
            return question, []
        async with self._scope(actor.tenant_id) as uow:
            conversation = await uow.conversations.get(await _user_id(uow, actor), conversation_id)
            if conversation is None or conversation.target != target:
                raise AppError(*_NOT_FOUND)
            limit = (await uow.effective_limits())[Limit.CONVERSATION_MESSAGES_MAX]
            if conversation.message_count + 2 > limit:
                raise AppError("conversation_full", 409, "Konuşma ileti sınırına ulaştı; yeni sohbet başlat")
            return question, await uow.conversations.messages(conversation.id, last=limit)

    async def _save(self, actor: Principal, target: Target, conversation_id: UUID | None, question: str,
                    answer: ChatAnswer) -> tuple[UUID, int]:
        """(konuşma, kaydedilen cevabın sırası)."""
        sources = [{"n": s.n, "document_id": str(s.document_id), "filename": s.filename,
                    "heading_path": list(s.heading_path), "page_from": s.page_from} for s in answer.sources]
        turn = [StoredMessage(0, "user", question), StoredMessage(0, "assistant", answer.answer or "—", sources)]
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            if conversation_id is None:
                conversation = await uow.conversations.create(user_id, target, title_of(question))
            else:
                conversation = await uow.conversations.get(user_id, conversation_id, lock=True)
                if conversation is None:              # bu arada silindi: cevap yine döner, yeni konuşmaya yazılır
                    conversation = await uow.conversations.create(user_id, target, title_of(question))
            await uow.conversations.append(conversation, turn)
            await self._capture_question(uow, actor, target, question, answer)
            return conversation.id, conversation.message_count + 1

    async def _capture_question(self, uow, actor: Principal, target: Target, question: str,
                                answer: ChatAnswer) -> None:
        """Soru konuları (ADR-033): yalnızca kurum açtıysa; maskeli soru + kurum tuzlu kişi anahtarı."""
        if target.kind == "general":       # genel asistanın soru konuları yok (ADR-037; asistan istatistiği yok)
            return
        enabled, salt, _, _ = await uow.questions.setting()
        if not enabled or not salt or self._pack is None:
            return
        stored = await uow.guardrails.get()
        settings = stored[0] if stored else GuardrailSettings.defaults(self._pack)
        if target.kind == "assistant":
            assistant = await uow.assistants.get(target.id)
            slug = assistant.slug if assistant else None
        else:
            slug = PORTAL_ASSISTANT.removeprefix("assistant:")
        if slug:
            await uow.questions.capture(slug, person_key(salt, actor.subject),
                                        mask_for_storage(settings, self._pack, question), answer.not_found is not None)


async def _user_id(uow, actor: Principal) -> UUID:
    user = await uow.users.get_by_subject(actor.subject)
    if user is None:
        raise AppError("forbidden", 403, "Kurum kullanıcısı değil")
    return user.id
