"""harness sözleşme sahtesi: `FakeWorkload` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations


class FakeWorkload:
    """AssistantWorkload (AR): süren koşular `busy_runs` (kiracı, kısa ad) → sayı; görevler sahte görev deposundan."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _busy(self):
        return self._w.__dict__.setdefault("busy_runs", {})

    async def busy_runs(self, slug):
        return self._busy().get((self._t, slug), 0)

    async def cancel_runs(self, slug):
        return self._busy().pop((self._t, slug), 0)

    async def tasks_for(self, assistant_id):
        return sum(1 for tid, t in self._w.__dict__.get("agent_tasks", {}).values()
                   if tid == self._t and t.assistant_id == assistant_id)

    async def api_calls(self, slug, days):
        return self._w.__dict__.get("api_calls", {}).get((self._t, slug), 0)
