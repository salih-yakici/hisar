"""Portal konuşma geçmişi (ADR-032): kullanıcının kendi konuşmaları — listele, aç, sil. Sohbetin kendisi asistan
ve koleksiyon sohbet uçlarında (`message` + `conversation_id`)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from portal_api.api.schemas import (
    ChatSourceOut,
    ConversationDetailOut,
    ConversationMessageOut,
    ConversationOut,
    ConversationsDeletedOut,
    FeedbackIn,
    FeedbackOut,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import get_conversation_service, get_feedback_service
from portal_api.domain.conversation import Conversation, Target
from portal_api.domain.feedback import Feedback
from portal_api.services.conversation_service import ConversationService
from portal_api.services.feedback_service import FeedbackService

router = APIRouter(prefix="/conversations")


def _out(c: Conversation) -> ConversationOut:
    return ConversationOut(id=c.id, target_kind=c.target.kind, target_id=c.target.id, title=c.title,
                           message_count=c.message_count, created_at=c.created_at, updated_at=c.updated_at)


@router.get("", response_model=list[ConversationOut])
async def list_conversations(assistant_id: UUID | None = None, collection_id: UUID | None = None,
                             principal: Principal = Depends(current_principal),
                             svc: ConversationService = Depends(get_conversation_service)):
    """Kendi konuşmaların, en yeni önce (en çok 50). `assistant_id` ya da `collection_id` (biri)."""
    if (assistant_id is None) == (collection_id is None):
        raise AppError("validation_error", 422, "assistant_id ya da collection_id (biri) gerekli")
    target = Target("assistant", assistant_id) if assistant_id else Target("collection", collection_id)
    return [_out(c) for c in await svc.list(principal, target)]


def _feedback_out(f: Feedback | None) -> FeedbackOut | None:
    return FeedbackOut(rating=f.rating, reason=f.reason, note=f.note, shared=f.shared) if f else None


@router.get("/{conversation_id}", response_model=ConversationDetailOut)
async def get_conversation(conversation_id: UUID, principal: Principal = Depends(current_principal),
                           svc: ConversationService = Depends(get_conversation_service),
                           feedback: FeedbackService = Depends(get_feedback_service)):
    conversation, messages = await svc.get(principal, conversation_id)
    given = await feedback.for_conversation(principal, conversation.id)
    return ConversationDetailOut(conversation=_out(conversation), messages=[
        ConversationMessageOut(seq=m.seq, role=m.role, content=m.content, created_at=m.created_at,
                               sources=[ChatSourceOut(**s) for s in m.sources],
                               feedback=_feedback_out(given.get(m.seq)))
        for m in messages])


@router.put("/{conversation_id}/messages/{seq}/feedback", response_model=FeedbackOut)
async def give_feedback(conversation_id: UUID, seq: int, body: FeedbackIn,
                        principal: Principal = Depends(current_principal),
                        svc: FeedbackService = Depends(get_feedback_service)):
    """Kendi konuşmandaki asistan cevabına 👍/👎 (ADR-036). `share`: soru + cevap maskeli olarak kurum
    yöneticisiyle paylaşılır ve değerlendirme adayı olur; paylaşılmazsa yöneticiye yalnızca sayı gider."""
    return _feedback_out(await svc.give(principal, conversation_id, seq, body.rating, body.reason, body.note,
                                        body.share))


@router.delete("/{conversation_id}/messages/{seq}/feedback", status_code=204)
async def withdraw_feedback(conversation_id: UUID, seq: int, principal: Principal = Depends(current_principal),
                            svc: FeedbackService = Depends(get_feedback_service)):
    """Geri bildirimi (ve paylaşılan içeriği) geri çek."""
    await svc.withdraw(principal, conversation_id, seq)
    return Response(status_code=204)


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: UUID, principal: Principal = Depends(current_principal),
                              svc: ConversationService = Depends(get_conversation_service)):
    await svc.delete(principal, conversation_id)
    return Response(status_code=204)


@router.delete("", response_model=ConversationsDeletedOut)
async def delete_all_conversations(principal: Principal = Depends(current_principal),
                                   svc: ConversationService = Depends(get_conversation_service)):
    """Bütün konuşmalarını sil (KVKK: kişi kendi geçmişini siler)."""
    return ConversationsDeletedOut(deleted=await svc.delete_all(principal))
