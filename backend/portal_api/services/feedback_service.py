"""Kendini iyileştiren döngü (ADR-036): sohbet geri bildirimi → değerlendirme adayı → altın set.

Kullanıcı yalnızca KENDİ konuşmasındaki asistan cevabına geri bildirim verir (başkasınınki 404 — kurum yöneticisi
dahil, ADR-032). Paylaşırsa soru + cevap kişisel veri desenleriyle maskelenerek saklanır ve yöneticinin aday
listesine düşer; paylaşmazsa yöneticiye yalnızca sayı gider. Aday, yöneticinin düzeltmesiyle asistanın
değerlendirme setine eklenir (ADR-024). İçerik loglanmaz (ANAYASA §7.7); denetim kaydı içeriksiz.
"""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from portal_api.domain.evaluation import EvalCase, clean_cases, norm
from portal_api.domain.feedback import (
    CANDIDATE_TAG,
    CANDIDATES_LIMIT,
    NOTE_MAX,
    SHARED_ANSWER_MAX,
    SHARED_QUESTION_MAX,
    Candidate,
    Feedback,
    clean_feedback,
)
from portal_api.domain.guardrails import GuardrailSettings, Pack
from portal_api.domain.question_insights import mask_for_storage
from portal_api.ports import TenantScope

_NOT_FOUND = ("not_found", 404, "Konuşma ya da ileti bulunamadı")
_CANDIDATE_NOT_FOUND = ("not_found", 404, "Aday bulunamadı")


class FeedbackService:
    def __init__(self, scope: TenantScope, guardrail_pack: Pack | None) -> None:
        self._scope, self._pack = scope, guardrail_pack

    # --- kullanıcı: kendi konuşması ---------------------------------------------------------------------
    async def give(self, actor: Principal, conversation_id: UUID, seq: int, rating: int, reason: str | None,
                   note: str | None, share: bool) -> Feedback:
        fb = clean_feedback(rating, reason, note, share)
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            conversation = await uow.conversations.get(user_id, conversation_id)
            if conversation is None:
                raise AppError(*_NOT_FOUND)
            messages = {m.seq: m for m in await uow.conversations.messages(conversation.id)}
            message = messages.get(seq)
            if message is None:
                raise AppError(*_NOT_FOUND)
            if message.role != "assistant":
                raise AppError("validation_error", 422, "Geri bildirim yalnızca asistan cevabına verilir")
            # Aday yalnızca asistan için anlamlı (değerlendirme seti). Maskeleme paketi yoksa içerik maskesiz
            # saklanmaz: paylaşım kapanır, yalnızca puan kalır.
            if conversation.target.kind != "assistant" or self._pack is None:
                fb = replace(fb, share=False)
            settings = await _guardrail_settings(uow, self._pack)
            question = answer = None
            if fb.share:
                asked = messages.get(seq - 1)
                question = self._mask(settings, asked.content if asked else "", SHARED_QUESTION_MAX)
                answer = self._mask(settings, message.content, SHARED_ANSWER_MAX)
            fb = replace(fb, note=self._mask(settings, fb.note, NOTE_MAX) if fb.note else None)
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
                raise AppError(*_NOT_FOUND)
            await uow.feedback.delete(user_id, conversation_id, seq)

    async def for_conversation(self, actor: Principal, conversation_id: UUID) -> dict[int, Feedback]:
        """Sahiplik çağıranda (ConversationService.get) doğrulanmış olmalı; yine de kullanıcıya süzülü."""
        async with self._scope(actor.tenant_id) as uow:
            return await uow.feedback.for_conversation(await _user_id(uow, actor), conversation_id)

    # --- yönetici: adaylar ------------------------------------------------------------------------------
    async def candidates(self, actor: Principal, assistant_id: UUID) -> list[Candidate]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
            return await uow.feedback.candidates(assistant_id, CANDIDATES_LIMIT)

    async def accept(self, actor: Principal, assistant_id: UUID, candidate_id: UUID,
                     case: EvalCase) -> list[EvalCase]:
        """Adayı (yöneticinin düzelttiği soru / beklenen cevapla) asistanın değerlendirme setine ekler."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await self._open_candidate(uow, assistant_id, candidate_id)
            existing = await uow.evals.cases(assistant_id)
            if any(norm(c.question) == norm(case.question) for c in existing):
                raise AppError("eval_case_duplicate", 409, "Bu soru değerlendirme setinde zaten var")
            new = replace(case, id=None, tag=case.tag or CANDIDATE_TAG)
            cases = clean_cases([*existing, new], (await uow.effective_limits())[Limit.EVAL_CASES_PER_ASSISTANT])
            await uow.evals.replace_cases(assistant_id, cases)
            await uow.feedback.set_candidate_status(candidate_id, "accepted")
            await uow.audit.append("eval_candidate.accepted", resource=str(assistant_id), actor_type="user",
                                   detail={"cases": len(cases)})
            return cases

    async def dismiss(self, actor: Principal, assistant_id: UUID, candidate_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await self._open_candidate(uow, assistant_id, candidate_id)
            await uow.feedback.set_candidate_status(candidate_id, "dismissed")
            await uow.audit.append("eval_candidate.dismissed", resource=str(assistant_id), actor_type="user")

    @staticmethod
    async def _open_candidate(uow, assistant_id: UUID, candidate_id: UUID) -> None:
        found = await uow.feedback.candidate(candidate_id, lock=True)
        if found is None or found[0] != assistant_id:
            raise AppError(*_CANDIDATE_NOT_FOUND)
        if found[1].status != "pending":
            raise AppError("eval_candidate_closed", 409, "Bu aday zaten değerlendirildi")
        await _assistant(uow, assistant_id)

    def _mask(self, settings: GuardrailSettings | None, text: str, limit: int) -> str:
        if self._pack is None or settings is None:
            return text[:limit]                     # yalnızca not için; paylaşım bu durumda zaten kapalı
        return mask_for_storage(settings, self._pack, text, limit)


async def _guardrail_settings(uow, pack: Pack | None) -> GuardrailSettings | None:
    if pack is None:
        return None
    stored = await uow.guardrails.get()
    return stored[0] if stored else GuardrailSettings.defaults(pack)


async def _user_id(uow, actor: Principal) -> UUID:
    user = await uow.users.get_by_subject(actor.subject)
    if user is None:
        raise AppError("forbidden", 403, "Kurum kullanıcısı değil")
    return user.id


async def _assistant(uow, assistant_id: UUID) -> None:
    if await uow.assistants.get(assistant_id) is None:
        raise AppError("not_found", 404, "Asistan bulunamadı")
