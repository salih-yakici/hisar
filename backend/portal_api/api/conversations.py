"""Portal konuşma geçmişi (ADR-032): kullanıcının kendi konuşmaları — listele, aç, sil. Sohbetin kendisi asistan
ve koleksiyon sohbet uçlarında (`message` + `conversation_id`)."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from portal_api.api.schemas import (
    AttachmentOut,
    ChatActionOut,
    ChatFileOut,
    ChatPendingActionOut,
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
from portal_api.domain.conversation import GENERAL, Conversation, Target
from portal_api.domain.feedback import Feedback
from portal_api.domain.general_assistant import GENERAL_NAME
from portal_api.services.conversation_service import ConversationService
from portal_api.services.feedback_service import FeedbackService

router = APIRouter(prefix="/conversations")


def _out(c: Conversation) -> ConversationOut:
    name = GENERAL_NAME if c.target.kind == "general" else c.target_name
    return ConversationOut(id=c.id, target_kind=c.target.kind, target_id=c.target.id, target_name=name,
                           title=c.title, message_count=c.message_count, created_at=c.created_at,
                           updated_at=c.updated_at)


@router.get("", response_model=list[ConversationOut])
async def list_conversations(assistant_id: UUID | None = None, collection_id: UUID | None = None,
                             kind: Literal["general"] | None = None,
                             principal: Principal = Depends(current_principal),
                             svc: ConversationService = Depends(get_conversation_service)):
    """Kendi konuşmaların, en yeni önce (en çok 50). En çok bir süzgeç: `assistant_id`, `collection_id` ya da
    `kind=general`; süzgeçsiz bütün konuşmalar (Sohbet ekranı geçmişi, ADR-037)."""
    if sum(x is not None for x in (assistant_id, collection_id, kind)) > 1:
        raise AppError("validation_error", 422, "assistant_id, collection_id ya da kind (en çok biri)")
    target = (Target("assistant", assistant_id) if assistant_id else Target("collection", collection_id)
              if collection_id else GENERAL if kind else None)
    return [_out(c) for c in await svc.list(principal, target)]


def _feedback_out(f: Feedback | None) -> FeedbackOut | None:
    return FeedbackOut(rating=f.rating, reason=f.reason, note=f.note, shared=f.shared) if f else None


@router.get("/{conversation_id}", response_model=ConversationDetailOut)
async def get_conversation(conversation_id: UUID, principal: Principal = Depends(current_principal),
                           svc: ConversationService = Depends(get_conversation_service),
                           feedback: FeedbackService = Depends(get_feedback_service)):
    conversation, messages = await svc.get(principal, conversation_id)
    given = await feedback.for_conversation(principal, conversation.id)
    attached: dict[int, list[AttachmentOut]] = {}
    for a in await svc.attachments(principal, conversation.id):
        attached.setdefault(a.message_seq, []).append(
            AttachmentOut(id=a.id, filename=a.filename, chars=a.chars, truncated=a.truncated))
    return ConversationDetailOut(conversation=_out(conversation), messages=[
        ConversationMessageOut(seq=m.seq, role=m.role, content=m.content, created_at=m.created_at,
                               sources=[ChatSourceOut(**s) for s in m.sources],
                               feedback=_feedback_out(given.get(m.seq)), attachments=attached.get(m.seq, []),
                               pending_action=_stored_pending(m.action), action=_stored_decision(m.action),
                               files=[ChatFileOut(**f) for f in m.files])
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


def _stored_pending(action: dict | None) -> ChatPendingActionOut | None:
    raw = (action or {}).get("pending")
    try:
        return ChatPendingActionOut(**raw) if isinstance(raw, dict) else None
    except ValueError:
        return None


def _stored_decision(action: dict | None) -> ChatActionOut | None:
    raw = (action or {}).get("decision")
    try:
        return ChatActionOut(**raw) if isinstance(raw, dict) else None
    except ValueError:
        return None
