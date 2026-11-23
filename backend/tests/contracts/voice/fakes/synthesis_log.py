"""voice sözleşme sahtesi: `FakeSynthesisLog` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


class FakeSynthesisLog:
    def __init__(self):
        self.rows: list = []                     # (tenant, Synthesis, voice_id)

    async def record(self, tenant_id, entry):
        from modules.voice.contract import Synthesis
        self.rows.append((tenant_id, Synthesis(uuid4(), entry.voice, entry.voice_name, entry.channel, entry.actor,
                                               entry.chars, entry.duration_ms, datetime.now(UTC)), entry.voice_id))

    def _mine(self, tenant_id):
        return [(s, v) for t, s, v in reversed(self.rows) if t == tenant_id]

    async def for_voice(self, tenant_id, voice_id, limit):
        return [s for s, v in self._mine(tenant_id) if v == voice_id][:limit]

    async def near_duration(self, tenant_id, duration_ms, tolerance_ms, limit):
        return [s for s, _ in self._mine(tenant_id) if abs(s.duration_ms - duration_ms) <= tolerance_ms][:limit]

    async def purge(self, tenant_id, older_than_days):
        before = len(self.rows)
        self.rows = [r for r in self.rows if r[0] != tenant_id
                     or (datetime.now(UTC) - r[1].created_at).days < older_than_days]
        return before - len(self.rows)
