from fastapi import APIRouter, Depends

from hisar_core.identity import Principal
from portal_api.api.schemas import QuestionInsightsIn, QuestionInsightsOut, TenantMeOut
from portal_api.api.security import current_principal
from portal_api.dependencies import get_question_insights_service, get_tenant_service
from portal_api.services.question_insights_service import QuestionInsightsService
from portal_api.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants")


@router.get("/me", response_model=TenantMeOut)
async def me(principal: Principal = Depends(current_principal), svc: TenantService = Depends(get_tenant_service)):
    view = await svc.me(principal)
    return TenantMeOut(**view.tenant.__dict__, limits={k.value: v for k, v in view.limits.items()},
                       question_insights=view.question_insights)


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
