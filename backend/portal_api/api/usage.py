from datetime import date

from fastapi import APIRouter, Depends

from hisar_core.identity import Principal
from portal_api.api.schemas import (
    AssistantHealthOut,
    AssistantHealthReportOut,
    ConnectionHealthOut,
    GuardBlocksOut,
    MetricsOut,
    NamedUsageOut,
    RecentErrorOut,
    UsageDayOut,
    UsageOut,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import get_assistant_health_service, get_usage_service
from portal_api.domain.usage import Metrics
from portal_api.services.assistant_health_service import AssistantHealthService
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


@router.get("/usage/assistant-health", response_model=AssistantHealthReportOut)
async def assistant_health(start: date | None = None, end: date | None = None,
                           principal: Principal = Depends(current_principal),
                           svc: AssistantHealthService = Depends(get_assistant_health_service)):
    """Asistan sağlığı (ADR-031): içeriksiz koşu özetlerinden; owner/admin."""
    return health_report_out(await svc.report(principal, start, end, date.today()))


def health_report_out(r) -> AssistantHealthReportOut:
    """Kurum yöneticisinin ve operatör konsolunun gördüğü aynı rapor (ADR-031/032)."""
    return AssistantHealthReportOut(
        start=r.start, end=r.end, retention_days=r.retention_days,
        assistants=[AssistantHealthOut(**a.__dict__) for a in r.assistants],
        guard_blocks=[GuardBlocksOut(**g.__dict__) for g in r.guard_blocks],
        connections=[ConnectionHealthOut(**c.__dict__) for c in r.connections],
        recent_errors=[RecentErrorOut(**e.__dict__) for e in r.recent_errors],
    )
