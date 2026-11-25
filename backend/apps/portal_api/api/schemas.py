from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import Query
from pydantic import BaseModel, Field

from apps.shared.api.schemas import (
    AssistantHealthOut,
    ConnectionHealthOut,
    GuardBlocksOut,
    HealthDayOut,
    MetricsOut,
    RecentErrorOut,
    ReliabilityOut,
    UsageDayOut,
)

# portal API şemalarının ortak tabanı; tanım apps/shared (ADR-069 ek 1)
from apps.shared.api.schemas import OutModel as OutModel


@dataclass(frozen=True, slots=True)
class Page:
    limit: int
    offset: int = 0


def page(max_limit: int = 100) -> Callable[..., Page]:
    """Sayfalama bağımlılığı (yalnızca `limit`); üst sınır uç başına."""
    def dependency(limit: int = Query(50, ge=1, le=max_limit)) -> Page:
        return Page(limit)
    return dependency


def offset_page(max_limit: int = 100) -> Callable[..., Page]:
    """`limit` + `offset` alan uçlar için sayfalama bağımlılığı."""
    def dependency(limit: int = Query(50, ge=1, le=max_limit), offset: int = Query(0, ge=0, le=100_000)) -> Page:
        return Page(limit, offset)
    return dependency


class EvalScoreOut(OutModel):
    run_id: UUID
    finished_at: datetime | None
    total: int
    passed: int
    partial: int
    failed: int
    score: float                      # geçen / toplam


class QuestionTopicOut(OutModel):
    label: str                        # konunun temsilci sorusu (maskeli)
    questions: int
    people: int
    not_found: int


GuardrailAction = Literal["MASK", "BLOCK"]


# --- REST API bağlantısı (ADR-051) ---
ApiAuth = Literal["none", "bearer", "api_key_header", "api_key_query", "basic"]


class RatingDayOut(OutModel):
    day: date
    up: int
    down: int


class AssistantInsightsOut(OutModel):
    assistant_id: UUID | None                 # yerleşik asistanda yok
    slug: str
    name: str
    start: date
    end: date
    totals: MetricsOut
    daily: list[UsageDayOut]
    health: AssistantHealthOut | None
    guard_blocks: list[GuardBlocksOut]
    connections: list[ConnectionHealthOut]
    recent_errors: list[RecentErrorOut]
    evals: list[EvalScoreOut]                 # son değerlendirmeler, en yeni önce
    reliability: list[ReliabilityOut] = []    # DG: yakalanıp yeniden denenen sorunlar (neden başına)
    retention_days: int                       # koşu özeti saklama (sağlık bölümünün en çok geriye bakışı)
    topics_enabled: bool
    topics: list[QuestionTopicOut]
    topics_computed_at: datetime | None
    satisfaction: "SatisfactionOut"
    builtin: bool = False                     # genel / doküman asistanı: değerlendirme ve soru konuları yok
    satisfaction_daily: list[RatingDayOut] = []
    health_daily: list[HealthDayOut] = []


# --- Kendini iyileştiren döngü (ADR-036) ----------------------------------------------------------------


class SatisfactionOut(OutModel):
    up: int
    down: int
    reasons: dict[str, int]           # yalnızca olumsuz geri bildirim nedenleri, sayı
    pending_candidates: int           # paylaşılmış, yöneticinin bakmadığı geri bildirim


AssistantInsightsOut.model_rebuild()


class UseAccessIn(BaseModel):
    """Yalnızca kullanır kademesi olan ürünlerin grupları (YT3 K1, K9: kurulu ajan, bağlantı, ses): boş liste =
    kurumdaki herkes. Sınır `resource_groups_max` (serviste); grup yolu biçimi koleksiyon / asistan kuralıyla aynı."""
    allowed_groups: list[str] = Field(default_factory=list[str], max_length=200)
