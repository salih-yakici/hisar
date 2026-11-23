"""platform sözleşme sahtesi: `FakeUsageSource` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeUsageSource:
    """UsageSource: istenen takım/etiketleri kaydeder."""

    def __init__(self) -> None:
        self.team_calls: list[str] = []
        self.tag_calls: list[list[str]] = []

    async def team_days(self, team_id, start, end):
        from modules.platform.contract import DayUsage, Metrics

        self.team_calls.append(team_id)
        return [DayUsage(end, Metrics(requests=4, prompt_tokens=40, completion_tokens=10, spend=0.2),
                         {"strong": Metrics(requests=4)}, {})]

    async def tag_totals(self, tags, start, end):
        from modules.platform.contract import Metrics

        self.tag_calls.append(list(tags))
        return {t: Metrics(requests=1) for t in tags}

    async def tag_days(self, tag, start, end):
        from modules.platform.contract import DayUsage, Metrics

        self.tag_calls.append([tag])
        return [DayUsage(end, Metrics(requests=3, prompt_tokens=300, completion_tokens=30, spend=0.5))]
