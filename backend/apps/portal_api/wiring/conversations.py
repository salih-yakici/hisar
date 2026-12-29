"""portal-api bağlaması — conversations (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
from collections.abc import Iterable

from fastapi import Depends, Request

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    get_assistant_gateway,
    get_call_keys,
    get_image_store,
    get_model_gateway,
    get_rate_limiter,
    get_sandbox_files,
    get_scope,
)
from apps.portal_api.wiring.guard import get_guard_checks
from apps.portal_api.wiring.platform import storage_masker
from apps.shared.wiring.catalog import assistant_roles, get_model_catalog
from apps.shared.wiring.transaction import PgTenantScope
from modules.conversations.contract import AssistantGateway, ImageStore, ModelGateway
from modules.conversations.services.attachments import AttachmentService
from modules.conversations.services.chat import ChatService
from modules.conversations.services.chat_calls import ChatCalls
from modules.conversations.services.conversations import ConversationService
from modules.conversations.services.feedback import FeedbackService
from modules.conversations.services.image_input_settings import ImageInputSettingsService
from modules.conversations.services.image_upload import ImageIntake
from modules.conversations.services.project_prompts import ProjectPromptService
from modules.conversations.services.project_shares import ProjectShareService
from modules.conversations.services.projects import ProjectService
from modules.conversations.services.question_insights import QuestionInsightsService
from modules.guard.contract import GuardChecks
from modules.knowledge.adapters.parsing_document_reader import ParsingDocumentReader
from modules.platform.contract import CallKeys
from modules.platform.ports import (
    RateLimiter,
)
from modules.sandbox.contract import SandboxFiles


def chat_calls(skills: Iterable[str], scope: PgTenantScope) -> ChatCalls:
    return ChatCalls(scope, frozenset(skills), get_model_catalog().name, assistant_roles(get_model_catalog()))


def get_chat_service(
    request: Request,
    scope: PgTenantScope = Depends(get_scope),
    call_keys: CallKeys = Depends(get_call_keys),
    assistants: AssistantGateway = Depends(get_assistant_gateway),
    models: ModelGateway = Depends(get_model_gateway),
) -> ChatService:
    s = get_portal_settings()
    return ChatService(scope, call_keys, assistants, models, frozenset(request.app.state.skills),
                       streaming=s.chat_streaming, model_name=get_model_catalog().name,
                       assistant_models=assistant_roles(get_model_catalog()))


def get_conversation_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                             chat: ChatService = Depends(get_chat_service),
                             images: ImageStore | None = Depends(get_image_store),
                             files: SandboxFiles | None = Depends(get_sandbox_files)) -> ConversationService:
    return ConversationService(scope, chat, storage_masker(request.app.state.guardrail_pack), images, files)


def get_feedback_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> FeedbackService:
    return FeedbackService(scope, storage_masker(request.app.state.guardrail_pack))


def get_image_intake(request: Request, images: ImageStore | None = Depends(get_image_store)) -> ImageIntake:
    """Sohbet resmi kabulü (GR): yükleme kenarı katalogdaki görme modellerinin en büyüğü (teslim notu 9; sayı kodda
    değil), temizleyici süreç başına tek."""
    return ImageIntake(images, request.app.state.image_cleaner, get_model_catalog().image_side())


def get_attachment_service(scope: PgTenantScope = Depends(get_scope),
                           limiter: RateLimiter = Depends(get_rate_limiter),
                           files: SandboxFiles | None = Depends(get_sandbox_files),
                           images: ImageIntake = Depends(get_image_intake)) -> AttachmentService:
    return AttachmentService(scope, limiter, ParsingDocumentReader(), files, images)


def get_question_insights_service(scope: PgTenantScope = Depends(get_scope)) -> QuestionInsightsService:
    s = get_portal_settings()
    return QuestionInsightsService(scope, s.question_retention_days, s.question_topic_min_people)


def get_image_input_settings(scope: PgTenantScope = Depends(get_scope)) -> ImageInputSettingsService:
    return ImageInputSettingsService(scope)


def get_project_service(scope: PgTenantScope = Depends(get_scope), guard: GuardChecks = Depends(get_guard_checks),
                        images: ImageStore | None = Depends(get_image_store),
                        files: SandboxFiles | None = Depends(get_sandbox_files)) -> ProjectService:
    """Kişisel projeler (KPA): talimat kayıtta guard-service'e B3 HTTP ile denetlenir (Dene'yle aynı taşıma)."""
    return ProjectService(scope, guard, images, files)


def get_project_prompt_service(scope: PgTenantScope = Depends(get_scope)) -> ProjectPromptService:
    return ProjectPromptService(scope)


def get_project_share_service(scope: PgTenantScope = Depends(get_scope),
                              limiter: RateLimiter = Depends(get_rate_limiter)) -> ProjectShareService:
    return ProjectShareService(scope, limiter)
