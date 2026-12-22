from datetime import date
from typing import Any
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
from apps.shared.api.templates import DefinitionIO, TemplateOut
from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.resource_access import Level
from modules.conversations.contract import Chat, ChatMessage, Conversations, Target, TargetKind
from modules.inference.contract import ModelCatalog
from modules.studio.contract import (
    MAX_UPLOAD_BYTES,
    Assistant,
    AssistantAppearance,
    AssistantArchiving,
    AssistantDefinitions,
    AssistantLevels,
    Definition,
    Template,
    access_level,
    available_update,
    can_change_access,
    is_verified,
)

router = APIRouter()


def _action(body: AssistantChatIn) -> dict[str, Any] | None:
    """Onay kartındaki karar (ADR-040; OT O4 düzenle / not düş): olduğu gibi, boş alanlar olmadan."""
    return body.action.model_dump(mode="json", exclude_none=True) if body.action else None


def definition_in(d: DefinitionIO) -> Definition:
    return Definition.from_dict(d.model_dump())


def vision_roles(principal: Principal = Depends(current_principal),
                 models: ModelCatalog = Depends(get_model_catalog)) -> frozenset[str]:
    """Kurumun resim gören model rolleri (GR; inference `available_models` `vision`): vitrin, tam görünüm ve genel
    asistanın `image_input` alanı. Kurum anahtarı (`image_input_allowed`) ayrı, kısıtlardan."""
    return frozenset(m.role for m in models.available_models(principal.tenant_id) if m.vision is not None)


def _card(a: Assistant, catalog: dict[str, Template], vision: frozenset[str]) -> dict[str, object]:
    """Vitrinin görünümden adı ya da biçimi değişen alanları (aynı adlılar `from_attributes` ile)."""
    template = catalog.get(a.template_slug or "")
    return {"model_name": f"assistant:{a.slug}", "template_name": template.name if template else None,
            "verified": is_verified(a, catalog), "voice": a.published_voice,
            "code_exec": a.published_code_exec,     # vitrin: sohbetin çalıştırdığı yayın sürümü (taslak değil)
            "image_input": None if a.published_model is None else a.published_model in vision,     # GR, yayından
            "example_questions": list(template.example_questions) if template else []}


def assistant_view(a: Assistant, catalog: dict[str, Template], principal: Principal,
                   vision: frozenset[str]) -> AssistantOut | AssistantShowcaseOut:
    """Kademeye göre (YT3 K7): kullanana vitrin, `görür` ve üstüne tanımın tamamı."""
    level = access_level(principal, a)
    assert level is not None                     # servis yalnızca kullanabildiğini döner
    if level < Level.VIEW:
        return AssistantShowcaseOut.of(a, **_card(a, catalog, vision), access="use")
    return assistant_out(a, catalog, principal, vision)


def assistant_out(a: Assistant, catalog: dict[str, Template], principal: Principal,
                  vision: frozenset[str]) -> AssistantOut:
    """Tanımın tamamı: servis kademeyi (görür ve üstü) denetlemiş olmalı."""
    level = access_level(principal, a)
    assert level is not None and level >= Level.VIEW
    groups = can_change_access(principal)        # kademe grupları yalnızca erişimi değiştirebilene
    return AssistantOut.of(a, **_card(a, catalog, vision), access=level.name.lower(),
                           view_groups=a.view_groups if groups else None,
                           edit_groups=a.edit_groups if groups else None,
                           delete_groups=a.delete_groups if groups else None,
                           template_update=available_update(a, catalog.get(a.template_slug or "")))


async def tenant_templates(principal: Principal = Depends(current_principal),
                     svc: AssistantDefinitions = Depends(get_assistants_service)) -> dict[str, Template]:
    """Kurumun kataloğu (yerleşik + operatör şablonları, SK): şablon adı ve "doğrulanmış" rozeti için."""
    return await svc.templates(principal)


@router.get("/catalog/assistants", response_model=list[TemplateOut])
async def catalog(principal: Principal = Depends(current_principal),
                  svc: AssistantDefinitions = Depends(get_assistants_service)):
    return [TemplateOut.model_validate(t) for t in await svc.catalog(principal)]


@router.post("/assistants/preview/chat", response_model=ChatOut)
async def preview_chat(body: AssistantPreviewChatIn, principal: Principal = Depends(current_principal),
                       svc: Chat = Depends(get_chat_service)):
    """Kaydedilmemiş asistanı dene (adım adım form). /assistants/{id}'den önce tanımlı olmalı."""
    result = await svc.ask_preview(principal, definition_in(body.draft.definition), body.draft.collection_ids,
                                   [ChatMessage(m.role, m.content) for m in body.messages])
    return chat_out(result)


@router.post("/assistants/preview/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def preview_chat_stream(body: AssistantPreviewChatIn, principal: Principal = Depends(current_principal),
                              svc: Chat = Depends(get_chat_service)):
    """Akışlı deneme (SSE): delta / step / done / error olayları (docs/03 › Akış)."""
    return await sse_response(await svc.stream_preview(principal, definition_in(body.draft.definition),
                                                       body.draft.collection_ids,
                                                       [ChatMessage(m.role, m.content) for m in body.messages]))


@router.get("/assistants", response_model=list[AssistantView])
async def list_assistants(principal: Principal = Depends(current_principal),
                          svc: AssistantDefinitions = Depends(get_assistants_service),
                          vision: frozenset[str] = Depends(vision_roles)):
    """Kullanabildikleri: kademe başına vitrin (`access: use`) ya da tanım (YT3 K7)."""
    templates = await svc.templates(principal)
    return [assistant_view(a, templates, principal, vision) for a in await svc.list(principal)]


@router.post("/assistants", response_model=AssistantOut, status_code=201)
async def create(body: AssistantCreateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantDefinitions = Depends(get_assistants_service),
                 vision: frozenset[str] = Depends(vision_roles)):
    created = await svc.create(principal, body.template_slug, body.name, body.collection_ids, body.description, None,
                               definition_in(body.definition) if body.definition else None)
    return assistant_out(created, await svc.templates(principal), principal, vision)


@router.get("/assistants/{assistant_id}", response_model=AssistantView)
async def get(assistant_id: UUID, principal: Principal = Depends(current_principal),
              svc: AssistantDefinitions = Depends(get_assistants_service),
              vision: frozenset[str] = Depends(vision_roles)):
    """Kullanana vitrin, `görür` ve üstüne tanım (YT3 K7); kullanamayana 404."""
    return assistant_view(await svc.get(principal, assistant_id), await svc.templates(principal), principal, vision)


@router.put("/assistants/{assistant_id}", response_model=AssistantOut)
async def update(assistant_id: UUID, body: AssistantUpdateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantDefinitions = Depends(get_assistants_service),
                 vision: frozenset[str] = Depends(vision_roles)):
    updated = await svc.update(principal, assistant_id, body.name, body.description,
                               definition_in(body.definition), body.collection_ids)
    return assistant_out(updated, await svc.templates(principal), principal, vision)


@router.put("/assistants/{assistant_id}/access", response_model=AssistantOut)
async def set_access(assistant_id: UUID, body: AssistantAccessIn, principal: Principal = Depends(current_principal),
                     svc: AssistantDefinitions = Depends(get_assistants_service),
                     vision: frozenset[str] = Depends(vision_roles)):
    """Kademe grupları (AY; YT3, yalnızca studio.assistants.manage): yayın gerektirmez, hemen bütün kanallarda."""
    updated = await svc.set_access(principal, assistant_id, AssistantLevels(
        body.allowed_groups, body.view_groups, body.edit_groups, body.delete_groups))
    return assistant_out(updated, await svc.templates(principal), principal, vision)


# --- arşiv (AR, ADR-074) ---------------------------------------------------------------------------------
@router.get("/assistants/{assistant_id}/archive-impact", response_model=ArchiveImpactOut)
async def archive_impact(assistant_id: UUID, principal: Principal = Depends(current_principal),
                         svc: AssistantArchiving = Depends(get_archive_service)):
    impact = await svc.impact(principal, assistant_id)
    return ArchiveImpactOut.model_validate(impact)


@router.post("/assistants/{assistant_id}/archive", status_code=204)
async def archive(assistant_id: UUID, body: ArchiveIn, principal: Principal = Depends(current_principal),
                  svc: AssistantArchiving = Depends(get_archive_service)):
    """Arşivle (owner/admin): hiçbir kanalda çalışmaz; süren koşu varsa 409 `assistant_busy` (ya da iptal et)."""
    await svc.archive(principal, assistant_id, **body.model_dump(include={"cancel_runs"}))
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
                  catalog: dict[str, Template] = Depends(tenant_templates),
                  vision: frozenset[str] = Depends(vision_roles)):
    """Hazır YZ avatarı seç (owner/admin)."""
    return assistant_out(await svc.set_avatar_preset(principal, assistant_id, body.preset), catalog, principal, vision)


@router.post(
    "/assistants/{assistant_id}/avatar/upload",
    response_model=AssistantOut,
    openapi_extra=UPLOAD_BODY,
)
async def upload_avatar(assistant_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                        svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(tenant_templates),
                  vision: frozenset[str] = Depends(vision_roles)):
    """Kendi avatarını yükle (owner/admin): PNG / JPEG / WebP, ≤ 1 MB, en az 256×256, kareye yakın. Sunucu kare
    kırpar ve 256×256 WebP'ye çevirir (meta veri silinir). Gövde boyutu okunmadan denetlenir."""
    too_large = AppError("avatar_too_large", 413, "Görsel en fazla 1 MB olabilir")
    async with single_file(request, MAX_UPLOAD_BYTES, too_large) as file:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
    return assistant_out(await svc.upload_avatar(principal, assistant_id, data), catalog, principal, vision)


@router.delete("/assistants/{assistant_id}/avatar", response_model=AssistantOut)
async def reset_avatar(assistant_id: UUID, principal: Principal = Depends(current_principal),
                       svc: AssistantAppearance = Depends(get_appearance_service),
                  catalog: dict[str, Template] = Depends(tenant_templates),
                  vision: frozenset[str] = Depends(vision_roles)):
    """Varsayılan (addan türetilen hazır) avatara dön; yüklenmiş görsel silinir."""
    return assistant_out(await svc.reset_avatar(principal, assistant_id), catalog, principal, vision)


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
    draft = (definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    attachments = await conversations.draft_attachments(principal, body.attachment_ids) if draft else None
    result = await svc.ask_assistant(principal, assistant_id,
                                     [ChatMessage(m.role, m.content) for m in body.stateless()], draft,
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
    draft = (definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    messages = [ChatMessage(m.role, m.content) for m in body.stateless()]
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
    return insights_out(await svc.insights(principal, assistant_id, start, end))
