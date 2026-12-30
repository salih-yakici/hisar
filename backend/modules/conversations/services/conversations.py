"""Portal konuşma geçmişi (ADR-032): soru + cevap kullanıcının konuşmasına yazılır; geçmiş sunucudan gelir.

Yalnızca portal: API ve gömülü pencere durumsuz kalır. Konuşmayı yalnızca sahibi görür (kurum yöneticisi
dahil başkası 404). Cevap başarılı olmadan hiçbir şey yazılmaz; akışta yazma son olayda (`ChatAnswer`).
İçerik loglanmaz (ANAYASA §7.7); denetim kaydında yalnızca silme sayısı. Silinen konuşmaların resimleri (GR) aynı
işlemde toplanır, nesneleri işlem sonrası silinir (silinemezse süpürücü toplar).
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.conversations.contract import (
    PORTAL_ASSISTANT,
    Attachment,
    Chat,
    ChatAnswer,
    ChatEvent,
    Conversation,
    ImageStore,
    StorageMasker,
    StoredMessage,
    Target,
    TargetKind,
)
from modules.conversations.domain.attachment import check_budget, check_count
from modules.conversations.domain.conversation import (
    LIST_LIMIT,
    clean_message,
    history_for_model,
    sent_seqs,
    title_of,
)
from modules.conversations.domain.image import not_allowed
from modules.conversations.domain.project import require_open
from modules.conversations.domain.question_insights import QUESTION_MAX, person_key
from modules.conversations.domain.stored_steps import steps_to_store
from modules.conversations.ports import ConversationsScope, ConversationsUnit
from modules.conversations.services.actors import current_user_id
from modules.conversations.services.image_upload import release_images
from modules.conversations.services.project_access import accessible_project
from modules.conversations.services.project_turn import ProjectTurn, project_to_save, project_turn, with_projects
from modules.conversations.services.workspace_release import release_workspaces
from modules.sandbox.contract import SandboxFiles
from modules.studio.contract import GENERAL_NAME

_NOT_FOUND = "Konuşma bulunamadı"
_NO_PROJECT = ProjectTurn()


class ConversationService:
    def __init__(self, scope: ConversationsScope, chat: Chat, masker: StorageMasker | None = None,
                 images: ImageStore | None = None, files: SandboxFiles | None = None) -> None:
        """`masker`: soru konuları açıksa soru saklanmadan önce maskelenir (ADR-033); yoksa soru saklanmaz.
        `images`: sohbet resmi deposu (GR); silinen konuşmaların resim nesneleri. `files`: sandbox dosyaları;
        silinen konuşmaların çalışma alanı arşivleri (CAK)."""
        self._files = files
        self._scope, self._chat, self._masker, self._images = scope, chat, masker, images

    # --- okuma / silme ----------------------------------------------------------------------------------
    async def list(self, actor: Principal, target: Target | None,
                   project_id: UUID | None = None) -> list[Conversation]:
        """`target` yoksa bütün konuşmalar (Sohbet ekranı geçmişi, ADR-037). `project_id`: o projedeki kendi
        sohbetlerin (projeye erişimin yoksa 404, kurumda kapalıysa 403)."""
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            if project_id is not None:
                limits = await uow.effective_limits()
                require_open(limits)
                await accessible_project(uow, actor, user_id, limits, project_id)
            found = await uow.conversations.list(user_id, target, LIST_LIMIT, project_id)
            names = {target: await _target_name(uow, target) for target in {c.target for c in found}}
            return [replace(c, target_name=names[c.target]) for c in await with_projects(uow, actor, user_id, found)]

    async def get(self, actor: Principal, conversation_id: UUID) -> tuple[Conversation, list[StoredMessage]]:
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            conversation = await uow.conversations.get(user_id, conversation_id)
            if conversation is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            [conversation] = await with_projects(uow, actor, user_id, [conversation])
            if conversation.target.kind == TargetKind.GENERAL:
                conversation = replace(conversation, target_name=await _target_name(uow, conversation.target))
            return conversation, await uow.conversations.messages(conversation.id)

    async def steps(self, actor: Principal, conversation_id: UUID, seq: int) -> list[dict[str, Any]]:
        async with self._scope(actor.tenant_id) as uow:
            conversation = await uow.conversations.get(await current_user_id(uow, actor), conversation_id)
            found = await uow.conversations.steps(conversation.id, seq) if conversation is not None else None
            if found is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            return found

    async def delete(self, actor: Principal, conversation_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            keys = await uow.attachments.image_keys(user_id, conversation_id)
            if not await uow.conversations.delete(user_id, conversation_id):
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            await uow.audit.append("conversation.deleted", detail={"count": 1}, actor_type="user", user_id=user_id)
        await release_images(self._images, keys)
        await release_workspaces(self._files, actor.tenant_id, [conversation_id])

    async def delete_all(self, actor: Principal) -> int:
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            keys = await uow.attachments.image_keys(user_id)
            gone = await uow.conversations.delete_all(user_id)
            await uow.audit.append("conversation.deleted", detail={"count": len(gone), "all": True}, actor_type="user",
                                   user_id=user_id)
        await release_images(self._images, keys)
        await release_workspaces(self._files, actor.tenant_id, gone)
        return len(gone)

    # --- sohbet -------------------------------------------------------------------------------------------
    async def ask(self, actor: Principal, target: Target, conversation_id: UUID | None, message: str,
                  attachment_ids: list[UUID] | None = None, action: dict[str, Any] | None = None,
                  project_id: UUID | None = None) -> ChatAnswer:
        """`attachment_ids`: bu iletiye eklenen (henüz gönderilmemiş) dosyalar (ADR-038). `action`: onay kartındaki
        karar (ADR-040) — yalnızca asistan konuşmasında; doğrulama ve yürütme agent-service'te. `project_id`: yeni
        genel sohbet kişisel projede (KPA)."""
        _check_action(target, action)
        _check_project(target, conversation_id, project_id)
        prepared = await self._prepare(actor, target, conversation_id, message, attachment_ids or [], project_id)
        question, history, attachments, new, summary, max_chars, project = prepared
        messages = history_for_model(history, question, max_chars)
        # Kalıcı sandbox çalışma alanı (ADR-053) konuşma kimliğine bağlı: yeni konuşmanın kimliği şimdi seçilir
        planned = conversation_id or uuid4()
        if target.kind == TargetKind.GENERAL:
            answer = await self._chat.ask_general(actor, messages, attachments, workspace=planned, summary=summary,
                                                  project_instructions=project.instructions)
        elif target.kind == TargetKind.ASSISTANT:
            answer = await self._chat.ask_assistant(actor, target.ref, messages, attachments=attachments, action=action,
                                                    workspace=planned, summary=summary)
        else:
            answer = await self._chat.ask(actor, target.ref, messages, attachments, summary=summary)
        saved, seq = await self._save(actor, target, conversation_id, question, answer, new, planned,
                                      sent_seqs(history), project)
        return replace(answer, conversation_id=saved, message_seq=seq)

    async def stream(self, actor: Principal, target: Target, conversation_id: UUID | None,
                     message: str, attachment_ids: list[UUID] | None = None,
                     action: dict[str, Any] | None = None, project_id: UUID | None = None) -> AsyncIterator[ChatEvent]:
        _check_action(target, action)
        _check_project(target, conversation_id, project_id)
        prepared = await self._prepare(actor, target, conversation_id, message, attachment_ids or [], project_id)
        question, history, attachments, new, summary, max_chars, project = prepared
        messages = history_for_model(history, question, max_chars)
        planned = conversation_id or uuid4()
        if target.kind == TargetKind.GENERAL:
            events = await self._chat.stream_general(actor, messages, attachments, workspace=planned,
                                                     summary=summary, project_instructions=project.instructions)
        elif target.kind == TargetKind.ASSISTANT:
            events = await self._chat.stream_assistant(actor, target.ref, messages, attachments=attachments,
                                                       action=action, workspace=planned, summary=summary)
        else:
            events = await self._chat.stream(actor, target.ref, messages, attachments, summary=summary)

        async def relay() -> AsyncIterator[ChatEvent]:
            async for event in events:
                if isinstance(event, ChatAnswer):
                    saved, seq = await self._save(actor, target, conversation_id, question, event, new, planned,
                                                  sent_seqs(history), project)
                    event = replace(event, conversation_id=saved, message_seq=seq)
                yield event
        return relay()

    async def attachments(self, actor: Principal, conversation_id: UUID) -> list[Attachment]:
        """Konuşmanın ekleri (yalnızca sahibi); metin API'de dönmez, yalnızca ad ve boyut."""
        async with self._scope(actor.tenant_id) as uow:
            conversation = await uow.conversations.get(await current_user_id(uow, actor), conversation_id)
            if conversation is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            return await uow.attachments.for_conversation(conversation.id)

    async def draft_attachments(self, actor: Principal, attachment_ids: list[UUID]) -> list[dict[str, Any]]:
        if not attachment_ids:
            return []
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
            ids = check_count(attachment_ids, limits[Limit.CHAT_ATTACHMENTS_PER_MESSAGE])
            pending = await uow.attachments.pending(user_id, ids)
            if len(pending) != len(ids):
                raise AppError("not_found", 404, "Ek bulunamadı ya da zaten gönderildi")
            check_budget([], pending, limits[Limit.CHAT_ATTACHMENT_CHARS])
            images = await _images_allowed(uow, actor, pending, pending)
        return _model_attachments(pending, pending, images=images)

    async def _prepare(self, actor: Principal, target: Target, conversation_id: UUID | None, message: str,
                       attachment_ids: list[UUID], project_id: UUID | None = None
                       ) -> tuple[str, list[StoredMessage], list[dict[str, Any]], list[Attachment], str, int,
                                  ProjectTurn]:
        """(soru, geçmiş, modele gidecek bütün ekler, bu iletinin yeni ekleri, saklı özet, kurumun ileti sınırı,
        projesi). Proje (KPA) yeni sohbette istekteki `project_id`'den, devamda konuşmanın kendi kaydından; talimat
        her turda güncel proje kaydından (`project_turn`). Özet varsa geçmiş özete giren son iletiden sonrasıdır (AM2);
        "" → henüz özet yok (kip açık). Soru kurumun `chat_message_max_chars` sınırıyla doğrulanır (GSA);
        geçmiş aynı sınırla kırpılır (`history_for_model`).

        Genel sohbette kurum dosya eklemeyi kapattıysa (GY): yeni ek 403 `general_attachments_disabled` — karar ek
        aranmadan, yalnızca kurumun anahtarıyla (başkasının ek kimliği de aynı yanıtı alır); konuşmanın önceki ekleri
        modele ve sandbox'a gitmez, silinmez (anahtar açılınca geri gelir).

        Resim (GR): kurum anahtarı kapalıyken bu iletinin yeni resmi 403 `image_input_not_allowed`; konuşmanın eski
        resimleri yalnızca adıyla gider (başvurusuz). Modelin görmesi koşuda denetlenir (harness)."""
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            question = clean_message(message, limits[Limit.CHAT_MESSAGE_MAX_CHARS])
            files_off = target.kind == TargetKind.GENERAL and not (await uow.general_assistant.get()).file_upload
            if files_off and attachment_ids:
                raise AppError("general_attachments_disabled", 403, "Genel sohbette dosya ekleme kurumunda kapalı")
            user_id = await current_user_id(uow, actor)
            ids = check_count(attachment_ids, limits[Limit.CHAT_ATTACHMENTS_PER_MESSAGE])
            new = await uow.attachments.pending(user_id, ids)
            if len(new) != len(ids):
                raise AppError("not_found", 404, "Ek bulunamadı ya da zaten gönderildi")
            history: list[StoredMessage] = []
            existing: list[Attachment] = []
            summary = ""
            if conversation_id is not None:
                conversation = await uow.conversations.get(user_id, conversation_id)
                if conversation is None or conversation.target != target:
                    raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
                project_id = conversation.project_id
                limit = limits[Limit.CONVERSATION_MESSAGES_MAX]
                if conversation.message_count + 2 > limit:
                    raise AppError("conversation_full", 409, "Konuşma ileti sınırına ulaştı; yeni sohbet başlat")
                history = await uow.conversations.messages(conversation.id, last=limit)
                if (stored := await uow.conversations.summary(conversation.id)) is not None:
                    summary, upto = stored
                    history = [m for m in history if m.seq > upto]
                if not files_off:
                    existing = await uow.attachments.for_conversation(conversation.id)
            if new:
                check_budget(existing, new, limits[Limit.CHAT_ATTACHMENT_CHARS])
            images = await _images_allowed(uow, actor, [*existing, *new], new)
            project = await project_turn(uow, actor, user_id, limits, project_id, new_chat=conversation_id is None)
        return (question, history, _model_attachments([*existing, *new], new, images=images), new, summary,
                limits[Limit.CHAT_MESSAGE_MAX_CHARS], project)

    async def _save(self, actor: Principal, target: Target, conversation_id: UUID | None, question: str,
                    answer: ChatAnswer, new: Sequence[Attachment] = (), planned: UUID | None = None,
                    sent: Sequence[int] = (), project: ProjectTurn = _NO_PROJECT) -> tuple[UUID, int]:
        """(konuşma, kaydedilen cevabın sırası). `sent`: modele giden geçmişin ileti sıraları; harness özeti
        yenilediyse kapsadığı son iletinin sırasıyla saklanır (AM2). `project`: yeni konuşma o projede; bu arada
        erişim kalktıysa kural `project_to_save`'de."""
        sources = [{"n": s.n, "document_id": str(s.document_id), "filename": s.filename,
                    "heading_path": list(s.heading_path), "page_from": s.page_from} for s in answer.sources]
        stored_action = None
        if answer.pending_action is not None:
            p = answer.pending_action
            stored_action = {"pending": {"id": str(p.id), "connection": p.connection, "tool": p.tool,
                                         "arguments": p.arguments, "expires_at": p.expires_at.isoformat(),
                                         **({"via": list(p.via)} if p.via else {}),
                                         **({"catalog": p.catalog} if p.catalog else {}),
                                         **({"title": p.title} if p.title else {}),
                                         **({"four_eyes": True} if p.four_eyes else {}),
                                         **({"outcome_unknown_before": True} if p.outcome_unknown_before else {})}}
        elif answer.action is not None:
            stored_action = {"decision": {"id": str(answer.action.id), "status": answer.action.status}}
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            steps = steps_to_store(answer.steps, (await uow.effective_limits())[Limit.CONVERSATION_STEPS_CHARS])
            turn = [StoredMessage(0, "user", question),
                    StoredMessage(0, "assistant", answer.answer or "—", sources, action=stored_action, files=[
                        {"id": str(f.id), "name": f.name, "size": f.size, "content_type": f.content_type}
                        for f in answer.files], steps=steps, step_count=len(steps) if steps else None,
                        steps_ms=answer.duration_ms if steps else None)]
            if conversation_id is None:
                await _require_target(uow, target)
                conversation = await uow.conversations.create(
                    user_id, target, title_of(question), planned, await project_to_save(uow, actor, user_id, project))
            else:
                conversation = await uow.conversations.get(user_id, conversation_id, lock=True)
                if conversation is None:              # bu arada silindi: cevap yine döner, yeni konuşmaya yazılır
                    await _require_target(uow, target)
                    conversation = await uow.conversations.create(
                        user_id, target, title_of(question),
                        project_id=await project_to_save(uow, actor, user_id, project))
            if new:                                   # ekler soru iletisine bağlanır (sırası ileti sayısı)
                await uow.attachments.link([a.id for a in new], conversation.id, conversation.message_count)
            await uow.conversations.append(conversation, turn)
            if answer.summary and 0 < answer.summary_covered <= len(sent) and conversation.id == conversation_id:
                await uow.conversations.set_summary(conversation.id, answer.summary, sent[answer.summary_covered - 1])
            await self._capture_question(uow, actor, target, question, answer)
            return conversation.id, conversation.message_count + 1

    async def _capture_question(self, uow: ConversationsUnit, actor: Principal, target: Target, question: str,
                                answer: ChatAnswer) -> None:
        """Soru konuları (ADR-033): yalnızca kurum açtıysa; maskeli soru + kurum tuzlu kişi anahtarı."""
        if target.kind == TargetKind.GENERAL:    # genel asistanın soru konuları yok (ADR-037; asistan istatistiği yok)
            return
        enabled, salt, _, _ = await uow.questions.setting()
        if not enabled or not salt or self._masker is None:
            return
        mask = await self._masker.for_tenant(uow)
        if target.kind == TargetKind.ASSISTANT:
            assistant = await uow.assistants.get(target.ref)
            slug = assistant.slug if assistant else None
        else:
            slug = PORTAL_ASSISTANT.removeprefix("assistant:")
        if slug:
            await uow.questions.capture(slug, person_key(salt, actor.subject),
                                        mask(question, QUESTION_MAX), not_found=answer.not_found is not None)


def _check_project(target: Target, conversation_id: UUID | None, project_id: UUID | None) -> None:
    """Proje (KPA) yalnızca genel hedefte ve yeni sohbette istekten gelir; devamda konuşmanın kaydından."""
    if project_id is not None and (target.kind != TargetKind.GENERAL or conversation_id is not None):
        raise AppError("validation_error", 422, "project_id yalnızca yeni genel sohbette")


def _check_action(target: Target, action: dict[str, Any] | None) -> None:
    if action is not None and target.kind != TargetKind.ASSISTANT:
        raise AppError("validation_error", 422, "Onay kararı yalnızca asistan sohbetinde")


async def _target_name(uow: ConversationsUnit, target: Target) -> str | None:
    """Hedefin adı (asistan ve genel asistan: studio, koleksiyon: knowledge; aynı işlemde). Silinmişse yok. Genel
    asistanda kurumun verdiği ad (IKK), yoksa "Genel asistan"."""
    if target.kind == TargetKind.GENERAL:
        return (await uow.general_assistant.get()).name or GENERAL_NAME
    if target.kind not in (TargetKind.ASSISTANT, TargetKind.COLLECTION):
        return None
    assistant = target.kind == TargetKind.ASSISTANT
    found = await (uow.assistants.get(target.ref) if assistant else uow.collections.get(target.ref))
    return found.name if found else None


async def _require_target(uow: ConversationsUnit, target: Target) -> None:
    """Konuşmanın hedefi (asistan / koleksiyon) bu işlemde hâlâ var (FK yerine yazarken denetim, HS): sahibin
    silmesiyle yarışta yetim konuşma açılmaz."""
    if target.kind not in (TargetKind.ASSISTANT, TargetKind.COLLECTION):
        return                                         # genel sohbet: başka modülde kaydı yok
    assistant = target.kind == TargetKind.ASSISTANT
    found = await (uow.assistants.get(target.ref) if assistant else uow.collections.get(target.ref))
    if found is None:
        what = "Asistan" if target.kind == TargetKind.ASSISTANT else "Koleksiyon"
        raise AppError("not_found", 404, f"{what} bulunamadı")


async def _images_allowed(uow: ConversationsUnit, actor: Principal, attachments: Sequence[Attachment],
                          new: Sequence[Attachment]) -> bool:
    """Kurumun sohbette resim anahtarı (GR, K4; her gönderimde yeniden okunur). Kapalıyken yeni resim 403."""
    if not any(a.image_key for a in attachments):
        return False
    allowed = await uow.limits.get(actor.tenant_id, Limit.IMAGE_INPUT_ALLOWED) == 1
    if not allowed and any(a.image_key for a in new):
        raise not_allowed()
    return allowed


def _model_attachments(attachments: list[Attachment], new: Sequence[Attachment] = (), *,
                       images: bool = False) -> list[dict[str, Any]]:
    """Modele gidecek ekler. Ham dosya (ADR-042) yalnızca süresi dolmamışsa; agent-service kiracı önekini ayrıca
    denetler. Resim (GR): metin yok; ad, bu iletiyle mi geldiği ve kurum açıksa başvurusu (`image_key`; bayt
    yalnızca koşunun ana model çağrısında, kurum önekli okuyucuyla eklenir)."""
    now = datetime.now(UTC)
    current = {a.id for a in new}
    out: list[dict[str, Any]] = []
    for a in attachments:
        if a.image_key:
            out.append({"name": a.filename, "image": True, "current": a.id in current,
                        **({"image_key": a.image_key} if images else {})})
            continue
        out.append({"name": a.filename, "text": a.content,
                    **({"raw_key": a.raw_key} if a.raw_key and a.raw_expires_at and a.raw_expires_at > now else {})})
    return out
