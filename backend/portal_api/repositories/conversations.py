"""Konuşma geçmişi (göç 0022, ADR-032): RLS + açık tenant_id (kural 1) + her sorguda `user_id` (yalnızca sahibi)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.conversation import Conversation, StoredMessage, Target

_COLUMNS = "id, target_kind, assistant_id, collection_id, title, message_count, created_at, updated_at"


def _conversation(r) -> Conversation:
    target = Target(r.target_kind, r.assistant_id if r.target_kind == "assistant" else r.collection_id)
    return Conversation(r.id, target, r.title, r.message_count, r.created_at, r.updated_at)


class PgConversationRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self, user_id: UUID, target: Target, limit: int) -> list[Conversation]:
        column = "assistant_id" if target.kind == "assistant" else "collection_id"
        rows = await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversations
             WHERE tenant_id = :t AND user_id = :u AND target_kind = :k AND {column} = :id
             ORDER BY updated_at DESC LIMIT :n"""),
            {"t": self._t, "u": user_id, "k": target.kind, "id": target.id, "n": limit})
        return [_conversation(r) for r in rows]

    async def get(self, user_id: UUID, conversation_id: UUID, lock: bool = False) -> Conversation | None:
        row = (await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversations WHERE tenant_id = :t AND user_id = :u AND id = :id
            {"FOR UPDATE" if lock else ""}"""), {"t": self._t, "u": user_id, "id": conversation_id})).first()
        return _conversation(row) if row else None

    async def messages(self, conversation_id: UUID, last: int | None = None) -> list[StoredMessage]:
        """Sahiplik çağıranda (get) doğrulanır; burada konuşmanın iletileri, eskiden yeniye."""
        rows = await self._s.execute(text("""
            SELECT seq, role, content, sources, created_at FROM (
              SELECT * FROM conversation_messages WHERE tenant_id = :t AND conversation_id = :c
               ORDER BY seq DESC LIMIT :n) m ORDER BY seq"""),
            {"t": self._t, "c": conversation_id, "n": last if last is not None else 1_000_000})
        return [StoredMessage(r.seq, r.role, r.content,
                              r.sources if isinstance(r.sources, list) else json.loads(r.sources or "[]"),
                              r.created_at) for r in rows]

    async def create(self, user_id: UUID, target: Target, title: str) -> Conversation:
        row = (await self._s.execute(text(f"""
            INSERT INTO conversations (tenant_id, user_id, target_kind, assistant_id, collection_id, title)
            VALUES (:t, :u, :k, :a, :c, :title) RETURNING {_COLUMNS}"""), {
            "t": self._t, "u": user_id, "k": target.kind, "title": title,
            "a": target.id if target.kind == "assistant" else None,
            "c": target.id if target.kind == "collection" else None})).one()
        return _conversation(row)

    async def append(self, conversation: Conversation, messages: list[StoredMessage]) -> None:
        """Konuşma satırı çağıranda kilitli (get(lock=True)); sıra numarası ileti sayısından."""
        for i, m in enumerate(messages):
            await self._s.execute(text("""
                INSERT INTO conversation_messages (tenant_id, conversation_id, seq, role, content, sources)
                VALUES (:t, :c, :seq, :role, :content, CAST(:sources AS jsonb))"""), {
                "t": self._t, "c": conversation.id, "seq": conversation.message_count + i, "role": m.role,
                "content": m.content, "sources": json.dumps(m.sources, ensure_ascii=False)})
        await self._s.execute(text("""
            UPDATE conversations SET message_count = message_count + :n, updated_at = now()
             WHERE tenant_id = :t AND id = :c"""), {"t": self._t, "c": conversation.id, "n": len(messages)})

    async def delete(self, user_id: UUID, conversation_id: UUID) -> bool:
        result = await self._s.execute(text(
            "DELETE FROM conversations WHERE tenant_id = :t AND user_id = :u AND id = :id"),
            {"t": self._t, "u": user_id, "id": conversation_id})
        return bool(result.rowcount)

    async def delete_all(self, user_id: UUID) -> int:
        result = await self._s.execute(text("DELETE FROM conversations WHERE tenant_id = :t AND user_id = :u"),
                                       {"t": self._t, "u": user_id})
        return result.rowcount or 0
