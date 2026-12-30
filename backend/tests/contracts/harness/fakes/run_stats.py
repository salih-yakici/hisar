"""harness sözleşme sahtesi: `FakeRunStats` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations

from modules.harness.contract import RunDetail, RunDetailState


class FakeRunStats:
    """`RunStats` (ADR-031): SQL toplamı DB testinde; burada kuruma göre hazır satırlar (`world.run_stats`), yalnızca
    kısa ad, kanal, bitiş, `before`, `limit` ve kişi süzgeci (sözleşme testi: test_run_stats.py). `timezone` (BK D3)
    imza uyumu içindir: sahte tarih aralığına ve güne göre süzmez (gün sınırı Postgres tarafında sınanır)."""

    def __init__(self, world, tenant_id) -> None:
        self._rows = getattr(world, "run_stats", {}).get(tenant_id, {})
        self.ranges: list = []

    async def per_assistant(self, start, end, slug=None, *, timezone):
        self.ranges.append((start, end))
        return [r for r in self._rows.get("per_assistant", []) if slug is None or r["assistant_slug"] == slug]

    async def daily(self, start, end, slug=None, *, timezone):
        return [r for r in self._rows.get("daily", []) if slug is None or r["assistant_slug"] == slug]

    async def activity(self, start, end, timezone, slug=None):
        return self._rows.get("activity", [])

    async def channels_daily(self, start, end, slug=None, *, timezone):
        return self._rows.get("channels", [])

    async def errors_by_category(self, start, end, slug=None, *, timezone):
        return [r for r in self._rows.get("categories", []) if slug is None or r["assistant_slug"] == slug]

    async def guard_blocks(self, start, end, slug=None, *, timezone):
        return self._rows.get("guards", [])

    async def reliability(self, start, end, slug=None, *, timezone):
        return self._rows.get("reliability", [])

    async def connections(self, start, end, slug=None, *, timezone):
        return self._rows.get("connections", [])

    async def recent_errors(self, start, end, limit, slug=None, *, timezone):
        return [r for r in self._rows.get("recent", []) if slug is None or r["assistant_slug"] == slug][:limit]

    async def list_runs(self, start, end, slug, channel, finish, limit, before=None, *, timezone):
        rows = [r for r in self._rows.get("runs", []) if (slug is None or r["assistant_slug"] == slug)
                and (channel is None or r["channel"] == channel) and (finish is None or r["finish"] == finish)
                and (before is None or r["started_at"] < before)]
        return sorted(rows, key=lambda r: r["started_at"], reverse=True)[:limit]

    async def get_run(self, run_id):
        return next((r for r in self._rows.get("runs", []) if r["id"] == run_id), None)

    async def get_run_detail(self, run_id, retention_days):
        """Hazır satır (`world.run_stats` › `details`: koşu → `RunDetail`); koşu var, ayrıntısı verilmediyse kapalı."""
        if await self.get_run(run_id) is None:
            return None
        return self._rows.get("details", {}).get(run_id, RunDetail(RunDetailState.OFF, []))

    async def end_users(self, start, end, limit, *, timezone):
        return self._rows.get("end_users", [])[:limit]

    async def users(self, start, end, limit, *, timezone):
        return self._rows.get("users", [])[:limit]

    async def value(self, start, end, *, timezone):
        return self._rows.get("value", [])

    async def tokens_since(self, since, subject=None):
        return {k: v for k, v in self._rows.get("month_tokens", {}).items() if subject is None or k == subject}
