from datetime import date

from fastapi import APIRouter, Depends

from hisar_core.identity import Principal
from portal_api.api.schemas import MetricsOut, NamedUsageOut, UsageDayOut, UsageOut
from portal_api.api.security import current_principal
from portal_api.dependencies import get_usage_service
from portal_api.domain.usage import Metrics
from portal_api.services.usage_service import UsageService

router = APIRouter()


def metrics_out(m: Metrics) -> MetricsOut:
    return MetricsOut(requests=m.requests, failed=m.failed, prompt_tokens=m.prompt_tokens,
                      completion_tokens=m.completion_tokens, tokens=m.tokens, spend=round(m.spend, 4))


_m = metrics_out


@router.get("/usage", response_model=UsageOut)
async def usage(start: date | None = None, end: date | None = None,
                principal: Principal = Depends(current_principal), svc: UsageService = Depends(get_usage_service)):
    r = await svc.report(principal, start, end, date.today())
    return UsageOut(
        start=r.start, end=r.end, totals=_m(r.totals), previous=_m(r.previous),
        daily=[UsageDayOut(day=d.day, metrics=_m(d.metrics),
                           by_model={k: v.requests for k, v in d.by_model.items()}) for d in r.daily],
        by_model=[NamedUsageOut(name=u.name, kind=u.kind, metrics=_m(u.metrics)) for u in r.by_model],
        by_key=[NamedUsageOut(name=u.name, kind=u.kind, metrics=_m(u.metrics)) for u in r.by_key],
        by_assistant=[NamedUsageOut(name=u.name, kind=u.kind, metrics=_m(u.metrics)) for u in r.by_assistant],
        monthly_budget=r.monthly_budget, month_spend=round(r.month_spend, 4),
    )
