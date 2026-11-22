"""Analitik › Sesli görüşmeler (SES S6b, ADR-089 ek 3): kurumun sesli görüşmeleri — liste, ayrıntı (transkript ve
analiz), özet. Yalnızca owner / admin (Analitik). Ayrıntıyı açmak denetim kaydı yazar (`voice.call_viewed`). Kişi
kimliği e-postaya çevrilir; ses saklanmaz, metin `voice_call_retention_days` sonra silinir."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.voice.detect import people, tenant_timezone
from apps.portal_api.dependencies import get_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from apps.portal_api.wiring.voice import get_call_insights, get_voice_limits
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import TenantLimits
from modules.voice.contract import CallFilter, CallInsights, CallRow

router = APIRouter(prefix="/voice/calls")
RANGE_MAX_DAYS = 366


class CallOut(BaseModel):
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
    sentiment: str | None
    quality_score: float | None


class CallPageOut(BaseModel):
    items: list[CallOut]
    total: int
    retention_days: int


class PairOut(BaseModel):
    avg_ms: int | None
    max_ms: int | None
    total_ms: int | None = None  # görüşme boyunca toplam (eski görüşmelerde yok)


class TurnOut(BaseModel):
    seq: int
    role: Literal["user", "assistant"]
    text: str
    at_ms: int
    interrupted: bool


class CheckOut(BaseModel):
    item: str
    result: Literal["uydu", "uymadi", "gecersiz"] | None = None
    evidence: str = ""
    turn: int | None = None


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


class DayOut(BaseModel):
    day: date
    calls: int
    errored: int
    left: int = 0                   # hatasız, kullanıcı kapattı


class WeekOut(BaseModel):
    week: date                      # haftanın pazartesisi
    olumlu: int
    notr: int
    olumsuz: int


class FunnelOut(BaseModel):
    started: int
    user_spoke: int
    answered: int
    clean: int
    positive: int


class PctOut(BaseModel):
    p50_ms: int | None
    p95_ms: int | None


class CheckRateOut(BaseModel):
    item: str
    met: int
    failed: int
    not_applicable: int


class CallStatsOut(BaseModel):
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


def _range(start: date | None, end: date | None) -> tuple[date, date]:
    end = end or date.today()
    start = start or end - timedelta(days=29)
    if start > end or (end - start).days >= RANGE_MAX_DAYS:
        raise AppError("validation_error", 422, f"Tarih aralığı en çok {RANGE_MAX_DAYS} gün, başlangıç bitişten önce")
    return start, end


def _out(c: CallRow, names: dict[str, str]) -> dict:
    return {"id": str(c.id), "assistant": c.assistant, "actor": names.get(c.actor, c.actor),
            "created_at": c.created_at, "duration_s": c.duration_s, "turns": c.turns, "end_reason": c.end_reason,
            "errors": list(c.errors), "interruptions": c.interruptions, "latency_avg_ms": c.latency_avg_ms,
            "analysis_status": c.analysis_status, "sentiment": c.sentiment, "quality_score": c.quality_score}


@router.get("", response_model=CallPageOut)
async def list_calls(start: date | None = None, end: date | None = None,
                     assistant: str | None = Query(default=None, max_length=80),
                     end_reason: Literal["client_left", "silence", "max_duration", "error"] | None = None,
                     sentiment: Literal["olumlu", "notr", "olumsuz"] | None = None, errors: bool = False,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                     check: str | None = Query(default=None, max_length=200),
                     check_result: Literal["uydu", "uymadi", "gecersiz"] | None = None,
                     limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0, le=100_000),
                     principal: Principal = Depends(current_principal),
                     insights: CallInsights = Depends(get_call_insights), scope: PgTenantScope = Depends(get_scope),
                     limits: TenantLimits = Depends(get_voice_limits)):
    principal.require(Perm.VOICE_CALLS_VIEW)
    s, e = _range(start, end)
    rows, total = await insights.list(principal.tenant_id, CallFilter(
        s, e, assistant, end_reason, sentiment, errors, check, check_result, limit, offset),
        await tenant_timezone(scope, principal))
    names = await people(scope, principal) if rows else {}
    return CallPageOut(items=[CallOut(**_out(r, names)) for r in rows], total=total,
                       retention_days=await limits.get(principal.tenant_id, Limit.VOICE_CALL_RETENTION_DAYS))


@router.get("/summary", response_model=CallStatsOut)
async def call_summary(start: date | None = None, end: date | None = None,
                       assistant: str | None = Query(default=None, max_length=80),
                       check: str | None = Query(default=None, max_length=200),
                       check_result: Literal["uydu", "uymadi", "gecersiz"] | None = None,
                       principal: Principal = Depends(current_principal),
                       insights: CallInsights = Depends(get_call_insights),
                       limits: TenantLimits = Depends(get_voice_limits), scope: PgTenantScope = Depends(get_scope)):
    principal.require(Perm.VOICE_CALLS_VIEW)
    s, e = _range(start, end)
    v = await insights.stats(principal.tenant_id, s, e, await tenant_timezone(scope, principal), assistant, check,
                             check_result)
    return CallStatsOut(
        start=s, end=e, calls=v.calls, avg_duration_s=v.avg_duration_s, avg_turns=v.avg_turns,
        error_rate=v.error_rate, errors_by_stage=v.errors_by_stage, avg_stt_ms=v.avg_stt_ms,
        avg_llm_ms=v.avg_llm_ms, avg_tts_ms=v.avg_tts_ms, avg_latency_ms=v.avg_latency_ms,
        avg_interruptions=v.avg_interruptions, talk_user_pct=v.talk_user_pct, talk_bot_pct=v.talk_bot_pct,
        silence_pct=v.silence_pct, avg_quality=v.avg_quality, analyzed=v.analyzed, end_reasons=v.end_reasons,
        sentiments=v.sentiments, topics=list(v.topics),
        checks=[CheckRateOut(item=c.item, met=c.met, failed=c.failed, not_applicable=c.not_applicable)
                for c in v.checks],
        daily=[DayOut(day=d.day, calls=d.calls, errored=d.errored, left=d.left) for d in v.daily],
        funnel=FunnelOut(started=v.funnel.started, user_spoke=v.funnel.user_spoke, answered=v.funnel.answered,
                         clean=v.funnel.clean, positive=v.funnel.positive),
        latency_pct={k: PctOut(p50_ms=a, p95_ms=b) for k, (a, b) in v.latency_pct.items()},
        weekly=[WeekOut(week=w.week, olumlu=w.olumlu, notr=w.notr, olumsuz=w.olumsuz) for w in v.weekly],
        avg_totals=v.avg_totals,
        retention_days=await limits.get(principal.tenant_id, Limit.VOICE_CALL_RETENTION_DAYS))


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
                       ("uydu", "uymadi", "gecersiz") else None, evidence=str(c.get("evidence") or ""),
                       turn=c.get("turn") if isinstance(c.get("turn"), int) else None) for c in d.checklist]
    return CallDetailOut(
        **_out(d.call, names), stt=PairOut(avg_ms=d.stt[0], max_ms=d.stt[1], total_ms=d.totals[0]),
        llm=PairOut(avg_ms=d.llm[0], max_ms=d.llm[1], total_ms=d.totals[1]),
        tts=PairOut(avg_ms=d.tts[0], max_ms=d.tts[1], total_ms=d.totals[2]),
        user_talk_s=d.user_talk_s, bot_talk_s=d.bot_talk_s, latency_p95_ms=d.latency_p95_ms, summary=d.summary,
        topics=list(d.topics), reason=d.reason, checklist=checks, analysis_error=d.analysis_error, purged=d.purged,
        transcript=[TurnOut(seq=t.seq, role=t.role, text=t.text, at_ms=t.at_ms, interrupted=t.interrupted)
                    for t in d.turns], latency_parts=d.latency_parts)
