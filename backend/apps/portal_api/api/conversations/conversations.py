"""Portal konuşma geçmişi (ADR-032): kullanıcının kendi konuşmaları — listele, aç, sil. Sohbetin kendisi asistan
ve koleksiyon sohbet uçlarında (`message` + `conversation_id`)."""
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.conversations.schemas import (
    AttachmentOut,
    ChatActionOut,
    ChatPendingActionOut,
    ChatStepOut,
    ConversationDetailOut,
    ConversationMessageOut,
    ConversationOut,
    ConversationsDeletedOut,
    FeedbackIn,
    FeedbackOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_conversation_service, get_feedback_service
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.json_values import is_object
from modules.conversations.contract import (
    GENERAL,
    Conversation,
    Conversations,
    Feedback,
    FeedbackLoop,
    Target,
    TargetKind,
)

router = APIRouter(prefix="/conversations")


def _out(c: Conversation) -> ConversationOut:
    return ConversationOut.of(c, target_kind=c.target.kind, target_id=c.target.id)


@router.get("", response_model=list[ConversationOut])
async def list_conversations(assistant_id: UUID | None = None, collection_id: UUID | None = None,
                             kind: Literal["general"] | None = None, project_id: UUID | None = None,
                             principal: Principal = Depends(current_principal),
                             svc: Conversations = Depends(get_conversation_service)):
    """Kendi konuşmaların, en yeni önce (en çok 50). En çok bir süzgeç: `assistant_id`, `collection_id`,
    `kind=general` ya da `project_id` (eriştiğin projedeki kendi sohbetlerin, KPA); süzgeçsiz bütün konuşmalar (Sohbet
    ekranı geçmişi, ADR-037)."""
    if sum(x is not None for x in (assistant_id, collection_id, kind, project_id)) > 1:
        raise AppError("validation_error", 422, "assistant_id, collection_id, kind ya da project_id (en çok biri)")
    target = (Target(TargetKind.ASSISTANT, assistant_id) if assistant_id
              else Target(TargetKind.COLLECTION, collection_id)
              if collection_id else GENERAL if kind else None)
    return [_out(c) for c in await svc.list(principal, target, project_id)]


def _feedback_out(f: Feedback | None) -> FeedbackOut | None:
    return FeedbackOut.model_validate(f) if f else None


@router.get("/{conversation_id}", response_model=ConversationDetailOut)
async def get_conversation(conversation_id: UUID, principal: Principal = Depends(current_principal),
                           svc: Conversations = Depends(get_conversation_service),
                           feedback: FeedbackLoop = Depends(get_feedback_service)):
    conversation, messages = await svc.get(principal, conversation_id)
    given = await feedback.for_conversation(principal, conversation.id)
    attached: dict[int, list[AttachmentOut]] = {}
    for a in await svc.attachments(principal, conversation.id):
        if a.message_seq is not None:
            attached.setdefault(a.message_seq, []).append(AttachmentOut.model_validate(a))
    return ConversationDetailOut(conversation=_out(conversation), messages=[
        ConversationMessageOut.of(m, feedback=_feedback_out(given.get(m.seq)), attachments=attached.get(m.seq, []),
                                  pending_action=_stored_pending(m.action), action=_stored_decision(m.action))
        for m in messages])


@router.get("/{conversation_id}/messages/{seq}/steps", response_model=list[ChatStepOut])
async def message_steps(conversation_id: UUID, seq: int, principal: Principal = Depends(current_principal),
                        svc: Conversations = Depends(get_conversation_service)):
    """Kendi konuşmandaki cevabın araç adımları (KAY). Web aramasında yalnızca sorgu ve sayı, dokümanda yalnızca ad;
    saklanmamış eski cevapta boş liste. Başkasının konuşması 404."""
    return [ChatStepOut.model_validate(s) for s in await svc.steps(principal, conversation_id, seq)]


@router.put("/{conversation_id}/messages/{seq}/feedback", response_model=FeedbackOut)
async def give_feedback(conversation_id: UUID, seq: int, body: FeedbackIn,
                        principal: Principal = Depends(current_principal),
                        svc: FeedbackLoop = Depends(get_feedback_service)):
    """Kendi konuşmandaki asistan cevabına 👍/👎 (ADR-036). `share`: soru + cevap maskeli olarak kurum
    yöneticisiyle paylaşılır ve değerlendirme adayı olur; paylaşılmazsa yöneticiye yalnızca sayı gider."""
    return _feedback_out(await svc.give(principal, conversation_id, seq, body.rating, body.reason, body.note,
                                        **body.model_dump(include={"share"})))


@router.delete("/{conversation_id}/messages/{seq}/feedback", status_code=204)
async def withdraw_feedback(conversation_id: UUID, seq: int, principal: Principal = Depends(current_principal),
                            svc: FeedbackLoop = Depends(get_feedback_service)):
    """Geri bildirimi (ve paylaşılan içeriği) geri çek."""
    await svc.withdraw(principal, conversation_id, seq)
    return Response(status_code=204)


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: UUID, principal: Principal = Depends(current_principal),
                              svc: Conversations = Depends(get_conversation_service)):
    await svc.delete(principal, conversation_id)
    return Response(status_code=204)


@router.delete("", response_model=ConversationsDeletedOut)
async def delete_all_conversations(principal: Principal = Depends(current_principal),
                                   svc: Conversations = Depends(get_conversation_service)):
    """Bütün konuşmalarını sil (KVKK: kişi kendi geçmişini siler)."""
    return ConversationsDeletedOut(deleted=await svc.delete_all(principal))


def _stored_pending(action: dict[str, Any] | None) -> ChatPendingActionOut | None:
    raw = (action or {}).get("pending")
    try:
        return ChatPendingActionOut.model_validate(raw) if is_object(raw) else None
    except ValueError:
        return None


def _stored_decision(action: dict[str, Any] | None) -> ChatActionOut | None:
    raw = (action or {}).get("decision")
    try:
        return ChatActionOut.model_validate(raw) if is_object(raw) else None
    except ValueError:
        return None
