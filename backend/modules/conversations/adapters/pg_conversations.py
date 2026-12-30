"""Konuşma geçmişi (göç 0022, ADR-032): RLS + açık tenant_id (ANAYASA §7.1) + her sorguda `user_id` (sahibi)."""
from __future__ import annotations

import json
import logging
from dataclasses import replace
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.json_values import is_array, is_object
from modules.conversations.contract import Conversation, StoredMessage, Target, TargetKind

_COLUMNS = "id, target_kind, assistant_id, collection_id, title, message_count, created_at, updated_at, project_id"
_TARGET_IDS = {"assistant": "assistant_id", "collection": "collection_id"}
log = logging.getLogger("hisar.chat")
SUMMARY_MAX_CHARS = 20000          # göç 0075 CHECK ile aynı


def _conversation(r: Row[Any]) -> Conversation:
    target_id: UUID | None = {"assistant": r.assistant_id, "collection": r.collection_id}.get(r.target_kind)
    return Conversation(r.id, Target(TargetKind(r.target_kind), target_id), r.title, r.message_count, r.created_at,
                        r.updated_at, project_id=r.project_id)


def _cards(value: Any) -> list[Any]:
    """JSONB dizisi (kaynaklar, dosya kartları): sürücüden liste gelir; metin gelirse çözülür."""
    return value if is_array(value) else json.loads(value or "[]")


class PgConversationRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]:
        """Tutarlılık göstergesi (HS): konuşmaların işaret ettiği (asistan, koleksiyon) kimlikleri."""
        rows = (await self._s.execute(text(
            "SELECT DISTINCT assistant_id, collection_id FROM conversations WHERE tenant_id = :t"),
            {"t": self._t})).all()
        return {r.assistant_id for r in rows if r.assistant_id}, {r.collection_id for r in rows if r.collection_id}

    async def list(self, user_id: UUID, target: Target | None, limit: int,
                   project_id: UUID | None = None) -> list[Conversation]:
        """`target` yoksa bütün konuşmalar (Sohbet ekranının geçmişi, ADR-037). Hedef adı servis doldurur (studio /
        knowledge verisi; tabloya JOIN yok, B1)."""
        where = ""
        params: dict[str, object] = {"t": self._t, "u": user_id, "n": limit}
        if target is not None:
            where = " AND c.target_kind = :k"
            params["k"] = target.kind
            if target.kind in _TARGET_IDS:
                where += f" AND c.{_TARGET_IDS[target.kind]} = :id"
                params["id"] = target.id
        if project_id is not None:
            where += " AND c.project_id = :p"
            params["p"] = project_id
        rows = await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversations c
             WHERE c.tenant_id = :t AND c.user_id = :u{where}
             ORDER BY c.updated_at DESC LIMIT :n"""), params)
        return [_conversation(r) for r in rows]

    async def get(self, user_id: UUID, conversation_id: UUID, *, lock: bool = False) -> Conversation | None:
        row = (await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversations WHERE tenant_id = :t AND user_id = :u AND id = :id
            {"FOR UPDATE" if lock else ""}"""), {"t": self._t, "u": user_id, "id": conversation_id})).first()
        return _conversation(row) if row else None

    async def messages(self, conversation_id: UUID, last: int | None = None) -> list[StoredMessage]:
        """Sahiplik çağıranda (get) doğrulanır; burada konuşmanın iletileri, eskiden yeniye."""
        rows = await self._s.execute(text("""
            SELECT seq, role, content, sources, created_at, action, files, step_count, steps_ms FROM (
              SELECT * FROM conversation_messages WHERE tenant_id = :t AND conversation_id = :c
               ORDER BY seq DESC LIMIT :n) m ORDER BY seq"""),
            {"t": self._t, "c": conversation_id, "n": last if last is not None else 1_000_000})
        return [StoredMessage(r.seq, r.role, r.content, _cards(r.sources), r.created_at,
                              r.action if is_object(r.action) or r.action is None else json.loads(r.action),
                              _cards(r.files), r.step_count, r.steps_ms)
                for r in rows]

    async def steps(self, conversation_id: UUID, seq: int) -> list[dict[str, Any]] | None:
        """Sahiplik çağıranda (get) doğrulanır."""
        row = (await self._s.execute(text("""
            SELECT steps FROM conversation_messages WHERE tenant_id = :t AND conversation_id = :c AND seq = :s"""),
            {"t": self._t, "c": conversation_id, "s": seq})).first()
        return _cards(row.steps) if row else None

    async def create(self, user_id: UUID, target: Target, title: str,
                     conversation_id: UUID | None = None, project_id: UUID | None = None) -> Conversation:
        row = (await self._s.execute(text(f"""
            INSERT INTO conversations (tenant_id, id, user_id, target_kind, assistant_id, collection_id, title,
                                       project_id)
            VALUES (:t, COALESCE(CAST(:id AS uuid), gen_random_uuid()), :u, :k, :a, :c, :title, :p)
            RETURNING {_COLUMNS}"""), {
            "t": self._t, "id": conversation_id, "u": user_id, "k": target.kind, "title": title, "p": project_id,
            "a": target.id if target.kind == TargetKind.ASSISTANT else None,
            "c": target.id if target.kind == TargetKind.COLLECTION else None})).one()
        return _conversation(row)

    async def append(self, conversation: Conversation, messages: list[StoredMessage]) -> None:
        """Konuşma satırı çağıranda kilitli (get(lock=True)); sıra numarası ileti sayısından."""
        for i, m in enumerate(messages):
            seq = conversation.message_count + i
            if m.steps is None or not await self._insert_with_steps(conversation.id, seq, m):
                await self._insert(conversation.id, seq, replace(m, steps=None, step_count=None, steps_ms=None))
        await self._s.execute(text("""
            UPDATE conversations SET message_count = message_count + :n, updated_at = now()
             WHERE tenant_id = :t AND id = :c"""), {"t": self._t, "c": conversation.id, "n": len(messages)})

    async def _insert_with_steps(self, conversation_id: UUID, seq: int, m: StoredMessage) -> bool:
        """Kendi kayıt noktasında (KAY K1): veritabanı adımları reddederse soru ve cevabın yazılması sürer."""
        try:
            async with self._s.begin_nested():
                await self._insert(conversation_id, seq, m)
        except (SQLAlchemyError, UnicodeError) as exc:
            # istisna metni loglanmaz: Postgres reddettiği jsonb'den parça gösterir (müşteri verisi)
            log.warning("conversation.steps_not_saved", extra={"error": type(exc).__name__})
            return False
        return True

    async def _insert(self, conversation_id: UUID, seq: int, m: StoredMessage) -> None:
        await self._s.execute(text("""
            INSERT INTO conversation_messages (tenant_id, conversation_id, seq, role, content, sources, action, files,
                                               steps, step_count, steps_ms)
            VALUES (:t, :c, :seq, :role, :content, CAST(:sources AS jsonb), CAST(:action AS jsonb),
                    CAST(:files AS jsonb), CAST(:steps AS jsonb), :step_count, :steps_ms)"""), {
            "t": self._t, "c": conversation_id, "seq": seq, "role": m.role, "content": m.content,
            "sources": json.dumps(m.sources, ensure_ascii=False),
            "action": json.dumps(m.action, ensure_ascii=False) if m.action else None,
            "files": json.dumps(m.files, ensure_ascii=False) if m.files else None,
            "steps": json.dumps(m.steps, ensure_ascii=False) if m.steps else None,
            "step_count": m.step_count, "steps_ms": m.steps_ms})

    async def summary(self, conversation_id: UUID) -> tuple[str, int] | None:
        """Sahiplik çağıranda (get) doğrulanır (göç 0075, AM2)."""
        row = (await self._s.execute(text("""
            SELECT summary, upto_seq FROM conversation_summaries WHERE tenant_id = :t AND conversation_id = :c"""),
            {"t": self._t, "c": conversation_id})).first()
        return (row.summary, row.upto_seq) if row else None

    async def set_summary(self, conversation_id: UUID, text_: str, upto_seq: int) -> None:
        await self._s.execute(text("""
            INSERT INTO conversation_summaries (tenant_id, conversation_id, summary, upto_seq)
            VALUES (:t, :c, :s, :u)
            ON CONFLICT (tenant_id, conversation_id) DO UPDATE
               SET summary = EXCLUDED.summary, upto_seq = EXCLUDED.upto_seq, updated_at = now()
             WHERE conversation_summaries.upto_seq <= EXCLUDED.upto_seq"""),
            {"t": self._t, "c": conversation_id, "s": text_[:SUMMARY_MAX_CHARS], "u": upto_seq})

    async def delete(self, user_id: UUID, conversation_id: UUID) -> bool:
        result = await affected(self._s, text(
            "DELETE FROM conversations WHERE tenant_id = :t AND user_id = :u AND id = :id"),
            {"t": self._t, "u": user_id, "id": conversation_id})
        return bool(result)

    async def delete_all(self, user_id: UUID) -> list[UUID]:
        gone = await self._s.execute(text(
            "DELETE FROM conversations WHERE tenant_id = :t AND user_id = :u RETURNING id"),
            {"t": self._t, "u": user_id})
        return list(gone.scalars())
