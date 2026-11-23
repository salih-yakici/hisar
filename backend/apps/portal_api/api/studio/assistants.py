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
    AssistantShowcaseOut,
    AssistantUpdateIn,
    AssistantView,
    AvatarPresetIn,
    DefinitionIO,
    DelegateIO,
    EvaluationOut,
    TemplateOut,
    VoiceChannelIO,
)
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.api.views.usage import insights_out
from apps.portal_api.views.assistant_insights_service import AssistantInsightsService
from apps.portal_api.wiring.conversations import get_chat_service, get_conversation_service
from apps.portal_api.wiring.studio import (
    get_appearance_service,
    get_archive_service,
    get_assistants_service,
)
from apps.portal_api.wiring.views import get_assistant_insights_service
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.resource_access import Level
from modules.conversations.contract import Chat, ChatMessage, Conversations, Target, TargetKind
from modules.studio.contract import (
    MAX_UPLOAD_BYTES,
    Assistant,
    AssistantAppearance,
    AssistantArchiving,
    AssistantDefinitions,
    AssistantLevels,
    Definition,
    Delegate,
    Template,
    VoiceChannel,
    access_level,
    available_update,
    can_change_access,
    is_verified,
)

router = APIRouter()


def definition_out(d: Definition) -> DefinitionIO:
    return DefinitionIO(model=d.model, system_prompt=d.system_prompt, tools=list(d.tools),
                        temperature=d.temperature, output_format=d.output_format,  # type: ignore[arg-type]
                        max_tool_calls=d.max_tool_calls, skills=list(d.skills), mcp=list(d.mcp),
                        stream=d.stream, mcp_write=d.mcp_write, code_exec=d.code_exec,
                        api_write=d.api_write, api_auto_tools=list(d.api_auto_tools),  # type: ignore[arg-type]
                        delegates=[DelegateIO(assistant=x.assistant, when=x.when) for x in d.delegates],
                        code_network=d.code_network, planning=d.planning, task_memory=d.task_memory,
                        browser=d.browser, browser_read_only=d.browser_read_only, subtasks=d.subtasks,
                        plan_approval=d.plan_approval, user_memory=d.user_memory, assistant_memory=d.assistant_memory,
                        voice=VoiceChannelIO(**d.voice.to_dict()) if d.voice else None)


def _action(body: AssistantChatIn) -> dict | None:
    """Onay kartındaki karar (ADR-040; OT O4 düzenle / not düş): olduğu gibi, boş alanlar olmadan."""
    return body.action.model_dump(mode="json", exclude_none=True) if body.action else None


def _definition_in(d: DefinitionIO) -> Definition:
    return Definition(d.model, d.system_prompt, tuple(d.tools), d.temperature, d.output_format, d.max_tool_calls,
                      tuple(d.skills), tuple(d.mcp), d.stream, d.mcp_write, d.code_exec,
                      d.api_write, tuple(d.api_auto_tools),
                      tuple(Delegate(x.assistant, x.when) for x in d.delegates), code_network=d.code_network,
                      planning=d.planning, task_memory=d.task_memory, browser=d.browser,
                      browser_read_only=d.browser_read_only, subtasks=d.subtasks, plan_approval=d.plan_approval,
                      user_memory=d.user_memory,
                      assistant_memory=d.assistant_memory,
                      voice=VoiceChannel.from_dict(d.voice.model_dump()) if d.voice else None)




def template_out(t: Template) -> TemplateOut:
    return TemplateOut(slug=t.slug, version=t.version, name=t.name, description=t.description,
                       document_types=list(t.document_types), example_questions=list(t.example_questions),
                       verified=t.verified, definition=definition_out(t.definition), category=t.category,
                       task_prompt=t.task_prompt,
                       evaluation=EvaluationOut(passed=t.evaluation.passed, total=t.evaluation.total,
                                                date=t.evaluation.date) if t.evaluation else None,
                       published_at=t.published_at)


def _card(a: Assistant, catalog: dict[str, Template]) -> dict:
    template = catalog.get(a.template_slug or "")
    return dict(id=a.id, slug=a.slug, model_name=f"assistant:{a.slug}", name=a.name, description=a.description,
                template_slug=a.template_slug, template_name=template.name if template else None,
                verified=is_verified(a, catalog), avatar=a.avatar, published_version=a.published_version,
                published_at=a.published_at, archived_at=a.archived_at, voice=a.published_voice,
                code_exec=a.published_code_exec,          # vitrin: sohbetin çalıştırdığı yayın sürümü (taslak değil)
                example_questions=list(template.example_questions) if template else [])


def assistant_view(a: Assistant, catalog: dict[str, Template],
                   principal: Principal) -> AssistantOut | AssistantShowcaseOut:
    """Kademeye göre (YT3 K7): kullanana vitrin, `görür` ve üstüne tanımın tamamı."""
    level = access_level(principal, a)
    assert level is not None                     # servis yalnızca kullanabildiğini döner
    if level < Level.VIEW:
        return AssistantShowcaseOut(**_card(a, catalog), access="use")
    return assistant_out(a, catalog, principal)


def assistant_out(a: Assistant, catalog: dict[str, Template], principal: Principal) -> AssistantOut:
    """Tanımın tamamı: servis kademeyi (görür ve üstü) denetlemiş olmalı."""
    level = access_level(principal, a)
    assert level is not None and level >= Level.VIEW
    groups = can_change_access(principal)        # kademe grupları yalnızca erişimi değiştirebilene
    return AssistantOut(**_card(a, catalog), access=level.name.lower(),  # type: ignore[arg-type]
                        definition=definition_out(a.definition), collection_ids=list(a.collection_ids),
                        created_at=a.created_at, updated_at=a.updated_at,
                        has_unpublished_changes=a.has_unpublished_changes, draft_changed_at=a.draft_changed_at,
                        test_version=a.test_version, allowed_groups=list(a.allowed_groups),
                        view_groups=list(a.view_groups) if groups else None,
                        edit_groups=list(a.edit_groups) if groups else None,
                        delete_groups=list(a.delete_groups) if groups else None,
                        template_update=available_update(a, catalog.get(a.template_slug or "")))


async def tenant_templates(principal: Principal = Depends(current_principal),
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


@router.get("/assistants", response_model=list[AssistantView])
async def list_assistants(principal: Principal = Depends(current_principal),
                          svc: AssistantDefinitions = Depends(get_assistants_service)):
    """Kullanabildikleri: kademe başına vitrin (`access: use`) ya da tanım (YT3 K7)."""
    templates = await svc.templates(principal)
    return [assistant_view(a, templates, principal) for a in await svc.list(principal)]


@router.post("/assistants", response_model=AssistantOut, status_code=201)
async def create(body: AssistantCreateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantDefinitions = Depends(get_assistants_service)):
    created = await svc.create(principal, body.template_slug, body.name, body.collection_ids, body.description, None,
                               _definition_in(body.definition) if body.definition else None)
    return assistant_out(created, await svc.templates(principal), principal)


@router.get("/assistants/{assistant_id}", response_model=AssistantView)
async def get(assistant_id: UUID, principal: Principal = Depends(current_principal),
              svc: AssistantDefinitions = Depends(get_assistants_service)):
    """Kullanana vitrin, `görür` ve üstüne tanım (YT3 K7); kullanamayana 404."""
    return assistant_view(await svc.get(principal, assistant_id), await svc.templates(principal), principal)


@router.put("/assistants/{assistant_id}", response_model=AssistantOut)
async def update(assistant_id: UUID, body: AssistantUpdateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantDefinitions = Depends(get_assistants_service)):
    updated = await svc.update(principal, assistant_id, body.name, body.description,
                               _definition_in(body.definition), body.collection_ids)
    return assistant_out(updated, await svc.templates(principal), principal)


@router.put("/assistants/{assistant_id}/access", response_model=AssistantOut)
async def set_access(assistant_id: UUID, body: AssistantAccessIn, principal: Principal = Depends(current_principal),
                     svc: AssistantDefinitions = Depends(get_assistants_service)):
    """Kademe grupları (AY; YT3, yalnızca studio.assistants.manage): yayın gerektirmez, hemen bütün kanallarda."""
    updated = await svc.set_access(principal, assistant_id, AssistantLevels(
        body.allowed_groups, body.view_groups, body.edit_groups, body.delete_groups))
    return assistant_out(updated, await svc.templates(principal), principal)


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
                 svc: AssistantArchiving = Depends(get_archive_service)):
    """Kalıcı silme (owner): yalnızca arşivdeki ve kullanılmayan asistan. Belleği olayla aynı işlemde (AM5): aynı adla
    açılan yeni asistan eskisinin notlarını görmesin."""
    await svc.delete(principal, assistant_id)
    return Response(status_code=204)


# --- avatar (ADR-039) -----------------------------------------------------------------------------------


@router.put("/assistants/{assistant_id}/avatar", response_model=AssistantOut)
async def set_avatar(assistant_id: UUID, body: AvatarPresetIn, principal: Principal = Depends(current_principal),
                     svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(tenant_templates)):
    """Hazır YZ avatarı seç (owner/admin)."""
    return assistant_out(await svc.set_avatar_preset(principal, assistant_id, body.preset), catalog, principal)


@router.post(
    "/assistants/{assistant_id}/avatar/upload",
    response_model=AssistantOut,
    openapi_extra=UPLOAD_BODY,
)
async def upload_avatar(assistant_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                        svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(tenant_templates)):
    """Kendi avatarını yükle (owner/admin): PNG / JPEG / WebP, ≤ 1 MB, en az 256×256, kareye yakın. Sunucu kare
    kırpar ve 256×256 WebP'ye çevirir (meta veri silinir). Gövde boyutu okunmadan denetlenir."""
    too_large = AppError("avatar_too_large", 413, "Görsel en fazla 1 MB olabilir")
    async with single_file(request, MAX_UPLOAD_BYTES, too_large) as file:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
    return assistant_out(await svc.upload_avatar(principal, assistant_id, data), catalog, principal)


@router.delete("/assistants/{assistant_id}/avatar", response_model=AssistantOut)
async def reset_avatar(assistant_id: UUID, principal: Principal = Depends(current_principal),
                       svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(tenant_templates)):
    """Varsayılan (addan türetilen hazır) avatara dön; yüklenmiş görsel silinir."""
    return assistant_out(await svc.reset_avatar(principal, assistant_id), catalog, principal)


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
        return chat_out(await conversations.ask(principal, Target(TargetKind.ASSISTANT, assistant_id),
                                                body.conversation_id, body.message, body.attachment_ids,
                                                _action(body)))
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
            principal, Target(TargetKind.ASSISTANT, assistant_id), body.conversation_id, body.message,
            body.attachment_ids, _action(body)))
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
