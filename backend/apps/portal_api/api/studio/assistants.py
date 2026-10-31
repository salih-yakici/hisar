from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse

from apps.portal_api.api.conversations.chat_io import chat_out, sse_response
from apps.portal_api.api.conversations.schemas import ChatOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import AssistantInsightsOut
from apps.portal_api.api.studio.schemas import (
    ArchiveImpactOut,
    ArchiveIn,
    AssistantAccessIn,
    AssistantChatIn,
    AssistantCreateIn,
    AssistantOut,
    AssistantPreviewChatIn,
    AssistantUpdateIn,
    AssistantVersionDetailOut,
    AssistantVersionOut,
    AvatarPresetIn,
    DefinitionIO,
    DelegateIO,
    EvaluationOut,
    LastEvalOut,
    PublishCheckOut,
    PublishIn,
    RestoreIn,
    RuleResultOut,
    SkillUpdateOut,
    TemplateOut,
    VersionSkillOut,
)
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.api.views.usage import insights_out
from apps.portal_api.views.assistant_insights_service import AssistantInsightsService
from apps.portal_api.wiring.conversations import get_chat_service, get_conversation_service
from apps.portal_api.wiring.harness import get_memory_service
from apps.portal_api.wiring.studio import (
    get_appearance_service,
    get_archive_service,
    get_assistants_service,
    get_publishing_service,
)
from apps.portal_api.wiring.views import get_assistant_insights_service
from hisar_core.identity import Principal
from modules.conversations.contract import Chat, ChatMessage, Conversations, Target
from modules.harness.services.memory import MemoryService
from modules.studio.contract import (
    MAX_UPLOAD_BYTES,
    Assistant,
    AssistantAppearance,
    AssistantArchiving,
    AssistantDefinitions,
    AssistantPublishing,
    Definition,
    Delegate,
    Template,
    available_update,
    from_snapshot,
    is_verified,
)

router = APIRouter()


def definition_out(d: Definition) -> DefinitionIO:
    return DefinitionIO(model=d.model, system_prompt=d.system_prompt, tools=list(d.tools),  # type: ignore[arg-type]
                        temperature=d.temperature, output_format=d.output_format,  # type: ignore[arg-type]
                        max_tool_calls=d.max_tool_calls, skills=list(d.skills), mcp=list(d.mcp),
                        stream=d.stream, mcp_write=d.mcp_write, code_exec=d.code_exec,
                        api_write=d.api_write, api_auto_tools=list(d.api_auto_tools),  # type: ignore[arg-type]
                        delegates=[DelegateIO(assistant=x.assistant, when=x.when) for x in d.delegates],
                        code_network=d.code_network, planning=d.planning, task_memory=d.task_memory,
                        browser=d.browser, subtasks=d.subtasks, plan_approval=d.plan_approval,
                        user_memory=d.user_memory, assistant_memory=d.assistant_memory)


def _action(body: AssistantChatIn) -> dict | None:
    """Onay kartındaki karar (ADR-040; OT O4 düzenle / not düş): olduğu gibi, boş alanlar olmadan."""
    return body.action.model_dump(mode="json", exclude_none=True) if body.action else None


def _definition_in(d: DefinitionIO) -> Definition:
    return Definition(d.model, d.system_prompt, tuple(d.tools), d.temperature, d.output_format, d.max_tool_calls,
                      tuple(d.skills), tuple(d.mcp), d.stream, d.mcp_write, d.code_exec,
                      d.api_write, tuple(d.api_auto_tools),
                      tuple(Delegate(x.assistant, x.when) for x in d.delegates), code_network=d.code_network,
                      planning=d.planning, task_memory=d.task_memory, browser=d.browser, subtasks=d.subtasks,
                      plan_approval=d.plan_approval, user_memory=d.user_memory,
                      assistant_memory=d.assistant_memory)




def template_out(t: Template) -> TemplateOut:
    return TemplateOut(slug=t.slug, version=t.version, name=t.name, description=t.description,
                       document_types=list(t.document_types), example_questions=list(t.example_questions),
                       verified=t.verified, definition=definition_out(t.definition), category=t.category,
                       task_prompt=t.task_prompt,
                       evaluation=EvaluationOut(passed=t.evaluation.passed, total=t.evaluation.total,
                                                date=t.evaluation.date) if t.evaluation else None,
                       published_at=t.published_at)


def assistant_out(a: Assistant, catalog: dict[str, Template]) -> AssistantOut:
    template = catalog.get(a.template_slug or "")
    return AssistantOut(id=a.id, slug=a.slug, model_name=f"assistant:{a.slug}", name=a.name,
                        description=a.description, template_slug=a.template_slug,
                        template_name=template.name if template else None, verified=is_verified(a, catalog),
                        definition=definition_out(a.definition), collection_ids=list(a.collection_ids),
                        created_at=a.created_at, updated_at=a.updated_at, avatar=a.avatar,
                        published_version=a.published_version, published_at=a.published_at,
                        has_unpublished_changes=a.has_unpublished_changes, draft_changed_at=a.draft_changed_at,
                        test_version=a.test_version, allowed_groups=list(a.allowed_groups),
                        archived_at=a.archived_at, template_update=available_update(a, template))


async def _templates(principal: Principal = Depends(current_principal),
                     svc: AssistantDefinitions = Depends(get_assistants_service)) -> dict[str, Template]:
    """Kurumun kataloğu (yerleşik + operatör şablonları, SK): şablon adı ve "doğrulanmış" rozeti için."""
    return await svc.templates(principal)


@router.get("/catalog/assistants", response_model=list[TemplateOut])
async def catalog(principal: Principal = Depends(current_principal),
                  svc: AssistantDefinitions = Depends(get_assistants_service)):
    return [template_out(t) for t in await svc.catalog(principal)]



@router.post("/assistants/preview/chat", response_model=ChatOut)
async def preview_chat(body: AssistantPreviewChatIn, principal: Principal = Depends(current_principal),
                       svc: Chat = Depends(get_chat_service)):
    """Kaydedilmemiş asistanı dene (adım adım form). /assistants/{id}'den önce tanımlı olmalı."""
    result = await svc.ask_preview(principal, _definition_in(body.draft.definition), body.draft.collection_ids,
                                   [ChatMessage(m.role, m.content) for m in body.messages])
    return chat_out(result)


@router.post("/assistants/preview/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def preview_chat_stream(body: AssistantPreviewChatIn, principal: Principal = Depends(current_principal),
                              svc: Chat = Depends(get_chat_service)):
    """Akışlı deneme (SSE): delta / step / done / error olayları (docs/03 › Akış)."""
    return await sse_response(await svc.stream_preview(principal, _definition_in(body.draft.definition),
                                                       body.draft.collection_ids,
                                                       [ChatMessage(m.role, m.content) for m in body.messages]))


@router.get("/assistants", response_model=list[AssistantOut])
async def list_assistants(principal: Principal = Depends(current_principal),
                          svc: AssistantDefinitions = Depends(get_assistants_service)):
    templates = await svc.templates(principal)
    return [assistant_out(a, templates) for a in await svc.list(principal)]


@router.post("/assistants", response_model=AssistantOut, status_code=201)
async def create(body: AssistantCreateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantDefinitions = Depends(get_assistants_service)):
    created = await svc.create(principal, body.template_slug, body.name, body.collection_ids, body.description, None,
                               _definition_in(body.definition) if body.definition else None)
    return assistant_out(created, await svc.templates(principal))


@router.get("/assistants/{assistant_id}", response_model=AssistantOut)
async def get(assistant_id: UUID, principal: Principal = Depends(current_principal),
              svc: AssistantDefinitions = Depends(get_assistants_service)):
    return assistant_out(await svc.get(principal, assistant_id), await svc.templates(principal))


@router.put("/assistants/{assistant_id}", response_model=AssistantOut)
async def update(assistant_id: UUID, body: AssistantUpdateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantDefinitions = Depends(get_assistants_service)):
    updated = await svc.update(principal, assistant_id, body.name, body.description,
                               _definition_in(body.definition), body.collection_ids)
    return assistant_out(updated, await svc.templates(principal))


@router.put("/assistants/{assistant_id}/access", response_model=AssistantOut)
async def set_access(assistant_id: UUID, body: AssistantAccessIn, principal: Principal = Depends(current_principal),
                     svc: AssistantDefinitions = Depends(get_assistants_service)):
    """Kimler kullanabilir (AY, owner/admin): yayın gerektirmez, hemen bütün kanallarda geçerli."""
    updated = await svc.set_access(principal, assistant_id, body.allowed_groups)
    return assistant_out(updated, await svc.templates(principal))


# --- arşiv (AR, ADR-074) ---------------------------------------------------------------------------------
@router.get("/assistants/{assistant_id}/archive-impact", response_model=ArchiveImpactOut)
async def archive_impact(assistant_id: UUID, principal: Principal = Depends(current_principal),
                         svc: AssistantArchiving = Depends(get_archive_service)):
    impact = await svc.impact(principal, assistant_id)
    return ArchiveImpactOut(busy_runs=impact.busy_runs, tasks=impact.tasks, delegated_by=list(impact.delegated_by),
                            embed_enabled=impact.embed_enabled, api_calls_30d=impact.api_calls_30d)


@router.post("/assistants/{assistant_id}/archive", status_code=204)
async def archive(assistant_id: UUID, body: ArchiveIn, principal: Principal = Depends(current_principal),
                  svc: AssistantArchiving = Depends(get_archive_service)):
    """Arşivle (owner/admin): hiçbir kanalda çalışmaz; süren koşu varsa 409 `assistant_busy` (ya da iptal et)."""
    await svc.archive(principal, assistant_id, body.cancel_runs)
    return Response(status_code=204)


@router.post("/assistants/{assistant_id}/unarchive", status_code=204)
async def unarchive(assistant_id: UUID, principal: Principal = Depends(current_principal),
                    svc: AssistantArchiving = Depends(get_archive_service)):
    await svc.unarchive(principal, assistant_id)
    return Response(status_code=204)


@router.delete("/assistants/{assistant_id}", status_code=204)
async def delete(assistant_id: UUID, principal: Principal = Depends(current_principal),
                 svc: AssistantArchiving = Depends(get_archive_service),
                 assistants: AssistantDefinitions = Depends(get_assistants_service),
                 memory: MemoryService = Depends(get_memory_service)):
    """Kalıcı silme (owner): yalnızca arşivdeki ve kullanılmayan asistan. Asistan belleği de gider (AM5): aynı adla
    açılan yeni asistan eskisinin notlarını görmesin."""
    slug = (await assistants.get(principal, assistant_id)).slug
    await svc.delete(principal, assistant_id)
    await memory.forget_assistant(principal, slug)
    return Response(status_code=204)


# --- avatar (ADR-039) -----------------------------------------------------------------------------------


@router.put("/assistants/{assistant_id}/avatar", response_model=AssistantOut)
async def set_avatar(assistant_id: UUID, body: AvatarPresetIn, principal: Principal = Depends(current_principal),
                     svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(_templates)):
    """Hazır YZ avatarı seç (owner/admin)."""
    return assistant_out(await svc.set_avatar_preset(principal, assistant_id, body.preset), catalog)


@router.post(
    "/assistants/{assistant_id}/avatar/upload",
    response_model=AssistantOut,
    openapi_extra=UPLOAD_BODY,
)
async def upload_avatar(assistant_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                        svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(_templates)):
    """Kendi avatarını yükle (owner/admin): PNG / JPEG / WebP, ≤ 1 MB, en az 256×256, kareye yakın. Sunucu kare
    kırpar ve 256×256 WebP'ye çevirir (meta veri silinir). Gövde boyutu okunmadan denetlenir."""
    async with single_file(request, MAX_UPLOAD_BYTES, ("avatar_too_large", "Görsel en fazla 1 MB olabilir")) as file:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
    return assistant_out(await svc.upload_avatar(principal, assistant_id, data), catalog)


@router.delete("/assistants/{assistant_id}/avatar", response_model=AssistantOut)
async def reset_avatar(assistant_id: UUID, principal: Principal = Depends(current_principal),
                       svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(_templates)):
    """Varsayılan (addan türetilen hazır) avatara dön; yüklenmiş görsel silinir."""
    return assistant_out(await svc.reset_avatar(principal, assistant_id), catalog)


@router.get("/assistants/{assistant_id}/avatar.webp", response_class=Response,
            responses={200: {"content": {"image/webp": {}}}})
async def avatar_image(assistant_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                       svc: AssistantAppearance = Depends(get_appearance_service)):
    """Yüklenmiş avatar (kurumun herkesi). ETag ile önbellek; görsel değişince adres sorgusu da değişir."""
    image, sha = await svc.avatar_image(principal, assistant_id)
    etag = f'"{sha}"'
    headers = {"ETag": etag, "Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(image, media_type="image/webp", headers=headers)


@router.post("/assistants/{assistant_id}/chat", response_model=ChatOut)
async def chat(assistant_id: UUID, body: AssistantChatIn, principal: Principal = Depends(current_principal),
               svc: Chat = Depends(get_chat_service),
               conversations: Conversations = Depends(get_conversation_service)):
    """`message` (+ `conversation_id`): konuşma geçmişiyle, sunucuda saklanır (ADR-032); `messages`: durumsuz."""
    if body.message is not None:
        return chat_out(await conversations.ask(principal, Target("assistant", assistant_id), body.conversation_id,
                                                body.message, body.attachment_ids, _action(body)))
    draft = (_definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    attachments = await conversations.draft_attachments(principal, body.attachment_ids) if draft else None
    result = await svc.ask_assistant(principal, assistant_id,
                                     [ChatMessage(m.role, m.content) for m in body.messages], draft,
                                     attachments=attachments)
    return chat_out(result)


@router.post("/assistants/{assistant_id}/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(assistant_id: UUID, body: AssistantChatIn, principal: Principal = Depends(current_principal),
                      svc: Chat = Depends(get_chat_service),
                      conversations: Conversations = Depends(get_conversation_service)):
    """Akışlı asistan sohbeti (SSE). Asistanın `stream` ayarı ya da platform kapalıysa tek parça."""
    if body.message is not None:
        return await sse_response(await conversations.stream(
            principal, Target("assistant", assistant_id), body.conversation_id, body.message, body.attachment_ids,
            _action(body)))
    draft = (_definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    messages = [ChatMessage(m.role, m.content) for m in body.messages]
    # Taslak denemesinde ekler (SB): gönderilmemiş ekler modele gider, konuşmaya bağlanmaz
    attachments = await conversations.draft_attachments(principal, body.attachment_ids) if draft else None
    return await sse_response(await svc.stream_assistant(principal, assistant_id, messages, draft,
                                                         attachments=attachments))


@router.get("/assistants/{assistant_id}/insights", response_model=AssistantInsightsOut)
async def insights(assistant_id: UUID, start: date | None = None, end: date | None = None,
                   principal: Principal = Depends(current_principal),
                   svc: AssistantInsightsService = Depends(get_assistant_insights_service)):
    """Asistan detayı (owner/admin): kullanım, sağlık, son kalite skorları, bağlantılar, soru konuları (ADR-033),
    memnuniyet sayıları (ADR-036)."""
    return insights_out(await svc.insights(principal, assistant_id, start, end, date.today()))


# --- yaşam döngüsü (ADR-043) -------------------------------------------------------------------------------
@router.get("/assistants/{assistant_id}/publish-check", response_model=PublishCheckOut)
async def publish_check(assistant_id: UUID, principal: Principal = Depends(current_principal),
                        svc: AssistantPublishing = Depends(get_publishing_service)):
    """Yayın penceresi: değişiklik, son değerlendirme (bu taslakla mı), kurumun kuralları."""
    c = await svc.publish_check(principal, assistant_id)
    return PublishCheckOut(
        has_changes=c.has_changes, can_publish=c.can_publish,
        last_eval=LastEvalOut(score=c.last_eval.score, finished_at=c.last_eval.finished_at,
                              matches_draft=c.eval_matches_draft) if c.last_eval else None,
        rules=[RuleResultOut(rule=r.rule, ok=r.ok, detail=r.detail) for r in c.rules],  # type: ignore[arg-type]
        skill_updates=[SkillUpdateOut(slug=u.slug, name=u.name, published_version=u.published_version,
                                      current_version=u.current_version) for u in c.skill_updates],
        needs_approval=c.needs_approval)


@router.post("/assistants/{assistant_id}/publish", response_model=AssistantOut)
async def publish(assistant_id: UUID, body: PublishIn, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service),
                  catalog: dict[str, Template] = Depends(_templates)):
    """Taslağı yeni sürüm olarak yayınla: `all` → Sohbet, API ve gömülü pencere bu sürümü çalıştırır; `test` →
    yalnızca test ortamı (`assistant:<ad>@test`, testteki gömme)."""
    return assistant_out(await svc.publish(principal, assistant_id, body.note, body.target), catalog)


@router.get("/assistants/{assistant_id}/promote-check", response_model=PublishCheckOut)
async def promote_check(assistant_id: UUID, principal: Principal = Depends(current_principal),
                        svc: AssistantPublishing = Depends(get_publishing_service)):
    """"Üretime al" penceresi (ADR-047): test sürümü ve kurumun kuralları (test sürümüyle)."""
    c = await svc.promote_check(principal, assistant_id)
    return PublishCheckOut(
        has_changes=c.has_changes, can_publish=c.can_publish,
        last_eval=LastEvalOut(score=c.last_eval.score, finished_at=c.last_eval.finished_at,
                              matches_draft=c.eval_matches_draft) if c.last_eval else None,
        rules=[RuleResultOut(rule=r.rule, ok=r.ok, detail=r.detail) for r in c.rules],  # type: ignore[arg-type]
        skill_updates=[], needs_approval=c.needs_approval)


@router.post("/assistants/{assistant_id}/promote", response_model=AssistantOut)
async def promote(assistant_id: UUID, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service),
                  catalog: dict[str, Template] = Depends(_templates)):
    """Test sürümünü üretime al (yeni sürüm açılmaz)."""
    return assistant_out(await svc.promote(principal, assistant_id), catalog)


@router.get("/assistants/{assistant_id}/versions", response_model=list[AssistantVersionOut])
async def versions(assistant_id: UUID, principal: Principal = Depends(current_principal),
                   svc: AssistantPublishing = Depends(get_publishing_service)):
    assistant, found = await svc.versions(principal, assistant_id)
    return [_version_out(v, assistant.published_version, assistant.test_version) for v in found]


@router.get("/assistants/{assistant_id}/versions/{version}", response_model=AssistantVersionDetailOut)
async def version(assistant_id: UUID, version: int, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service)):
    v = await svc.version(principal, assistant_id, version)
    skills = [VersionSkillOut(slug=k.slug, name=k.name, version=k.version, source=k.source)  # type: ignore[arg-type]
              for k in (from_snapshot(slug, e) for slug, e in (v.skills_snapshot or {}).items()
                        if not isinstance(e, str)) if k is not None]
    return AssistantVersionDetailOut(**_version_out(v, None).model_dump(), skills=skills,
                                     definition=definition_out(v.definition), collection_ids=list(v.collection_ids))


@router.post("/assistants/{assistant_id}/versions/{version}/restore", response_model=AssistantOut)
async def restore(assistant_id: UUID, version: int, body: RestoreIn, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service),
                  catalog: dict[str, Template] = Depends(_templates)):
    """Eski sürüme dön: içeriği yeni sürüm olarak yayınlanır, taslak da ona eşitlenir."""
    return assistant_out(await svc.restore(principal, assistant_id, version, body.note), catalog)


def _version_out(v, active: int | None, test: int | None = None) -> AssistantVersionOut:
    return AssistantVersionOut(version=v.version, note=v.note, published_by=v.published_by,
                               published_at=v.published_at, fingerprint=v.fingerprint, active=v.version == active,
                               test=v.version == test)
