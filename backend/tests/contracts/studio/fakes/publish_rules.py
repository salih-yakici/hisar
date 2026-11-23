"""studio sözleşme sahtesi: `FakePublishRules` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.core.fakes import now


class FakePublishRules:
    """Kurumun yayın kuralları (ADR-043): satır yoksa kural yok."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        from modules.studio.contract import PublishRules
        return self._w.__dict__.setdefault("publish_rules", {}).get(self._t, PublishRules())

    async def save(self, min_eval_score, require_eval, actor):
        from modules.studio.contract import PublishRules
        self._w.__dict__.setdefault("publish_rules", {})[self._t] = PublishRules(min_eval_score, require_eval, actor,
                                                                                now())
