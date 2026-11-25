"""conversations sözleşme sahtesi: `FakeFeedback` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from uuid import uuid4
from zoneinfo import ZoneInfo

from tests.contracts.core.fakes import now


class FakeFeedback:
    """FeedbackRepository (ADR-036): kurum + kullanıcı süzgeçli; konuşma silinince geri bildirim de yok (CASCADE)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "feedback"):
            world.feedback = {}

    def _alive(self):
        return {k: v for k, v in self._w.feedback.items()
                if k[0] == self._t and k[1] in self._w.conversations}

    async def target_ids(self):
        """Tutarlılık göstergesi (HS): geri bildirimlerin işaret ettiği (asistan, koleksiyon) kimlikleri."""
        targets = [v["target"] for v in self._alive().values()]
        return ({t.id for t in targets if t.kind == "assistant"}, {t.id for t in targets if t.kind == "collection"})

    async def upsert(self, user_id, conversation_id, seq, target, fb, question, answer, sources):
        key = (self._t, conversation_id, seq, user_id)
        old = self._w.feedback.get(key)
        status = "none" if not fb.share else (
            old["status"] if old and old["status"] in ("accepted", "dismissed") else "pending")
        self._w.feedback[key] = {
            "id": old["id"] if old else uuid4(), "target": target, "rating": fb.rating, "reason": fb.reason,
            "note": fb.note, "shared": fb.share, "question": question if fb.share else None,
            "answer": answer if fb.share else None, "sources": sources if fb.share else [], "status": status,
            "created_at": old["created_at"] if old else now()}

    async def delete(self, user_id, conversation_id, seq):
        return self._w.feedback.pop((self._t, conversation_id, seq, user_id), None) is not None

    async def for_conversation(self, user_id, conversation_id):
        from modules.conversations.contract import Feedback
        return {k[2]: Feedback(k[2], v["rating"], v["reason"], v["note"], v["shared"], v["created_at"])
                for k, v in self._alive().items() if k[1] == conversation_id and k[3] == user_id}

    @staticmethod
    def _builtin(target, slug):
        """Yerleşik asistanın süzgeci (Postgres `_scope`): doküman asistanı koleksiyon sohbeti, genel asistan
        asistansız ve koleksiyonsuz sohbet; başka kısa ad hiçbir şey."""
        return ((slug == "document-assistant" and target.kind == "collection")
                or (slug == "general-assistant" and target.kind == "general"))

    def _scoped(self, v, slug, assistant_id):
        t = v["target"]
        return t.kind == "assistant" and t.id == assistant_id if assistant_id is not None else self._builtin(t, slug)

    async def ratings_daily(self, slug, start, end, assistant_id=None, *, timezone):
        days: dict = {}
        for v in self._alive().values():
            if start <= v["created_at"] < end and self._scoped(v, slug, assistant_id):
                day = v["created_at"].astimezone(ZoneInfo(timezone)).date()
                up, down = days.get(day, (0, 0))
                days[day] = (up + (v["rating"] == 1), down + (v["rating"] == -1))
        return [(d, u, n) for d, (u, n) in sorted(days.items())]

    async def satisfaction_by_slug(self, slug, start, end):
        from modules.conversations.contract import Satisfaction
        rows = [v for v in self._alive().values()
                if start <= v["created_at"] < end and self._builtin(v["target"], slug)]
        reasons: dict[str, int] = {}
        for v in rows:
            if v["rating"] == -1 and v["reason"]:
                reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
        return Satisfaction(sum(v["rating"] == 1 for v in rows), sum(v["rating"] == -1 for v in rows), reasons, 0)

    async def pending_candidates(self):
        return sum(1 for v in self._alive().values() if v["status"] == "pending")

    async def counts_by_slug(self, start, end, slugs):
        out: dict[str, tuple[int, int]] = {}
        for v in self._alive().values():
            if not start <= v["created_at"] < end:
                continue
            t = v["target"]          # Postgres: eşlemede olmayan asistan da genel asistana sayılır
            slug = (slugs.get(t.id) if t.kind == "assistant" else None) or (
                "document-assistant" if t.kind == "collection" else "general-assistant")
            up, down = out.get(slug, (0, 0))
            out[slug] = (up + (v["rating"] == 1), down + (v["rating"] == -1))
        return out

    async def satisfaction(self, assistant_id, start, end):
        from modules.conversations.contract import Satisfaction
        rows = [v for v in self._alive().values()
                if v["target"].kind == "assistant" and v["target"].id == assistant_id and start <= v["created_at"] < end]
        reasons: dict[str, int] = {}
        for v in rows:
            if v["rating"] == -1 and v["reason"]:
                reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
        pending = sum(1 for v in self._alive().values()
                      if v["target"].id == assistant_id and v["status"] == "pending")
        return Satisfaction(sum(v["rating"] == 1 for v in rows), sum(v["rating"] == -1 for v in rows), reasons,
                            pending)

    def _candidate(self, v):
        from modules.conversations.contract import Candidate
        return Candidate(v["id"], v["rating"], v["reason"], v["note"], v["question"] or "", v["answer"] or "",
                         v["sources"], v["status"], v["created_at"])

    async def candidates(self, assistant_id, limit):
        rows = [v for v in self._alive().values()
                if v["target"].kind == "assistant" and v["target"].id == assistant_id and v["status"] == "pending"]
        rows.sort(key=lambda v: v["created_at"], reverse=True)              # Postgres: rating, created_at DESC
        return [self._candidate(v) for v in sorted(rows, key=lambda v: v["rating"])][:limit]

    async def candidate(self, candidate_id, *, lock=False):
        for v in self._alive().values():
            if v["id"] == candidate_id and v["shared"]:
                return (v["target"].id if v["target"].kind == "assistant" else None), self._candidate(v)
        return None

    async def set_candidate_status(self, candidate_id, status):
        for v in self._alive().values():
            if v["id"] == candidate_id:
                v["status"] = status
