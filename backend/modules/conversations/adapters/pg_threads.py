"""conversations `Threads` sözleşmesinin Postgres uygulaması (göç 0050): RLS + açık tenant_id (ANAYASA §7.1) + her
sorguda sahip (`owner_key_ref`). Portal konuşmaları (kullanıcılı) bu sorgulara hiç girmez."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.conversations.contract import Thread, ThreadMessage, clean_metadata

_COLUMNS = "id, metadata, assistant_id, message_count, created_at, updated_at"
_SORT_COLUMNS = {"created_at": "created_at", "updated_at": "updated_at"}
_OWNED = "tenant_id = :t AND owner_key_ref = :o"
_TITLE = "API"                          # başlık portal listesinde kullanılır; API thread'i orada görünmez


def _thread(r) -> Thread:
    meta = r.metadata if isinstance(r.metadata, dict) else json.loads(r.metadata or "{}")
    return Thread(r.id, meta, r.assistant_id, r.message_count, r.created_at, r.updated_at)


class PgThreads:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def create(self, tenant_id: UUID, owner: str, metadata: dict, thread_id: UUID | None = None) -> Thread:
        meta = clean_metadata(metadata)
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                row = (await s.execute(text(f"""
                    INSERT INTO conversations (tenant_id, id, owner_key_ref, target_kind, title, metadata)
                    VALUES (:t, COALESCE(CAST(:id AS uuid), gen_random_uuid()), :o, 'none', :title,
                            CAST(:m AS jsonb))
                    RETURNING {_COLUMNS}"""), {"t": tenant_id, "id": thread_id, "o": owner, "title": _TITLE,
                                               "m": json.dumps(meta, ensure_ascii=False)})).one()
        except IntegrityError:
            raise AppError("thread_exists", 409, "Bu kimlikle bir thread var") from None
        return _thread(row)

    async def get(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"SELECT {_COLUMNS} FROM conversations WHERE {_OWNED} AND id = :id"),
                                   {"t": tenant_id, "o": owner, "id": thread_id})).first()
        return _thread(row) if row else None

    def _filter(self, metadata: dict | None, ids: tuple[UUID, ...] | None) -> str:
        where = _OWNED
        if metadata:
            where += " AND metadata @> CAST(:m AS jsonb)"
        if ids is not None:
            where += " AND id = ANY(CAST(:ids AS uuid[]))"
        return where

    async def search(self, tenant_id: UUID, owner: str, *, metadata: dict | None = None,
                     ids: tuple[UUID, ...] | None = None, sort: str = "updated_at", descending: bool = True,
                     limit: int = 10, offset: int = 0) -> list[Thread]:
        column, direction = _SORT_COLUMNS[sort], "DESC" if descending else "ASC"
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"""
                SELECT {_COLUMNS} FROM conversations WHERE {self._filter(metadata, ids)}
                 ORDER BY {column} {direction}, id LIMIT :n OFFSET :off"""), {
                "t": tenant_id, "o": owner, "m": json.dumps(metadata or {}, ensure_ascii=False),
                "ids": [str(i) for i in ids or ()], "n": limit, "off": offset})
            return [_thread(r) for r in rows]

    async def count(self, tenant_id: UUID, owner: str, metadata: dict | None = None) -> int:
        query = text(f"SELECT count(*) FROM conversations WHERE {self._filter(metadata, None)}")
        async with tenant_session(self._sessions, tenant_id) as s:
            return int((await s.execute(query, {"t": tenant_id, "o": owner,
                                                "m": json.dumps(metadata or {}, ensure_ascii=False)})).scalar_one())

    async def update_metadata(self, tenant_id: UUID, owner: str, thread_id: UUID, metadata: dict) -> Thread | None:
        patch = clean_metadata(metadata)
        async with tenant_session(self._sessions, tenant_id) as s:
            current = (await s.execute(text(f"SELECT metadata FROM conversations WHERE {_OWNED} AND id = :id "
                                            "FOR UPDATE"), {"t": tenant_id, "o": owner, "id": thread_id})).first()
            if current is None:
                return None
            old = current.metadata if isinstance(current.metadata, dict) else json.loads(current.metadata or "{}")
            merged = clean_metadata(old | patch)                           # birleşik hâl de sınırda kalmalı
            row = (await s.execute(text(f"""
                UPDATE conversations SET metadata = CAST(:m AS jsonb), updated_at = now()
                 WHERE {_OWNED} AND id = :id RETURNING {_COLUMNS}"""), {
                "t": tenant_id, "o": owner, "id": thread_id, "m": json.dumps(merged, ensure_ascii=False)})).first()
        return _thread(row) if row else None

    async def delete(self, tenant_id: UUID, owner: str, thread_id: UUID) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            result = await s.execute(text(f"DELETE FROM conversations WHERE {_OWNED} AND id = :id"),
                                     {"t": tenant_id, "o": owner, "id": thread_id})
        return bool(result.rowcount)

    async def messages(self, tenant_id: UUID, owner: str, thread_id: UUID) -> list[ThreadMessage] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            owned = (await s.execute(text(f"SELECT 1 FROM conversations WHERE {_OWNED} AND id = :id"),
                                     {"t": tenant_id, "o": owner, "id": thread_id})).first()
            if owned is None:
                return None
            rows = await s.execute(text("""
                SELECT seq, role, content, created_at FROM conversation_messages
                 WHERE tenant_id = :t AND conversation_id = :c ORDER BY seq"""), {"t": tenant_id, "c": thread_id})
            return [ThreadMessage(r.seq, r.role, r.content, r.created_at) for r in rows]
