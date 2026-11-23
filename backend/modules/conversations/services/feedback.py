"""Kendini iyileştiren döngü (ADR-036): sohbet geri bildirimi → değerlendirme adayı → altın set.

Kullanıcı yalnızca KENDİ konuşmasındaki asistan cevabına geri bildirim verir (başkasınınki 404 — kurum yöneticisi
dahil, ADR-032). Paylaşırsa soru + cevap kişisel veri desenleriyle maskelenerek saklanır ve yöneticinin aday
listesine düşer; paylaşmazsa yöneticiye yalnızca sayı gider. Aday, yöneticinin düzeltmesiyle asistanın
değerlendirme setine eklenir (ADR-024). İçerik loglanmaz (ANAYASA §7.7); denetim kaydı içeriksiz.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.resource_access import Level
from modules.conversations.contract import Candidate, CandidateStatus, Feedback, StorageMasker, TargetKind
from modules.conversations.domain.feedback import (
    CANDIDATE_TAG,
    CANDIDATES_LIMIT,
    FEEDBACK_NOTE_MAX,
    SHARED_ANSWER_MAX,
    SHARED_QUESTION_MAX,
    clean_feedback,
)
from modules.conversations.ports import ConversationsScope
from modules.evaluation.contract import EvalCase
from modules.studio.contract import require_level

_NOT_FOUND = "Konuşma ya da ileti bulunamadı"
_CANDIDATE_NOT_FOUND = "Aday bulunamadı"


class FeedbackService:
    def __init__(self, scope: ConversationsScope, masker: StorageMasker | None) -> None:
        """`masker` yoksa paylaşılan içerik maskesiz saklanmaz: paylaşım kapanır, yalnızca puan kalır."""
        self._scope, self._masker = scope, masker

    # --- kullanıcı: kendi konuşması ---------------------------------------------------------------------
    async def give(self, actor: Principal, conversation_id: UUID, seq: int, rating: int, reason: str | None,
                   note: str | None, share: bool) -> Feedback:  # noqa: FBT001 DZ2 taban (ADR-094)
        fb = clean_feedback(rating, reason, note, share)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            conversation = await uow.conversations.get(user_id, conversation_id)
            if conversation is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            messages = {m.seq: m for m in await uow.conversations.messages(conversation.id)}
            message = messages.get(seq)
            if message is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            if message.role != "assistant":
                raise AppError("validation_error", 422, "Geri bildirim yalnızca asistan cevabına verilir")
            # Aday yalnızca asistan için anlamlı (değerlendirme seti). Maskeleme paketi yoksa içerik maskesiz
            # saklanmaz: paylaşım kapanır, yalnızca puan kalır.
            if conversation.target.kind != TargetKind.ASSISTANT or self._masker is None:
                fb = replace(fb, share=False)
            mask = await self._masker.for_tenant(uow) if self._masker is not None else None
            question = answer = None
            if fb.share:
                asked = messages.get(seq - 1)
                question = _mask(mask, asked.content if asked else "", SHARED_QUESTION_MAX)
                answer = _mask(mask, message.content, SHARED_ANSWER_MAX)
            fb = replace(fb, note=_mask(mask, fb.note, FEEDBACK_NOTE_MAX) if fb.note else None)
            await uow.feedback.upsert(user_id, conversation.id, seq, conversation.target, fb, question, answer,
                                      message.sources)
            if fb.share:
                await uow.audit.append("feedback.shared", resource=str(conversation.target.id), actor_type="user",
                                       user_id=user_id, detail={"rating": fb.rating})
        return Feedback(seq, fb.rating, fb.reason, fb.note, fb.share)

    async def withdraw(self, actor: Principal, conversation_id: UUID, seq: int) -> None:
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            if await uow.conversations.get(user_id, conversation_id) is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            await uow.feedback.delete(user_id, conversation_id, seq)

    async def for_conversation(self, actor: Principal, conversation_id: UUID) -> dict[int, Feedback]:
        """Sahiplik çağıranda (ConversationService.get) doğrulanmış olmalı; yine de kullanıcıya süzülü."""
        async with self._scope(actor.tenant_id) as uow:
            return await uow.feedback.for_conversation(await _user_id(uow, actor), conversation_id)

    # --- yönetici: adaylar ------------------------------------------------------------------------------
    async def candidates(self, actor: Principal, assistant_id: UUID) -> list[Candidate]:
        actor.require(Perm.FEEDBACK_REVIEW)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, actor, assistant_id)
            return await uow.feedback.candidates(assistant_id, CANDIDATES_LIMIT)

    async def accept(self, actor: Principal, assistant_id: UUID, candidate_id: UUID,
                     case: EvalCase) -> list[EvalCase]:
        """Adayı (yöneticinin düzelttiği soru / beklenen cevapla) asistanın değerlendirme setine ekler."""
        actor.require(Perm.FEEDBACK_REVIEW)
        async with self._scope(actor.tenant_id) as uow:
            await self._open_candidate(uow, actor, assistant_id, candidate_id)
            cases = await uow.evals.add_case(assistant_id, replace(case, id=None, tag=case.tag or CANDIDATE_TAG),
                                             (await uow.effective_limits())[Limit.EVAL_CASES_PER_ASSISTANT])
            await uow.feedback.set_candidate_status(candidate_id, "accepted")
            await uow.audit.append("eval_candidate.accepted", resource=str(assistant_id), actor_type="user",
                                   detail={"cases": len(cases)})
            return cases

    async def dismiss(self, actor: Principal, assistant_id: UUID, candidate_id: UUID) -> None:
        actor.require(Perm.FEEDBACK_REVIEW)
        async with self._scope(actor.tenant_id) as uow:
            await self._open_candidate(uow, actor, assistant_id, candidate_id)
            await uow.feedback.set_candidate_status(candidate_id, "dismissed")
            await uow.audit.append("eval_candidate.dismissed", resource=str(assistant_id), actor_type="user")

    @staticmethod
    async def _open_candidate(uow, actor: Principal, assistant_id: UUID, candidate_id: UUID) -> None:
        await _assistant(uow, actor, assistant_id)
        found = await uow.feedback.candidate(candidate_id, lock=True)
        if found is None or found[0] != assistant_id:
            raise AppError.shared(Shared.NOT_FOUND, _CANDIDATE_NOT_FOUND)
        if found[1].status != CandidateStatus.PENDING:
            raise AppError("eval_candidate_closed", 409, "Bu aday zaten değerlendirildi")


def _mask(mask: Callable[[str, int], str] | None, text: str, limit: int) -> str:
    return mask(text, limit) if mask is not None else text[:limit]     # maskesiz: yalnızca not (paylaşım kapalı)


async def _user_id(uow, actor: Principal) -> UUID:
    user = await uow.users.get_by_subject(actor.subject)
    if user is None:
        raise AppError("forbidden", 403, "Kurum kullanıcısı değil")
    return user.id


async def _assistant(uow, actor: Principal, assistant_id: UUID) -> None:
    """Aday uçları modül izninde (YT3 kapsam dışı) ama kullanamadığı asistan kişiye yok (404)."""
    require_level(actor, await uow.assistants.get(assistant_id), Level.USE)
