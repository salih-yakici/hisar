"""portal-api bağlaması — görünümler (K2) (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
from datetime import UTC, datetime
from functools import partial

from fastapi import Depends

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    get_api_key_gateway,
    get_assistant_gateway,
    get_chat_key_store,
    get_embed_session_store,
    get_rate_limiter,
    get_sandbox_files,
    get_scope,
    get_usage_source,
)
from apps.portal_api.views.assistant_insights_service import AssistantInsightsService
from apps.portal_api.views.embed_service import EmbedService
from apps.portal_api.views.ports import EmbedSessionStore
from apps.portal_api.views.run_trace_service import RunTraceService
from apps.portal_api.views.usage_patterns import UsagePatternsService
from apps.portal_api.views.usage_service import UsageService
from apps.portal_api.views.value_service import ValueService
from apps.shared.views.assistant_health_service import AssistantHealthService
from apps.shared.wiring.catalog import get_model_catalog, usage_model_label
from apps.shared.wiring.transaction import PgTenantScope
from modules.conversations.contract import AssistantGateway
from modules.platform.ports import (
    ApiKeyGateway,
    ChatKeyStore,
    RateLimiter,
    UsageSource,
)
from modules.sandbox.contract import SandboxFiles
from modules.studio.adapters.avatar_svg import preset_svg

# Görünümlerin saati (BK D3): kurumun bugünü bu andan, kurumun diliminde
NOW = partial(datetime.now, UTC)


def get_embed_service(
    scope: PgTenantScope = Depends(get_scope),
    keys: ApiKeyGateway = Depends(get_api_key_gateway),
    assistants: AssistantGateway = Depends(get_assistant_gateway),
    key_store: ChatKeyStore = Depends(get_chat_key_store),
    sessions: EmbedSessionStore = Depends(get_embed_session_store),
    limiter: RateLimiter = Depends(get_rate_limiter),
    files: SandboxFiles | None = Depends(get_sandbox_files),
) -> EmbedService:
    s = get_portal_settings()
    return EmbedService(scope, keys, assistants, key_store, sessions, limiter, max_ttl_s=s.embed_session_max_ttl_s,
                        messages_per_minute=s.embed_messages_per_minute,
                        sessions_per_minute=s.embed_sessions_per_minute, public_url=s.public_api_url,
                        streaming=s.chat_streaming, render_avatar=preset_svg, files=files)


def get_usage_service(
    scope: PgTenantScope = Depends(get_scope),
    usage: UsageSource = Depends(get_usage_source),
    keys: ApiKeyGateway = Depends(get_api_key_gateway),
) -> UsageService:
    return UsageService(scope, usage, keys, NOW, usage_model_label(get_model_catalog()))


def get_value_service(scope: PgTenantScope = Depends(get_scope)) -> ValueService:
    """Değer raporu (KK-C)."""
    return ValueService(scope, NOW)


def get_assistant_insights_service(scope: PgTenantScope = Depends(get_scope),
                                   usage: UsageSource = Depends(get_usage_source)) -> AssistantInsightsService:
    health = AssistantHealthService(scope, get_portal_settings().assistant_run_retention_days, NOW)
    return AssistantInsightsService(scope, usage, health, NOW)


def get_usage_patterns_service(scope: PgTenantScope = Depends(get_scope)) -> UsagePatternsService:
    """Analitik genel bakış desenleri (yeniden tasarım)."""
    return UsagePatternsService(scope, get_portal_settings().assistant_run_retention_days, NOW)


def get_assistant_health_service(scope: PgTenantScope = Depends(get_scope)) -> AssistantHealthService:
    return AssistantHealthService(scope, get_portal_settings().assistant_run_retention_days, NOW)


def get_run_trace_service(scope: PgTenantScope = Depends(get_scope)) -> RunTraceService:
    return RunTraceService(scope, get_portal_settings().assistant_run_retention_days, NOW)
