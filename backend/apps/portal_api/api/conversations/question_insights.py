"""Soru konuları ayarı (`/tenants/me/question-insights`, ADR-033; conversations)."""
from fastapi import APIRouter, Depends

from apps.portal_api.api.conversations.schemas import QuestionInsightsIn, QuestionInsightsOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_question_insights_service
from hisar_core.identity import Principal
from modules.conversations.contract import QuestionInsights

router = APIRouter(prefix="/tenants")

@router.get("/me/question-insights", response_model=QuestionInsightsOut)
async def question_insights(principal: Principal = Depends(current_principal),
                            svc: QuestionInsights = Depends(get_question_insights_service)):
    """Soru konuları ayarı (ADR-033): owner/admin görür."""
    return QuestionInsightsOut(**(await svc.get(principal)).__dict__)


@router.put("/me/question-insights", response_model=QuestionInsightsOut)
async def set_question_insights(body: QuestionInsightsIn, principal: Principal = Depends(current_principal),
                                svc: QuestionInsights = Depends(get_question_insights_service)):
    """Yalnızca kurum sahibi açar/kapatır; kapatınca saklanan sorular ve konular hemen silinir."""
    return QuestionInsightsOut(**(await svc.set(principal, **body.model_dump(include={"enabled"}))).__dict__)
