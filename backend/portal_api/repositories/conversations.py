"""Konuşma geçmişi (göç 0022, ADR-032): RLS + açık tenant_id (ANAYASA §7.1) + her sorguda `user_id` (sahibi)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.conversation import Conversation, StoredMessage, Target

_COLUMNS = "id, target_kind, assistant_id, collection_id, title, message_count, created_at, updated_at"
_TARGET_IDS = {"assistant": "assistant_id", "collection": "collection_id"}


def _conversation(r) -> Conversation:
    target_id = {"assistant": r.assistant_id, "collection": r.collection_id}.get(r.target_kind)
    return Conversation(r.id, Target(r.target_kind, target_id), r.title, r.message_count, r.created_at,
                        r.updated_at, getattr(r, "target_name", None))


class PgConversationRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]:
        """Tutarlılık göstergesi (HS): konuşmaların işaret ettiği (asistan, koleksiyon) kimlikleri."""
        rows = (await self._s.execute(text(
            "SELECT DISTINCT assistant_id, collection_id FROM conversations WHERE tenant_id = :t"),
            {"t": self._t})).all()
        return {r.assistant_id for r in rows if r.assistant_id}, {r.collection_id for r in rows if r.collection_id}

    async def list(self, user_id: UUID, target: Target | None, limit: int) -> list[Conversation]:
        """`target` yoksa bütün konuşmalar (Sohbet ekranının geçmişi, ADR-037); hedef adıyla."""
        where, params = "", {"t": self._t, "u": user_id, "n": limit}
        if target is not None:
            where = " AND c.target_kind = :k"
            params["k"] = target.kind
            if target.kind in _TARGET_IDS:
                where += f" AND c.{_TARGET_IDS[target.kind]} = :id"
                params["id"] = target.id
        columns = ", ".join(f"c.{c.strip()}" for c in _COLUMNS.split(","))
        rows = await self._s.execute(text(f"""
            SELECT {columns}, coalesce(a.name, col.name) AS target_name
              FROM conversations c
              LEFT JOIN assistants a ON a.tenant_id = c.tenant_id AND a.id = c.assistant_id
              LEFT JOIN collections col ON col.tenant_id = c.tenant_id AND col.id = c.collection_id
             WHERE c.tenant_id = :t AND c.user_id = :u{where}
             ORDER BY c.updated_at DESC LIMIT :n"""), params)
        return [_conversation(r) for r in rows]

    async def get(self, user_id: UUID, conversation_id: UUID, lock: bool = False) -> Conversation | None:
        row = (await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversations WHERE tenant_id = :t AND user_id = :u AND id = :id
            {"FOR UPDATE" if lock else ""}"""), {"t": self._t, "u": user_id, "id": conversation_id})).first()
        return _conversation(row) if row else None

    async def messages(self, conversation_id: UUID, last: int | None = None) -> list[StoredMessage]:
        """Sahiplik çağıranda (get) doğrulanır; burada konuşmanın iletileri, eskiden yeniye."""
        rows = await self._s.execute(text("""
            SELECT seq, role, content, sources, created_at, action, files FROM (
              SELECT * FROM conversation_messages WHERE tenant_id = :t AND conversation_id = :c
               ORDER BY seq DESC LIMIT :n) m ORDER BY seq"""),
            {"t": self._t, "c": conversation_id, "n": last if last is not None else 1_000_000})
        return [StoredMessage(r.seq, r.role, r.content,
                              r.sources if isinstance(r.sources, list) else json.loads(r.sources or "[]"),
                              r.created_at,
                              r.action if isinstance(r.action, dict) or r.action is None else json.loads(r.action),
                              r.files if isinstance(r.files, list) else json.loads(r.files or "[]"))
                for r in rows]

    async def create(self, user_id: UUID, target: Target, title: str,
                     conversation_id: UUID | None = None) -> Conversation:
        row = (await self._s.execute(text(f"""
            INSERT INTO conversations (tenant_id, id, user_id, target_kind, assistant_id, collection_id, title)
            VALUES (:t, COALESCE(CAST(:id AS uuid), gen_random_uuid()), :u, :k, :a, :c, :title)
            RETURNING {_COLUMNS}"""), {
            "t": self._t, "id": conversation_id, "u": user_id, "k": target.kind, "title": title,
            "a": target.id if target.kind == "assistant" else None,
            "c": target.id if target.kind == "collection" else None})).one()
        return _conversation(row)

    async def append(self, conversation: Conversation, messages: list[StoredMessage]) -> None:
        """Konuşma satırı çağıranda kilitli (get(lock=True)); sıra numarası ileti sayısından."""
        for i, m in enumerate(messages):
            await self._s.execute(text("""
                INSERT INTO conversation_messages (tenant_id, conversation_id, seq, role, content, sources, action,
                                                   files)
                VALUES (:t, :c, :seq, :role, :content, CAST(:sources AS jsonb), CAST(:action AS jsonb),
                        CAST(:files AS jsonb))"""), {
                "t": self._t, "c": conversation.id, "seq": conversation.message_count + i, "role": m.role,
                "content": m.content, "sources": json.dumps(m.sources, ensure_ascii=False),
                "action": json.dumps(m.action, ensure_ascii=False) if m.action else None,
                "files": json.dumps(m.files, ensure_ascii=False) if m.files else None})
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
