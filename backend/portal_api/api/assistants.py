from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from hisar_core.assistants import Definition, Template
from hisar_core.identity import Principal
from portal_api.api.chat_io import chat_out, sse_response
from portal_api.api.schemas import (
    AssistantChatIn,
    AssistantCreateIn,
    AssistantHealthOut,
    AssistantInsightsOut,
    AssistantOut,
    AssistantPreviewChatIn,
    AssistantUpdateIn,
    ChatOut,
    ConnectionHealthOut,
    DefinitionIO,
    EvalScoreOut,
    EvaluationOut,
    GuardBlocksOut,
    QuestionTopicOut,
    RecentErrorOut,
    SatisfactionOut,
    SkillOut,
    TemplateOut,
    UsageDayOut,
)
from portal_api.api.security import current_principal
from portal_api.api.usage import metrics_out
from portal_api.config import get_portal_settings
from portal_api.dependencies import (
    get_assistant_insights_service,
    get_assistants_service,
    get_chat_service,
    get_conversation_service,
)
from portal_api.domain.assistant import Assistant, is_verified
from portal_api.domain.chat import ChatMessage
from portal_api.domain.conversation import Target
from portal_api.services.assistant_insights_service import AssistantInsightsService
from portal_api.services.assistants_service import AssistantsService
from portal_api.services.chat_service import ChatService
from portal_api.services.conversation_service import ConversationService

router = APIRouter()


def _definition_out(d: Definition) -> DefinitionIO:
    return DefinitionIO(model=d.model, system_prompt=d.system_prompt, tools=list(d.tools),  # type: ignore[arg-type]
                        temperature=d.temperature, output_format=d.output_format,  # type: ignore[arg-type]
                        max_tool_calls=d.max_tool_calls, skills=list(d.skills), mcp=list(d.mcp),
                        stream=d.stream)


def _definition_in(d: DefinitionIO) -> Definition:
    return Definition(d.model, d.system_prompt, tuple(d.tools), d.temperature, d.output_format, d.max_tool_calls,
                      tuple(d.skills), tuple(d.mcp), d.stream)




def _template_out(t: Template) -> TemplateOut:
    return TemplateOut(slug=t.slug, version=t.version, name=t.name, description=t.description,
                       document_types=list(t.document_types), example_questions=list(t.example_questions),
                       verified=t.verified, definition=_definition_out(t.definition),
                       evaluation=EvaluationOut(passed=t.evaluation.passed, total=t.evaluation.total,
                                                date=t.evaluation.date) if t.evaluation else None)


def _assistant_out(a: Assistant, catalog: dict[str, Template]) -> AssistantOut:
    template = catalog.get(a.template_slug or "")
    return AssistantOut(id=a.id, slug=a.slug, model_name=f"assistant:{a.slug}", name=a.name,
                        description=a.description, template_slug=a.template_slug,
                        template_name=template.name if template else None, verified=is_verified(a, catalog),
                        definition=_definition_out(a.definition), collection_ids=list(a.collection_ids),
                        created_at=a.created_at, updated_at=a.updated_at)


@router.get("/catalog/assistants", response_model=list[TemplateOut])
async def catalog(principal: Principal = Depends(current_principal),
                  svc: AssistantsService = Depends(get_assistants_service)):
    return [_template_out(t) for t in svc.catalog()]


@router.get("/catalog/skills", response_model=list[SkillOut])
async def skills(principal: Principal = Depends(current_principal),
                 svc: AssistantsService = Depends(get_assistants_service)):
    return [SkillOut(slug=k.slug, name=k.name, category=k.category, description=k.description) for k in svc.skills()]


@router.post("/assistants/preview/chat", response_model=ChatOut)
async def preview_chat(body: AssistantPreviewChatIn, principal: Principal = Depends(current_principal),
                       svc: ChatService = Depends(get_chat_service)):
    """Kaydedilmemiş asistanı dene (adım adım form). /assistants/{id}'den önce tanımlı olmalı."""
    result = await svc.ask_preview(principal, _definition_in(body.draft.definition), body.draft.collection_ids,
                                   [ChatMessage(m.role, m.content) for m in body.messages])
    return chat_out(result)


@router.post("/assistants/preview/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def preview_chat_stream(body: AssistantPreviewChatIn, principal: Principal = Depends(current_principal),
                              svc: ChatService = Depends(get_chat_service)):
    """Akışlı deneme (SSE): delta / step / done / error olayları (docs/03 › Akış)."""
    return await sse_response(await svc.stream_preview(principal, _definition_in(body.draft.definition),
                                                       body.draft.collection_ids,
                                                       [ChatMessage(m.role, m.content) for m in body.messages]))


@router.get("/assistants", response_model=list[AssistantOut])
async def list_assistants(principal: Principal = Depends(current_principal),
                          svc: AssistantsService = Depends(get_assistants_service)):
    return [_assistant_out(a, svc.templates) for a in await svc.list(principal)]


@router.post("/assistants", response_model=AssistantOut, status_code=201)
async def create(body: AssistantCreateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantsService = Depends(get_assistants_service)):
    created = await svc.create(principal, body.template_slug, body.name, body.collection_ids, body.description, None,
                               _definition_in(body.definition) if body.definition else None)
    return _assistant_out(created, svc.templates)


@router.get("/assistants/{assistant_id}", response_model=AssistantOut)
async def get(assistant_id: UUID, principal: Principal = Depends(current_principal),
              svc: AssistantsService = Depends(get_assistants_service)):
    return _assistant_out(await svc.get(principal, assistant_id), svc.templates)


@router.put("/assistants/{assistant_id}", response_model=AssistantOut)
async def update(assistant_id: UUID, body: AssistantUpdateIn, principal: Principal = Depends(current_principal),
                 svc: AssistantsService = Depends(get_assistants_service)):
    updated = await svc.update(principal, assistant_id, body.name, body.description,
                               _definition_in(body.definition), body.collection_ids)
    return _assistant_out(updated, svc.templates)


@router.delete("/assistants/{assistant_id}", status_code=204)
async def delete(assistant_id: UUID, principal: Principal = Depends(current_principal),
                 svc: AssistantsService = Depends(get_assistants_service)):
    await svc.delete(principal, assistant_id)
    return Response(status_code=204)


@router.post("/assistants/{assistant_id}/chat", response_model=ChatOut)
async def chat(assistant_id: UUID, body: AssistantChatIn, principal: Principal = Depends(current_principal),
               svc: ChatService = Depends(get_chat_service),
               conversations: ConversationService = Depends(get_conversation_service)):
    """`message` (+ `conversation_id`): konuşma geçmişiyle, sunucuda saklanır (ADR-032); `messages`: durumsuz."""
    if body.message is not None:
        return chat_out(await conversations.ask(principal, Target("assistant", assistant_id), body.conversation_id,
                                                body.message, body.attachment_ids))
    draft = (_definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    result = await svc.ask_assistant(principal, assistant_id,
                                     [ChatMessage(m.role, m.content) for m in body.messages], draft)
    return chat_out(result)


@router.post("/assistants/{assistant_id}/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(assistant_id: UUID, body: AssistantChatIn, principal: Principal = Depends(current_principal),
                      svc: ChatService = Depends(get_chat_service),
                      conversations: ConversationService = Depends(get_conversation_service)):
    """Akışlı asistan sohbeti (SSE). Asistanın `stream` ayarı ya da platform kapalıysa tek parça."""
    if body.message is not None:
        return await sse_response(await conversations.stream(
            principal, Target("assistant", assistant_id), body.conversation_id, body.message, body.attachment_ids))
    draft = (_definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    messages = [ChatMessage(m.role, m.content) for m in body.messages]
    return await sse_response(await svc.stream_assistant(principal, assistant_id, messages, draft))


@router.get("/assistants/{assistant_id}/insights", response_model=AssistantInsightsOut)
async def insights(assistant_id: UUID, start: date | None = None, end: date | None = None,
                   principal: Principal = Depends(current_principal),
                   svc: AssistantInsightsService = Depends(get_assistant_insights_service)):
    """Asistan detayı (owner/admin): kullanım, sağlık, son kalite skorları, bağlantılar, soru konuları (ADR-033),
    memnuniyet sayıları (ADR-036)."""
    r = await svc.insights(principal, assistant_id, start, end, date.today())
    return AssistantInsightsOut(
        assistant_id=r.assistant_id, slug=r.slug, name=r.name, start=r.start, end=r.end, totals=metrics_out(r.totals),
        daily=[UsageDayOut(day=d.day, metrics=metrics_out(d.metrics), by_model={}) for d in r.days],
        health=AssistantHealthOut(**r.health.__dict__) if r.health else None,
        guard_blocks=[GuardBlocksOut(**g.__dict__) for g in r.guard_blocks],
        connections=[ConnectionHealthOut(**c.__dict__) for c in r.connections],
        recent_errors=[RecentErrorOut(**e.__dict__) for e in r.recent_errors],
        evals=[EvalScoreOut(**e.__dict__, score=round(e.score, 4)) for e in r.evals],
        retention_days=get_portal_settings().assistant_run_retention_days, topics_enabled=r.topics_enabled,
        topics=[QuestionTopicOut(**t.__dict__) for t in r.topics],
        topics_computed_at=r.topics_computed_at,
        satisfaction=SatisfactionOut(up=r.satisfaction.up, down=r.satisfaction.down, reasons=r.satisfaction.reasons,
                                     pending_candidates=r.satisfaction.pending_candidates),
    )
