from fastapi import APIRouter, Depends

from hisar_core.identity import Principal
from portal_api.api.schemas import (
    AgentSettingsIn,
    AgentSettingsOut,
    GeneralAssistantIn,
    GeneralAssistantOut,
    PublishRulesIn,
    PublishRulesOut,
    QuestionInsightsIn,
    QuestionInsightsOut,
    TenantMeOut,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import (
    get_agent_settings_service,
    get_assistants_service,
    get_general_assistant_service,
    get_question_insights_service,
    get_tenant_service,
)
from portal_api.services.agent_settings_service import AgentSettingsService
from portal_api.services.assistants_service import AssistantsService
from portal_api.services.general_assistant_service import GeneralAssistantService
from portal_api.services.question_insights_service import QuestionInsightsService
from portal_api.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants")


@router.get("/me", response_model=TenantMeOut)
async def me(principal: Principal = Depends(current_principal), svc: TenantService = Depends(get_tenant_service)):
    view = await svc.me(principal)
    return TenantMeOut(**view.tenant.__dict__, limits={k.value: v for k, v in view.limits.items()},
                       question_insights=view.question_insights, general_assistant=view.general_assistant)


@router.get("/me/question-insights", response_model=QuestionInsightsOut)
async def question_insights(principal: Principal = Depends(current_principal),
                            svc: QuestionInsightsService = Depends(get_question_insights_service)):
    """Soru konuları ayarı (ADR-033): owner/admin görür."""
    return QuestionInsightsOut(**(await svc.get(principal)).__dict__)


@router.put("/me/question-insights", response_model=QuestionInsightsOut)
async def set_question_insights(body: QuestionInsightsIn, principal: Principal = Depends(current_principal),
                                svc: QuestionInsightsService = Depends(get_question_insights_service)):
    """Yalnızca kurum sahibi açar/kapatır; kapatınca saklanan sorular ve konular hemen silinir."""
    return QuestionInsightsOut(**(await svc.set(principal, body.enabled)).__dict__)


@router.get("/me/general-assistant", response_model=GeneralAssistantOut)
async def general_assistant(principal: Principal = Depends(current_principal),
                            svc: GeneralAssistantService = Depends(get_general_assistant_service)):
    """Genel asistan ayarı (ADR-037): açık mı, kurum talimatı."""
    return GeneralAssistantOut(**(await svc.get(principal)).__dict__)


@router.put("/me/general-assistant", response_model=GeneralAssistantOut)
async def save_general_assistant(body: GeneralAssistantIn, principal: Principal = Depends(current_principal),
                                 svc: GeneralAssistantService = Depends(get_general_assistant_service)):
    """owner/admin: genel asistanı aç / kapat, kurum talimatını değiştir (temel talimatın ardına eklenir)."""
    return GeneralAssistantOut(**(await svc.save(principal, body.enabled, body.instructions)).__dict__)


@router.get("/me/agent-settings", response_model=AgentSettingsOut)
async def agent_settings(principal: Principal = Depends(current_principal),
                         svc: AgentSettingsService = Depends(get_agent_settings_service)):
    """Kurum talimatı: kurumun bütün asistanlarına uygulanır (docs/19 §3.1)."""
    return AgentSettingsOut(**(await svc.get(principal)).__dict__)


@router.put("/me/agent-settings", response_model=AgentSettingsOut)
async def save_agent_settings(body: AgentSettingsIn, principal: Principal = Depends(current_principal),
                              svc: AgentSettingsService = Depends(get_agent_settings_service)):
    """owner/admin: kurum talimatını değiştir (dil, hitap, üslup; platform kurallarıyla çelişirse onlar geçerli)."""
    return AgentSettingsOut(**(await svc.save(principal, body.instructions)).__dict__)


@router.get("/me/publish-rules", response_model=PublishRulesOut)
async def publish_rules(principal: Principal = Depends(current_principal),
                        svc: AssistantsService = Depends(get_assistants_service)):
    """Kurumun yayın kuralları (ADR-043): isteğe bağlı; varsayılan kural yok."""
    return _rules_out(*await svc.publish_rules(principal))


@router.put("/me/publish-rules", response_model=PublishRulesOut)
async def save_publish_rules(body: PublishRulesIn, principal: Principal = Depends(current_principal),
                             svc: AssistantsService = Depends(get_assistants_service)):
    """owner/admin: asgari değerlendirme skoru, değişiklikten sonra değerlendirme zorunluluğu."""
    flags = {k.removeprefix("four_eyes_"): v for k, v in body.model_dump().items() if k.startswith("four_eyes_")}
    return _rules_out(*await svc.save_publish_rules(principal, body.min_eval_score, body.require_eval, flags))


def _rules_out(rules, four_eyes) -> PublishRulesOut:
    """Yayın kuralları (studio) + dört göz bayrakları (platform onay sözleşmesi); API biçimi değişmedi."""
    return PublishRulesOut(**rules.__dict__, **{f"four_eyes_{k}": v for k, v in four_eyes.flags().items()})
