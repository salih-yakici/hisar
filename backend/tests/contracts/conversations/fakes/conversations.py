"""conversations sözleşme sahtesi: `FakeConversations` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4


class FakeConversations:
    """Konuşma geçmişi (ADR-032): gerçek depo gibi kurum + kullanıcı süzgeçli."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self, user_id):
        return [e for e in self._w.conversations.values() if e["tenant"] == self._t and e["user"] == user_id]

    async def target_ids(self):
        """Tutarlılık göstergesi (HS): konuşmaların işaret ettiği (asistan, koleksiyon) kimlikleri."""
        targets = [e["conv"].target for e in self._w.conversations.values() if e["tenant"] == self._t]
        return ({t.id for t in targets if t.kind == "assistant"}, {t.id for t in targets if t.kind == "collection"})

    async def list(self, user_id, target, limit, project_id=None):
        rows = [e["conv"] for e in self._mine(user_id) if (target is None or e["conv"].target == target)
                and (project_id is None or e.get("project") == project_id)]
        return sorted(rows, key=lambda c: c.updated_at, reverse=True)[:limit]

    async def get(self, user_id, conversation_id, lock=False):
        e = self._w.conversations.get(conversation_id)
        return e["conv"] if e and e["tenant"] == self._t and e["user"] == user_id else None

    async def messages(self, conversation_id, last=None):
        e = self._w.conversations.get(conversation_id)
        msgs = [replace(m, steps=None) for m in e["messages"]] if e and e["tenant"] == self._t else []
        if last is None:
            return list(msgs)
        return list(msgs[-last:]) if last > 0 else []                       # Postgres: LIMIT :last

    async def steps(self, conversation_id, seq):
        e = self._w.conversations.get(conversation_id)
        found = [m for m in e["messages"] if m.seq == seq] if e and e["tenant"] == self._t else []
        return found[0].steps or [] if found else None

    async def create(self, user_id, target, title, conversation_id=None, project_id=None):

        from modules.conversations.contract import Conversation
        now = datetime.now(UTC)
        conv = Conversation(conversation_id or uuid4(), target, title, 0, now, now, project_id=project_id)
        self._w.conversations[conv.id] = {"tenant": self._t, "user": user_id, "conv": conv, "messages": [],
                                          "project": project_id}
        return conv

    async def summary(self, conversation_id):
        e = self._w.conversations.get(conversation_id)
        return e.get("summary") if e and e["tenant"] == self._t else None

    async def set_summary(self, conversation_id, text, upto_seq):
        e = self._w.conversations[conversation_id]
        if e.get("summary") is None or e["summary"][1] <= upto_seq:
            from modules.conversations.adapters.pg_conversations import SUMMARY_MAX_CHARS
            e["summary"] = (text[:SUMMARY_MAX_CHARS], upto_seq)

    async def append(self, conversation, messages):
        e = self._w.conversations[conversation.id]
        base, at = e["conv"].message_count, datetime.now(UTC)
        e["messages"] += [replace(m, seq=base + i, created_at=at, files=m.files or []) for i, m in enumerate(messages)]
        e["conv"] = replace(e["conv"], message_count=base + len(messages), updated_at=at)

    async def delete(self, user_id, conversation_id):
        if await self.get(user_id, conversation_id) is None:
            return False
        del self._w.conversations[conversation_id]
        return True

    async def delete_all(self, user_id):
        mine = [e["conv"].id for e in self._mine(user_id)]
        for cid in mine:
            del self._w.conversations[cid]
        return mine
