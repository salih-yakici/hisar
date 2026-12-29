"""Analitik genel bakışın desenleri (yeniden tasarım, 2026-11-10): haftanın günü × saat yoğunluğu, günlük kanal
kırılımı, kurum geneli soru konuları (soru konuları açıksa; maskeli temsilci soru) ve dönemdeki asistan yayınları
(grafik üzerindeki olay işaretleri). Kullanım raporu gibi owner/admin; içerik yok."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from apps.shared.views.assistant_health import assistant_names, name_of
from apps.shared.views.days import Clock, tenant_today
from apps.shared.views.ports import ViewScope
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.harness.contract import Channel
from modules.platform.contract import clean_range

TOPICS_MAX = 30


@dataclass(frozen=True)
class TopicRow:
    assistant_slug: str
    assistant_name: str
    label: str
    questions: int
    people: int
    not_found: int


@dataclass(frozen=True)
class PatternEvent:
    day: date
    kind: str                    # publish
    label: str
    ref: str                     # asistanın kısa adı


@dataclass
class UsagePatterns:
    start: date
    end: date
    # (dow 1–7, hour 0–23, runs)
    activity: list[tuple[int, int, int]] = field(default_factory=list[tuple[int, int, int]])
    # (gün, kanal, koşu)
    channels: list[tuple[date, Channel, int]] = field(default_factory=list[tuple[date, Channel, int]])
    topics_enabled: bool = False
    topics: list[TopicRow] = field(default_factory=list[TopicRow])
    events: list[PatternEvent] = field(default_factory=list[PatternEvent])


class UsagePatternsService:
    def __init__(self, scope: ViewScope, retention_days: int, now: Clock) -> None:
        self._scope, self._retention, self._now = scope, retention_days, now

    async def report(self, actor: Principal, start: date | None, end: date | None,
                     slug: str | None = None) -> UsagePatterns:
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            tz = await uow.tenants.timezone()
            today = tenant_today(tz, self._now())
            start, end = clean_range(start, end, today)
            start = max(start, today - timedelta(days=self._retention - 1))     # koşu özetinin saklama süresi
            end = max(end, start)
            assistants = await uow.assistants.list()
            names = assistant_names(assistants, await uow.general_assistant.get())
            activity = await uow.runs.activity(start, end, tz, slug)
            channels = await uow.runs.channels_daily(start, end, slug, timezone=tz)
            enabled = await uow.questions.enabled()
            topics = await uow.questions.all_topics(TOPICS_MAX) if enabled else []
        events = sorted(
            (PatternEvent(a.published_at.date(), "publish", f"{a.name} v{a.published_version}", a.slug)
             for a in assistants
             if a.published_at and start <= a.published_at.date() <= end and (slug is None or a.slug == slug)),
            key=lambda e: e.day)
        return UsagePatterns(
            start, end,
            [(int(r["dow"]), int(r["hour"]), int(r["runs"])) for r in activity],
            [(r["day"], Channel(r["channel"]), int(r["runs"])) for r in channels],
            enabled,
            [TopicRow(t["assistant_slug"], name_of(t["assistant_slug"], names), t["label"], int(t["questions"]),
                      int(t["people"]), int(t["not_found"]))
             for t in topics if slug is None or t["assistant_slug"] == slug],
            events)
