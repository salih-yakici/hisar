"""conversations sözleşme sahtesi: `FakeQuestions` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.core.fakes import now


class FakeQuestions:
    """Soru konuları (ADR-033): kurum ayarı + yakalanan (maskeli) sorular + hazır konular."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        for name in ("question_settings", "captured_questions", "question_topics"):
            if not hasattr(world, name):
                setattr(world, name, {} if name != "captured_questions" else [])

    async def setting(self):
        return self._w.question_settings.get(self._t, (False, None, None, None))

    async def enabled(self):
        return (await self.setting())[0]

    async def set_enabled(self, enabled, actor):
        was, salt, _, _ = await self.setting()
        if enabled and not was:
            from modules.conversations.domain.question_insights import new_salt
            salt = new_salt()
        self._w.question_settings[self._t] = (enabled, salt, actor, now())
        if not enabled:
            self._w.captured_questions[:] = [q for q in self._w.captured_questions if q[0] != self._t]
            self._w.question_topics.pop(self._t, None)

    async def capture(self, assistant_slug, person, question, not_found):
        self._w.captured_questions.append((self._t, assistant_slug, person, question, not_found))

    async def topics(self, assistant_slug):
        rows = self._w.question_topics.get(self._t, {}).get(assistant_slug, [])
        return rows, (now() if rows else None)

    async def all_topics(self, limit=30):
        rows = [{"assistant_slug": slug, **r} for slug, items in self._w.question_topics.get(self._t, {}).items()
                for r in items]
        return sorted(rows, key=lambda r: -r["questions"])[:limit]
