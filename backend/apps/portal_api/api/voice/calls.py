"""Analitik › Sesli görüşmeler (SES S6b, ADR-089 ek 3): kurumun sesli görüşmeleri — liste, ayrıntı (transkript ve
analiz), özet. Yalnızca owner / admin (Analitik). Ayrıntıyı açmak denetim kaydı yazar (`voice.call_viewed`). Kişi
kimliği e-postaya çevrilir; ses saklanmaz, metin `voice_call_retention_days` sonra silinir."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel, Page, offset_page
from apps.portal_api.api.voice.detect import people, tenant_timezone
from apps.portal_api.dependencies import get_scope
from apps.portal_api.wiring.voice import get_call_clock, get_call_insights, get_call_outcome_export, get_voice_limits
from apps.shared.views.days import Clock, tenant_today
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import TenantLimits
from modules.studio.contract import OutcomeStatus
from modules.voice.contract import (
    CHECK_RESULTS,
    CallChannel,
    CallFilter,
    CallInsights,
    CallRow,
    CheckResult,
    CheckResultIn,
    Sentiment,
    SentimentIn,
    StoredOutcome,
)
from modules.voice.domain.call_outcome import outcome_fields
from modules.voice.services.call_outcomes import CallOutcomeExport

router = APIRouter(prefix="/voice/calls")
RANGE_MAX_DAYS = 366


class CallOut(OutModel):
    id: str
    assistant: str
    actor: str
    created_at: datetime
    duration_s: float
    turns: int
    end_reason: str
    errors: list[str]
    interruptions: int
    latency_avg_ms: int | None
    analysis_status: str
    sentiment: Sentiment | None      # positive · neutral · negative
    quality_score: float | None
    channel: CallChannel | None = None   # browser · phone (TEL; ön yüz bu dilimde göstermez; ilk adım, ADR-098 ek 3)


class CallPageOut(OutModel):
    items: list[CallOut]
    total: int
    retention_days: int


class PairOut(OutModel):
    avg_ms: int | None
    max_ms: int | None
    total_ms: int | None = None  # görüşme boyunca toplam (eski görüşmelerde yok)


class TurnOut(OutModel):
    seq: int
    role: Literal["user", "assistant"]
    text: str
    at_ms: int
    interrupted: bool


class CheckOut(OutModel):
    item: str
    result: CheckResultIn | None = None   # met · not_met · not_applicable
    evidence: str = ""
    turn: int | None = None


class OutcomeFieldOut(OutModel):
    value: Any                                  # alanın türünde; durum ok değilse null
    status: OutcomeStatus                       # ok · unanswered · invalid
    turn: int | None                            # dökümdeki tur (0'dan)
    reason: str | None                          # yalnızca invalid'de; reddedilen değeri taşımaz


class CallOutcomeOut(OutModel):
    schema_name: str
    assistant_version: int | None
    created_at: datetime
    fields: dict[str, OutcomeFieldOut]


def _outcome_out(o: StoredOutcome | None) -> CallOutcomeOut | None:
    if o is None:
        return None
    return CallOutcomeOut.of(o, fields={k: OutcomeFieldOut(**v) for k, v in outcome_fields(o).items()})


class CallDetailOut(CallOut):
    stt: PairOut
    llm: PairOut
    tts: PairOut
    user_talk_s: float | None
    bot_talk_s: float | None
    latency_p95_ms: int | None
    summary: str | None
    topics: list[str]
    reason: str | None
    checklist: list[CheckOut]
    analysis_error: str | None
    purged: bool
    transcript: list[TurnOut]
    # Bekleme kırılımı (cevap başına ortalama ms): endpointing_wait · transcription · turn_detection · llm_inference ·
    # sentence_aggregation · speech_synthesis · output_transport · pipeline; eski görüşmede null
    latency_parts: dict[str, int] | None = None
    outcome: CallOutcomeOut | None = None           # görüşme sonucu (ADR-100); yok / şemasız / süresi doldu → null


class DayOut(OutModel):
    day: date
    calls: int
    errored: int
    left: int = 0                   # hatasız, kullanıcı kapattı


class WeekOut(OutModel):
    week: date                      # haftanın pazartesisi
    positive: int
    neutral: int
    negative: int


class FunnelOut(OutModel):
    started: int
    user_spoke: int
    answered: int
    clean: int
    positive: int


class PctOut(OutModel):
    p50_ms: int | None
    p95_ms: int | None


class CheckRateOut(OutModel):
    item: str
    met: int
    failed: int
    not_applicable: int


class CallStatsOut(OutModel):
    start: date
    end: date
    calls: int
    avg_duration_s: float | None
    avg_turns: float | None
    error_rate: float | None
    errors_by_stage: dict[str, int]
    avg_stt_ms: int | None
    avg_llm_ms: int | None
    avg_tts_ms: int | None
    avg_latency_ms: int | None
    avg_interruptions: float | None
    talk_user_pct: float | None
    talk_bot_pct: float | None
    silence_pct: float | None
    avg_quality: float | None
    analyzed: int
    end_reasons: dict[str, int]
    sentiments: dict[str, int]
    topics: list[tuple[str, int]]
    checks: list[CheckRateOut]
    daily: list[DayOut]
    funnel: FunnelOut
    latency_pct: dict[str, PctOut]  # stt · llm · tts · total
    weekly: list[WeekOut]
    avg_totals: dict[str, int | None]  # stt · llm · tts → görüşme başına ortalama toplam ms
    retention_days: int


def _range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    """Varsayılan bitiş kurumun bugünü (sürecin günü değil); aralık en çok `RANGE_MAX_DAYS` gün."""
    end = end or today
    start = start or end - timedelta(days=29)
    if start > end or (end - start).days >= RANGE_MAX_DAYS:
        raise AppError("validation_error", 422, f"Tarih aralığı en çok {RANGE_MAX_DAYS} gün, başlangıç bitişten önce")
    return start, end


def _out(c: CallRow, names: dict[str, str]) -> dict[str, Any]:
    return {"id": str(c.id), "assistant": c.assistant, "actor": names.get(c.actor, c.actor),
            "created_at": c.created_at, "duration_s": c.duration_s, "turns": c.turns, "end_reason": c.end_reason,
            "errors": list(c.errors), "interruptions": c.interruptions, "latency_avg_ms": c.latency_avg_ms,
            "analysis_status": c.analysis_status, "sentiment": c.sentiment, "quality_score": c.quality_score,
            "channel": c.channel}


@router.get("", response_model=CallPageOut)
async def list_calls(start: date | None = None, end: date | None = None,
                     assistant: str | None = Query(default=None, max_length=80),
                     end_reason: Literal["client_left", "silence", "max_duration", "error"] | None = None,
                     sentiment: SentimentIn | None = None, *, errors: bool = False,
                     check: str | None = Query(default=None, max_length=200),
                     check_result: CheckResultIn | None = None,
                     pg: Page = Depends(offset_page(200)),
                     principal: Principal = Depends(current_principal),
                     insights: CallInsights = Depends(get_call_insights), scope: PgTenantScope = Depends(get_scope),
                     limits: TenantLimits = Depends(get_voice_limits), now: Clock = Depends(get_call_clock)):
    principal.require(Perm.VOICE_CALLS_VIEW)
    tz = await tenant_timezone(scope, principal)
    s, e = _range(start, end, tenant_today(tz, now()))
    rows, total = await insights.list(principal.tenant_id, CallFilter(
        s, e, assistant, end_reason, Sentiment(sentiment) if sentiment else None, errors, check,
        CheckResult(check_result) if check_result else None, pg.limit, pg.offset), tz)
    names = await people(scope, principal) if rows else {}
    return CallPageOut(items=[CallOut(**_out(r, names)) for r in rows], total=total,
                       retention_days=await limits.get(principal.tenant_id, Limit.VOICE_CALL_RETENTION_DAYS))


@router.get("/summary", response_model=CallStatsOut)
async def call_summary(start: date | None = None, end: date | None = None,
                       assistant: str | None = Query(default=None, max_length=80),
                       check: str | None = Query(default=None, max_length=200),
                       check_result: CheckResultIn | None = None,
                       principal: Principal = Depends(current_principal),
                       insights: CallInsights = Depends(get_call_insights),
                       limits: TenantLimits = Depends(get_voice_limits), scope: PgTenantScope = Depends(get_scope),
                       now: Clock = Depends(get_call_clock)):
    principal.require(Perm.VOICE_CALLS_VIEW)
    tz = await tenant_timezone(scope, principal)
    s, e = _range(start, end, tenant_today(tz, now()))
    v = await insights.stats(principal.tenant_id, s, e, tz, assistant, check, check_result)
    return CallStatsOut.of(
        v, start=s, end=e, latency_pct={k: PctOut(p50_ms=a, p95_ms=b) for k, (a, b) in v.latency_pct.items()},
        retention_days=await limits.get(principal.tenant_id, Limit.VOICE_CALL_RETENTION_DAYS))


@router.get("/outcomes.csv", response_class=StreamingResponse, responses={200: {"content": {"text/csv": {}}}})
async def outcomes_csv(assistant: str = Query(min_length=1, max_length=80), start: date | None = None,
                       end: date | None = None, principal: Principal = Depends(current_principal),
                       insights: CallInsights = Depends(get_call_insights),
                       export: CallOutcomeExport = Depends(get_call_outcome_export),
                       scope: PgTenantScope = Depends(get_scope), now: Clock = Depends(get_call_clock)):
    """Görüşme sonuçları (GS, K12): asistan zorunlu, dönem listeyle aynı kural; denetim kaydı akıştan önce
    (`outcome_schemas`), satırlar parça parça."""
    principal.require(Perm.VOICE_CALLS_VIEW)
    tz = await tenant_timezone(scope, principal)
    s, e = _range(start, end, tenant_today(tz, now()))
    schemas = await insights.outcome_schemas(principal.tenant_id, assistant, s, e, tz, principal.subject)
    return StreamingResponse(export.lines(principal.tenant_id, assistant, s, e, tz, schemas),
                             media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="gorusme-sonuclari-{s}-{e}.csv"'})


@router.get("/{call_id}", response_model=CallDetailOut)
async def call_detail(call_id: UUID, principal: Principal = Depends(current_principal),
                      insights: CallInsights = Depends(get_call_insights), scope: PgTenantScope = Depends(get_scope)):
    """Transkript ve analiz; açmak denetim kaydı yazar."""
    principal.require(Perm.VOICE_CALLS_VIEW)
    d = await insights.get(principal.tenant_id, call_id, principal.subject)
    if d is None:
        raise AppError("not_found", 404, "Görüşme bulunamadı")
    names = await people(scope, principal)
    checks = [CheckOut(item=str(c.get("item") or ""), result=c.get("result") if c.get("result") in
                       CHECK_RESULTS else None, evidence=str(c.get("evidence") or ""),
                       turn=c.get("turn") if isinstance(c.get("turn"), int) else None) for c in d.checklist]
    return CallDetailOut.of(
        d, **_out(d.call, names), stt=PairOut(avg_ms=d.stt[0], max_ms=d.stt[1], total_ms=d.totals[0]),
        llm=PairOut(avg_ms=d.llm[0], max_ms=d.llm[1], total_ms=d.totals[1]),
        tts=PairOut(avg_ms=d.tts[0], max_ms=d.tts[1], total_ms=d.totals[2]), checklist=checks, transcript=d.turns,
        outcome=_outcome_out(d.outcome))
