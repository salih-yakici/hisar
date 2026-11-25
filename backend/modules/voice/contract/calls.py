"""Sesli görüşme analizi ve analitiği (SES S6b, ADR-089 ek 3): voice-worker'ın kuyruğu ve iş akışı adı, analiz
durumları; portalın okuma yüzü (`CallInsights`: liste, ayrıntı, özet)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from modules.voice.contract.values import CheckResult, Sentiment

__all__ = ["CALL_QUEUE", "CALL_WORKFLOW", "CALL_CLASS", "ANALYSIS_STATUSES", "CallFilter", "CallRow",
           "CallTurnView", "CallDetail", "CallDay", "CallCheckRate", "CallWeek", "CallFunnel", "CallStatsView",
           "CallInsights"]

CALL_QUEUE = "voice.call"                  # BATCH_APP (hisar-voice) içinde, kurum başına bölümlü
CALL_WORKFLOW = "voice.call_analysis"
CALL_CLASS = "voice.call"                  # DBOS sınıf adı (ADR-096)
ANALYSIS_STATUSES = ("none", "pending", "done", "failed", "skipped")


@dataclass(frozen=True)
class CallFilter:
    start: date                                # gün sınırları kurumun saat diliminde (DZ3 A5)
    end: date
    assistant: str | None = None               # asistanın kısa adı
    end_reason: str | None = None
    sentiment: Sentiment | None = None
    errors_only: bool = False
    check_item: str | None = None              # kontrol maddesi (sonucuyla birlikte süzer)
    check_result: CheckResult | None = None    # CHECK_RESULTS
    limit: int = 50
    offset: int = 0


@dataclass(frozen=True)
class CallRow:
    id: UUID
    assistant: str
    actor: str
    created_at: datetime
    duration_s: float
    turns: int
    end_reason: str
    errors: tuple[str, ...]
    interruptions: int
    latency_avg_ms: int | None
    analysis_status: str
    sentiment: Sentiment | None
    quality_score: float | None


@dataclass(frozen=True)
class CallTurnView:
    seq: int
    role: str                                  # user · assistant
    text: str
    at_ms: int
    interrupted: bool


@dataclass(frozen=True)
class CallDetail:
    call: CallRow
    stt: tuple[int | None, int | None]
    llm: tuple[int | None, int | None]
    tts: tuple[int | None, int | None]
    user_talk_s: float | None
    bot_talk_s: float | None
    latency_p95_ms: int | None
    summary: str | None
    topics: tuple[str, ...]
    reason: str | None
    checklist: tuple[dict[str, Any], ...]      # {item, result?, evidence?, turn?}
    analysis_error: str | None
    purged: bool                               # saklama süresi doldu: turlar ve analiz metni silindi
    turns: tuple[CallTurnView, ...] = ()
    totals: tuple[int | None, int | None, int | None] = (None, None, None)   # STT, LLM, TTS toplam ms (eski: None)
    latency_parts: dict[str, int] | None = None   # bekleme kırılımı: parça → cevap başına ortalama ms (eski: None)


@dataclass(frozen=True)
class CallDay:
    day: date
    calls: int
    errored: int
    left: int = 0                              # hatasız, kullanıcı kapattı


@dataclass(frozen=True)
class CallWeek:
    week: date                                 # haftanın pazartesisi (kurumun saat diliminde)
    positive: int
    neutral: int
    negative: int


@dataclass(frozen=True)
class CallFunnel:
    started: int
    user_spoke: int                            # kullanıcı en az bir kez konuştu
    answered: int                              # en az bir asistan cevabı
    clean: int                                 # cevap aldı ve hatasız bitti
    positive: int                              # hatasız ve kullanıcının tonu olumlu


@dataclass(frozen=True)
class CallCheckRate:
    item: str
    met: int
    failed: int
    not_applicable: int


@dataclass(frozen=True)
class CallStatsView:
    calls: int
    avg_duration_s: float | None
    avg_turns: float | None
    error_rate: float | None                   # en az bir hatası olan görüşme / görüşme
    errors_by_stage: dict[str, int]            # stt · llm · tts · other → hatalı görüşme sayısı
    avg_stt_ms: int | None
    avg_llm_ms: int | None
    avg_tts_ms: int | None
    avg_latency_ms: int | None
    avg_interruptions: float | None
    talk_user_pct: float | None                # konuşma süresinin görüşme süresine oranı
    talk_bot_pct: float | None
    silence_pct: float | None
    avg_quality: float | None
    analyzed: int
    end_reasons: dict[str, int] = field(default_factory=dict[str, int])
    sentiments: dict[str, int] = field(default_factory=dict[str, int])
    topics: tuple[tuple[str, int], ...] = ()
    checks: tuple[CallCheckRate, ...] = ()
    daily: tuple[CallDay, ...] = ()
    funnel: CallFunnel = CallFunnel(0, 0, 0, 0, 0)
    # aşama → (p50, p95) ms
    latency_pct: dict[str, tuple[int | None, int | None]] = field(
        default_factory=dict[str, tuple[int | None, int | None]])
    weekly: tuple[CallWeek, ...] = ()
    # aşama → görüşme başına ortalama toplam ms
    avg_totals: dict[str, int | None] = field(default_factory=dict[str, int | None])


class CallInsights(Protocol):
    """Kurumun sesli görüşmeleri (RLS). Ayrıntıyı okumak denetim kaydı yazar (`voice.call_viewed`, kim)."""

    async def list(self, tenant_id: UUID, f: CallFilter, timezone: str) -> tuple[list[CallRow], int]:
        """`timezone`: kurumun saat dilimi (IANA; platform `TenantAccount.timezone`) — gün sınırları onunla."""
        ...

    async def get(self, tenant_id: UUID, call_id: UUID, viewer: str) -> CallDetail | None: ...

    async def stats(self, tenant_id: UUID, start: date, end: date, timezone: str, assistant: str | None = None,
                    check_item: str | None = None, check_result: str | None = None) -> CallStatsView:
        """Günler ve haftalar kurumun saat diliminde (`timezone`, DZ3 A5)."""
        ...
