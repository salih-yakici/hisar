"""Kurum ayarları (`/tenants/me/...`; studio): genel asistan (ADR-037), kurum talimatı (docs/19 §3.1), yayın
kuralları (ADR-043)."""
from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.schemas import (
    AgentSettingsIn,
    AgentSettingsOut,
    GeneralAssistantIn,
    GeneralAssistantOut,
    PublishRulesIn,
    PublishRulesOut,
)
from apps.portal_api.wiring.studio import (
    get_agent_settings_service,
    get_general_assistant_service,
    get_publishing_service,
)
from hisar_core.identity import Principal
from modules.studio.contract import AgentInstructions, AssistantPublishing, GeneralAssistant

router = APIRouter(prefix="/tenants")

@router.get("/me/general-assistant", response_model=GeneralAssistantOut)
async def general_assistant(principal: Principal = Depends(current_principal),
                            svc: GeneralAssistant = Depends(get_general_assistant_service)):
    """Genel asistan ayarı (ADR-037): açık mı, kurum talimatı."""
    return GeneralAssistantOut(**(await svc.get(principal)).__dict__)


@router.put("/me/general-assistant", response_model=GeneralAssistantOut)
async def save_general_assistant(body: GeneralAssistantIn, principal: Principal = Depends(current_principal),
                                 svc: GeneralAssistant = Depends(get_general_assistant_service)):
    """owner/admin: genel asistanı aç / kapat, kurum talimatını değiştir (temel talimatın ardına eklenir)."""
    return GeneralAssistantOut(**(await svc.save(principal, body.enabled, body.instructions)).__dict__)


@router.get("/me/agent-settings", response_model=AgentSettingsOut)
async def agent_settings(principal: Principal = Depends(current_principal),
                         svc: AgentInstructions = Depends(get_agent_settings_service)):
    """Kurum talimatı: kurumun bütün asistanlarına uygulanır (docs/19 §3.1)."""
    return AgentSettingsOut(**(await svc.get(principal)).__dict__)


@router.put("/me/agent-settings", response_model=AgentSettingsOut)
async def save_agent_settings(body: AgentSettingsIn, principal: Principal = Depends(current_principal),
                              svc: AgentInstructions = Depends(get_agent_settings_service)):
    """owner/admin: kurum talimatını değiştir (dil, hitap, üslup; platform kurallarıyla çelişirse onlar geçerli)."""
    return AgentSettingsOut(**(await svc.save(principal, body.instructions)).__dict__)


@router.get("/me/publish-rules", response_model=PublishRulesOut)
async def publish_rules(principal: Principal = Depends(current_principal),
                        svc: AssistantPublishing = Depends(get_publishing_service)):
    """Kurumun yayın kuralları (ADR-043): isteğe bağlı; varsayılan kural yok."""
    return _rules_out(*await svc.publish_rules(principal))


@router.put("/me/publish-rules", response_model=PublishRulesOut)
async def save_publish_rules(body: PublishRulesIn, principal: Principal = Depends(current_principal),
                             svc: AssistantPublishing = Depends(get_publishing_service)):
    """owner/admin: asgari değerlendirme skoru, değişiklikten sonra değerlendirme zorunluluğu."""
    flags = {k.removeprefix("four_eyes_"): v for k, v in body.model_dump().items() if k.startswith("four_eyes_")}
    return _rules_out(*await svc.save_publish_rules(principal, body.min_eval_score, body.require_eval, flags))


def _rules_out(rules, four_eyes) -> PublishRulesOut:
    """Yayın kuralları (studio) + dört göz bayrakları (platform onay sözleşmesi); API biçimi değişmedi."""
    return PublishRulesOut(**rules.__dict__, **{f"four_eyes_{k}": v for k, v in four_eyes.flags().items()})
