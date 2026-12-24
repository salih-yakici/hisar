"""portal-api bağlaması — studio (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
from fastapi import Depends, Request

from apps.portal_api.dependencies import get_scope
from apps.shared.wiring.catalog import assistant_reasoning, assistant_roles, assistant_sampling, get_model_catalog
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.limits import Limit
from modules.inference.contract import ModelCatalog
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.studio.adapters.avatar_image import normalize_avatar
from modules.studio.adapters.cached_wait_phrases import CachedWaitPhrases
from modules.studio.adapters.pg_wait_phrases import PgTenantWaitPhrases
from modules.studio.services.appearance import AssistantAppearanceService
from modules.studio.services.archive import AssistantArchive
from modules.studio.services.definitions import AssistantDefinitionsService
from modules.studio.services.dependencies import DependenciesService
from modules.studio.services.publishing import AssistantPublishingService
from modules.studio.services.settings import AgentSettingsService, GeneralAssistantService
from modules.studio.services.skills import SkillsService
from modules.studio.services.wait_phrases import TenantWaitPhrasesService


def get_dependencies_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> DependenciesService:
    return DependenciesService(scope, request.app.state.skills)


def get_skills_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> SkillsService:
    return SkillsService(scope, request.app.state.skills)


def get_assistants_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                           catalog: ModelCatalog = Depends(get_model_catalog)) -> AssistantDefinitionsService:
    """studio (M4): asistan tanımı; yayın ve görünüm ayrı servisler. Model kataloğu: seçilebilen roller, örnekleme
    şeması (MAY) ve düşünme yeteneği (RE)."""
    return AssistantDefinitionsService(scope, request.app.state.catalog, request.app.state.skills,
                                       assistant_models=assistant_roles(catalog),
                                       assistant_sampling=assistant_sampling(catalog),
                                       assistant_reasoning=assistant_reasoning(catalog),
                                       template_max_tools=request.app.state.limit_defaults[Limit.TOOLS_PER_ASSISTANT])


def get_archive_service(scope: PgTenantScope = Depends(get_scope)) -> AssistantArchive:
    """Asistan arşivi (AR, ADR-074)."""
    return AssistantArchive(scope)


def get_publishing_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> AssistantPublishingService:
    return AssistantPublishingService(scope, request.app.state.skills)


def get_appearance_service(scope: PgTenantScope = Depends(get_scope)) -> AssistantAppearanceService:
    return AssistantAppearanceService(scope, normalize_avatar)


def get_agent_settings_service(scope: PgTenantScope = Depends(get_scope)) -> AgentSettingsService:
    return AgentSettingsService(scope)


def get_general_assistant_service(scope: PgTenantScope = Depends(get_scope),
                                  catalog: ModelCatalog = Depends(get_model_catalog)) -> GeneralAssistantService:
    """Genel asistan ayarı; düşünme seviyesi genel sohbetin rolünün modelinin yeteneğiyle denetlenir (RE)."""
    return GeneralAssistantService(scope, assistant_reasoning(catalog))


def get_wait_phrases_service(request: Request) -> TenantWaitPhrasesService:
    """Bekleme ifadeleri (göç 0096): kurumun kendi ifadesi ve merkezi varsayılan."""
    return TenantWaitPhrasesService(PgTenantWaitPhrases(request.app.state.sessions, PgAuditLog))


def get_wait_phrase_source(request: Request) -> CachedWaitPhrases:
    """Görüşme bileti için kurumun geçerli bekleme ifadeleri: süreç başına tek önbellek (kurum başına 60 sn)."""
    state = request.app.state
    if getattr(state, "wait_phrases", None) is None:
        state.wait_phrases = CachedWaitPhrases(PgTenantWaitPhrases(state.sessions, PgAuditLog))
    return state.wait_phrases
