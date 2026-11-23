"""Sohbet ekleri (göç 0030, ADR-038): RLS + açık tenant_id (ANAYASA §7.1) + her sorguda `user_id` (yalnızca sahibi)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.conversations.contract import Attachment

_COLUMNS = ("id, filename, doc_type, chars, truncated, content, conversation_id, message_seq, created_at, raw_key, "
            "raw_expires_at")


def _row(r: Row[Any]) -> Attachment:
    return Attachment(r.id, r.filename, r.doc_type, r.chars, r.truncated, r.content, r.conversation_id,
                      r.message_seq, r.created_at, r.raw_key, r.raw_expires_at)


class PgAttachmentRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def create(self, user_id: UUID, filename: str, doc_type: str, content: str, *, truncated: bool) -> Attachment:
        row = (await self._s.execute(text(f"""
            INSERT INTO conversation_attachments (tenant_id, user_id, filename, doc_type, chars, truncated, content)
            VALUES (:t, :u, :f, :d, :c, :tr, :content) RETURNING {_COLUMNS}"""),
            {"t": self._t, "u": user_id, "f": filename, "d": doc_type, "c": len(content), "tr": truncated,
             "content": content})).one()
        return _row(row)

    async def set_raw(self, attachment_id: UUID, key: str, ttl_h: int) -> None:
        """Ham dosya saklandı (ADR-042): anahtar ve son kullanma zamanı."""
        await self._s.execute(text("""
            UPDATE conversation_attachments SET raw_key = :k, raw_expires_at = now() + make_interval(hours => :h)
             WHERE tenant_id = :t AND id = :id"""), {"t": self._t, "id": attachment_id, "k": key, "h": ttl_h})

    async def pending(self, user_id: UUID, ids: list[UUID]) -> list[Attachment]:
        """Kişinin henüz gönderilmemiş ekleri (verilen sırayla)."""
        if not ids:
            return []
        rows = await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversation_attachments
             WHERE tenant_id = :t AND user_id = :u AND conversation_id IS NULL AND id = ANY(:ids)"""),
            {"t": self._t, "u": user_id, "ids": ids})
        found = {r.id: _row(r) for r in rows}
        return [found[i] for i in ids if i in found]

    async def for_conversation(self, conversation_id: UUID) -> list[Attachment]:
        """Sahiplik çağıranda (konuşma `get`) doğrulanır."""
        rows = await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM conversation_attachments
             WHERE tenant_id = :t AND conversation_id = :c ORDER BY message_seq, created_at"""),
            {"t": self._t, "c": conversation_id})
        return [_row(r) for r in rows]

    async def link(self, ids: list[UUID], conversation_id: UUID, seq: int) -> None:
        await self._s.execute(text("""
            UPDATE conversation_attachments SET conversation_id = :c, message_seq = :seq
             WHERE tenant_id = :t AND id = ANY(:ids) AND conversation_id IS NULL"""),
            {"t": self._t, "c": conversation_id, "seq": seq, "ids": ids})

    async def delete_pending(self, user_id: UUID, attachment_id: UUID) -> str | bool:
        """Silindiyse True ya da ham dosyanın anahtarı (çağıran nesneyi de siler); yoksa False."""
        row = (await self._s.execute(text("""
            DELETE FROM conversation_attachments
             WHERE tenant_id = :t AND user_id = :u AND id = :id AND conversation_id IS NULL RETURNING raw_key"""),
            {"t": self._t, "u": user_id, "id": attachment_id})).first()
        if row is None:
            return False
        return row.raw_key or True
