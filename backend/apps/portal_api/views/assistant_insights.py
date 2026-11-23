"""Asistan detayı (kurum sahibi/yöneticisi): kullanım, sağlık, kalite skoru, bağlantılar, soru konuları.

İçerik yok: kullanım LiteLLM'in asistan etiketinden, sağlık koşu özetinden (ADR-031), kalite değerlendirme
koşularından (ADR-024), soru konuları k-anonim toplulaştırmadan (ADR-033), memnuniyet geri bildirim sayılarından
(ADR-036).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from uuid import UUID

from apps.portal_api.views.assistant_health import (
    AssistantHealth,
    ConnectionHealth,
    GuardBlocks,
    RecentError,
    Reliability,
)
from modules.conversations.contract import Satisfaction
from modules.platform.contract import DayUsage, Metrics

EVAL_HISTORY = 5


@dataclass(frozen=True)
class EvalScore:
    run_id: UUID
    finished_at: datetime | None
    total: int
    passed: int
    partial: int
    failed: int

    @property
    def score(self) -> float:
        return self.passed / self.total if self.total else 0.0


@dataclass(frozen=True)
class QuestionTopic:
    label: str                       # konunun temsilci sorusu (maskeli) — en az k farklı kişi sorduysa
    questions: int
    people: int
    not_found: int                   # bu konuda cevapsız kalan (dokümanda yok)


@dataclass(frozen=True)
class AssistantInsights:
    assistant_id: UUID | None        # yerleşik asistanda (genel, doküman) yok
    slug: str
    name: str
    start: date
    end: date
    days: list[DayUsage]
    totals: Metrics
    health: AssistantHealth | None
    guard_blocks: list[GuardBlocks]
    connections: list[ConnectionHealth]
    recent_errors: list[RecentError]
    evals: list[EvalScore]
    topics_enabled: bool = False
    topics: list[QuestionTopic] = field(default_factory=list[QuestionTopic])
    topics_computed_at: datetime | None = None
    satisfaction: Satisfaction = field(default_factory=Satisfaction)   # 👍/👎 sayıları (ADR-036), içerik yok
    builtin: bool = False
    ratings_daily: list[tuple[date, int, int]] = field(default_factory=list[tuple[date, int, int]])   # gün, 👍, 👎
    # gün: çağrı, hata, bulamadım, p95
    health_daily: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])


    reliability: list[Reliability] = field(default_factory=list[Reliability])   # DG: yakalanıp yeniden denenen sorunlar
