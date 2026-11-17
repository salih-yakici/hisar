from dataclasses import asdict
from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from apps.portal_api.api.harness.schemas import TaskLimitIn, TaskLimitResetIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import (
    AssistantHealthOut,
    AssistantHealthReportOut,
    AssistantInsightsOut,
    ConnectionHealthOut,
    EvalScoreOut,
    GuardBlocksOut,
    HealthDayOut,
    MetricsOut,
    NamedUsageOut,
    QuestionTopicOut,
    RatingDayOut,
    RecentErrorOut,
    ReliabilityOut,
    SatisfactionOut,
    UsageDayOut,
)
from apps.portal_api.api.views.schemas import (
    ActivityCellOut,
    ChannelDayOut,
    EndUserUsageOut,
    MyUsageOut,
    PatternEventOut,
    PatternTopicOut,
    RunDetailOut,
    RunEventOut,
    RunSummaryOut,
    UsageLimitOut,
    UsageOut,
    UsagePatternsOut,
    UsersUsageOut,
    ValueMinutesIn,
    ValueOut,
)
from apps.portal_api.config import get_portal_settings
from apps.portal_api.views.assistant_health_service import AssistantHealthService
from apps.portal_api.views.assistant_insights_service import AssistantInsightsService
from apps.portal_api.views.run_trace_service import RunTraceService
from apps.portal_api.views.usage_patterns import UsagePatternsService
from apps.portal_api.views.usage_service import UsageService
from apps.portal_api.views.value_service import ValueService
from apps.portal_api.wiring.tasks import get_usage_limits
from apps.portal_api.wiring.views import (
    get_assistant_health_service,
    get_assistant_insights_service,
    get_run_trace_service,
    get_usage_patterns_service,
    get_usage_service,
    get_value_service,
)
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.harness.services.task_limits import TaskLimitsService
from modules.platform.contract import Metrics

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
                           by_model={k: v.requests for k, v in d.by_model.items()},
                           by_key=r.key_days.get(d.day, {})) for d in r.daily],
        by_model=[NamedUsageOut(name=u.name, kind=u.kind, metrics=_m(u.metrics)) for u in r.by_model],
        by_key=[NamedUsageOut(name=u.name, kind=u.kind, metrics=_m(u.metrics)) for u in r.by_key],
        by_assistant=[NamedUsageOut(name=u.name, kind=u.kind, metrics=_m(u.metrics), ref=u.ref)
                      for u in r.by_assistant],
        monthly_budget=r.monthly_budget, month_spend=round(r.month_spend, 4),
    )


@router.get("/usage/runs", response_model=list[RunSummaryOut])
async def runs(start: date | None = None, end: date | None = None, assistant: str | None = None,
               channel: str | None = None, finish: str | None = None, before: datetime | None = None,
               principal: Principal = Depends(current_principal),
               svc: RunTraceService = Depends(get_run_trace_service)):
    """Koşu izi (ADR-050): asistan koşuları, en yeni önce, sayfa başına 50 (`before` ile devam). İçerik yok."""
    return [RunSummaryOut(**r) for r in await svc.list(principal, start, end, date.today(), assistant, channel,
                                                       finish, before)]


@router.get("/usage/end-users", response_model=list[EndUserUsageOut])
async def end_users(start: date | None = None, end: date | None = None,
                    principal: Principal = Depends(current_principal),
                    svc: RunTraceService = Depends(get_run_trace_service)):
    """Son kullanıcı kırılımı (H20 adım 8d): API koşularında `metadata.user_id` / `user`; koşu ve token."""
    return [EndUserUsageOut(**r) for r in await svc.end_users(principal, start, end, date.today())]


@router.get("/usage/users", response_model=UsersUsageOut)
async def users(start: date | None = None, end: date | None = None,
                principal: Principal = Depends(current_principal), svc: UsageService = Depends(get_usage_service)):
    """Kişi başına kullanım (KK): portal sohbeti, önizleme, görev; token, yaklaşık harcama, bu ayki token.
    İçerik yok."""
    return UsersUsageOut(**await svc.users(principal, start, end, date.today()))


@router.get("/usage/value", response_model=ValueOut)
async def value(start: date | None = None, end: date | None = None,
                principal: Principal = Depends(current_principal), svc: ValueService = Depends(get_value_service)):
    """Değer raporu (KK-C, owner/admin): tamamlanan iş, yazılan işlem, görev, beğeni, tahmini kazanılan süre."""
    r = await svc.report(principal, start, end, date.today())
    return ValueOut(start=r.start, end=r.end, default_minutes=r.default_minutes, totals=asdict(r.totals),
                    previous=asdict(r.previous),
                    assistants=[{**asdict(a), "hours": a.hours} for a in r.assistants])


@router.put("/usage/value/{assistant_id}", status_code=204)
async def set_value_minutes(assistant_id: UUID, body: ValueMinutesIn,
                            principal: Principal = Depends(current_principal),
                            svc: ValueService = Depends(get_value_service)):
    """Asistanın "bir iş kaç dakika kazandırır" değeri (0–600); boş = önerilen varsayılan."""
    await svc.set_minutes(principal, assistant_id, body.minutes)
    return Response(status_code=204)


@router.get("/usage/me", response_model=MyUsageOut)
async def my_usage(principal: Principal = Depends(current_principal), svc: UsageService = Depends(get_usage_service)):
    """Kişinin kendi bu ayki token kullanımı ve sınırı (KK; herkes)."""
    return MyUsageOut(**await svc.mine(principal, date.today()))


@router.get("/usage/limits", response_model=list[UsageLimitOut])
async def usage_limits(principal: Principal = Depends(current_principal),
                       svc: TaskLimitsService = Depends(get_usage_limits)):
    """Kişi başına aylık bütçe ayarları (KK): kurum sahibi değiştirir, platform aralığında; değişiklik denetimde."""
    principal.require(Perm.ANALYTICS_VIEW)
    rows, _ = await svc.view(principal)
    return [UsageLimitOut(**asdict(r)) for r in rows]


@router.put("/usage/limits/{key}", status_code=204)
async def set_usage_limit(key: str, body: TaskLimitIn, principal: Principal = Depends(current_principal),
                          svc: TaskLimitsService = Depends(get_usage_limits)):
    await svc.change(principal, key, body.value, body.reason)
    return Response(status_code=204)


@router.post("/usage/limits/{key}/reset", status_code=204)
async def reset_usage_limit(key: str, body: TaskLimitResetIn, principal: Principal = Depends(current_principal),
                            svc: TaskLimitsService = Depends(get_usage_limits)):
    await svc.reset(principal, key, body.reason)
    return Response(status_code=204)


@router.get("/usage/runs/{run_id}", response_model=RunDetailOut)
async def run_detail(run_id: UUID, principal: Principal = Depends(current_principal),
                     svc: RunTraceService = Depends(get_run_trace_service)):
    """Tek koşunun zaman çizelgesi: model turları, araç adımları, süreler, yeniden deneme / yedek model."""
    r = await svc.get(principal, run_id)
    return RunDetailOut(**{**r, "timeline": [RunEventOut(**e) for e in r["timeline"] or []]})


@router.get("/usage/patterns", response_model=UsagePatternsOut)
async def usage_patterns(start: date | None = None, end: date | None = None,
                         assistant: str | None = Query(default=None, max_length=80),
                         principal: Principal = Depends(current_principal),
                         svc: UsagePatternsService = Depends(get_usage_patterns_service)):
    """Analitik genel bakış (owner/admin): gün × saat yoğunluğu, günlük kanal, kurum konuları, yayın işaretleri."""
    r = await svc.report(principal, start, end, date.today(), assistant)
    return UsagePatternsOut(
        start=r.start, end=r.end,
        activity=[ActivityCellOut(dow=d, hour=h, runs=n) for d, h, n in r.activity],
        channels=[ChannelDayOut(day=d, channel=c, runs=n) for d, c, n in r.channels],
        topics_enabled=r.topics_enabled, topics=[PatternTopicOut(**t.__dict__) for t in r.topics],
        events=[PatternEventOut(day=e.day, kind="publish", label=e.label, ref=e.ref) for e in r.events])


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
        daily=[HealthDayOut(slug=d["assistant_slug"], day=d["day"], runs=int(d["runs"]), errors=int(d["errors"]),
                            not_found=int(d["not_found"]), p95_ms=int(d.get("p95_ms") or 0)) for d in r.daily],
        pending_candidates=r.pending_candidates,
        reliability=[ReliabilityOut(**x.__dict__) for x in r.reliability],
    )


def insights_out(r) -> AssistantInsightsOut:
    """Asistan detayı: `/assistants/{id}/insights` ve Analitik'in asistan görünümü (`/usage/assistants/{slug}`)."""
    return AssistantInsightsOut(
        assistant_id=r.assistant_id, slug=r.slug, name=r.name, start=r.start, end=r.end, totals=_m(r.totals),
        daily=[UsageDayOut(day=d.day, metrics=_m(d.metrics), by_model={}) for d in r.days],
        health=AssistantHealthOut(**r.health.__dict__) if r.health else None,
        guard_blocks=[GuardBlocksOut(**g.__dict__) for g in r.guard_blocks],
        connections=[ConnectionHealthOut(**c.__dict__) for c in r.connections],
        recent_errors=[RecentErrorOut(**e.__dict__) for e in r.recent_errors],
        evals=[EvalScoreOut(**e.__dict__, score=round(e.score, 4)) for e in r.evals],
        reliability=[ReliabilityOut(**x.__dict__) for x in r.reliability],
        retention_days=get_portal_settings().assistant_run_retention_days, topics_enabled=r.topics_enabled,
        topics=[QuestionTopicOut(**t.__dict__) for t in r.topics],
        topics_computed_at=r.topics_computed_at,
        satisfaction=SatisfactionOut(up=r.satisfaction.up, down=r.satisfaction.down, reasons=r.satisfaction.reasons,
                                     pending_candidates=r.satisfaction.pending_candidates),
        builtin=r.builtin,
        satisfaction_daily=[RatingDayOut(day=d, up=u, down=n) for d, u, n in r.ratings_daily],
        health_daily=[HealthDayOut(slug=r.slug, day=d["day"], runs=int(d["runs"]), errors=int(d["errors"]),
                                   not_found=int(d["not_found"]), p95_ms=int(d.get("p95_ms") or 0))
                      for d in r.health_daily],
    )


@router.get("/usage/assistants/{slug}", response_model=AssistantInsightsOut)
async def assistant_usage(slug: str, start: date | None = None, end: date | None = None,
                          principal: Principal = Depends(current_principal),
                          svc: AssistantInsightsService = Depends(get_assistant_insights_service)):
    """Analitik'in asistan görünümü (owner/admin): yerleşik asistanlar (general-assistant, document-assistant) dahil;
    günlük kullanım, sağlık, 👍/👎 (günlük), değerlendirme skorları (kurum asistanında)."""
    return insights_out(await svc.by_slug(principal, slug, start, end, date.today()))
