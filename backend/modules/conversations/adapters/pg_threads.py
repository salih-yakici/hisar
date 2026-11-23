"""conversations `Threads` sözleşmesinin Postgres uygulaması (göç 0050): RLS + açık tenant_id (ANAYASA §7.1) + her
sorguda sahip (`owner_key_ref`). Portal konuşmaları (kullanıcılı) bu sorgulara hiç girmez."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session
from hisar_core.errors import AppError
from hisar_core.jobs import Events
from hisar_core.json_values import is_object
from modules.conversations.contract import Thread, ThreadDeleted, clean_metadata

_COLUMNS = "id, metadata, assistant_id, message_count, created_at, updated_at"
_SORT_COLUMNS = {"created_at": "created_at", "updated_at": "updated_at"}
_OWNED = "tenant_id = :t AND owner_key_ref = :o"
_TITLE = "API"                          # başlık portal listesinde kullanılır; API thread'i orada görünmez


def _metadata(value: Any) -> dict[str, Any]:
    """JSONB sürücüden sözlük gelir; metin gelirse çözülür."""
    return value if is_object(value) else json.loads(value or "{}")


def _thread(r: Row[Any]) -> Thread:
    return Thread(r.id, _metadata(r.metadata), r.assistant_id, r.message_count, r.created_at, r.updated_at)


class PgThreads:
    def __init__(self, sessions: async_sessionmaker[AsyncSession],
                 events: Callable[[AsyncSession], Events] | None = None) -> None:
        # events: oturuma bağlı olay yayımcısı (silme olayı veriyle aynı transaction'da; H20 adım 8c)
        self._sessions, self._events = sessions, events

    async def create(self, tenant_id: UUID, owner: str, metadata: dict[str, Any],
                     thread_id: UUID | None = None) -> Thread:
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

    def _filter(self, metadata: dict[str, Any] | None, ids: tuple[UUID, ...] | None, exclude: tuple[UUID, ...]) -> str:
        where = _OWNED
        if metadata:
            where += " AND metadata @> CAST(:m AS jsonb)"
        if ids is not None:
            where += " AND id = ANY(CAST(:ids AS uuid[]))"
        if exclude:
            where += " AND id <> ALL(CAST(:ex AS uuid[]))"
        return where

    @staticmethod
    def _params(tenant_id: UUID, owner: str, metadata: dict[str, Any] | None, ids: tuple[UUID, ...] | None,
                exclude: tuple[UUID, ...]) -> dict[str, Any]:
        return {"t": tenant_id, "o": owner, "m": json.dumps(metadata or {}, ensure_ascii=False),
                "ids": [str(i) for i in ids or ()], "ex": [str(i) for i in exclude]}

    async def search(self, tenant_id: UUID, owner: str, *, metadata: dict[str, Any] | None = None,
                     ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = (), sort: str = "updated_at",
                     descending: bool = True, limit: int = 10, offset: int = 0) -> list[Thread]:
        column, direction = _SORT_COLUMNS[sort], "DESC" if descending else "ASC"
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"""
                SELECT {_COLUMNS} FROM conversations WHERE {self._filter(metadata, ids, exclude)}
                 ORDER BY {column} {direction}, id LIMIT :n OFFSET :off"""),
                self._params(tenant_id, owner, metadata, ids, exclude) | {"n": limit, "off": offset})
            return [_thread(r) for r in rows]

    async def count(self, tenant_id: UUID, owner: str, metadata: dict[str, Any] | None = None, *,
                    ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = ()) -> int:
        query = text(f"SELECT count(*) FROM conversations WHERE {self._filter(metadata, ids, exclude)}")
        async with tenant_session(self._sessions, tenant_id) as s:
            return int((await s.execute(query, self._params(tenant_id, owner, metadata, ids, exclude))).scalar_one())

    async def update_metadata(self, tenant_id: UUID, owner: str, thread_id: UUID,
                              metadata: dict[str, Any]) -> Thread | None:
        patch = clean_metadata(metadata)
        async with tenant_session(self._sessions, tenant_id) as s:
            current = (await s.execute(text(f"SELECT metadata FROM conversations WHERE {_OWNED} AND id = :id "
                                            "FOR UPDATE"), {"t": tenant_id, "o": owner, "id": thread_id})).first()
            if current is None:
                return None
            merged = clean_metadata(_metadata(current.metadata) | patch)          # birleşik hâl de sınırda kalmalı
            row = (await s.execute(text(f"""
                UPDATE conversations SET metadata = CAST(:m AS jsonb), updated_at = now()
                 WHERE {_OWNED} AND id = :id RETURNING {_COLUMNS}"""), {
                "t": tenant_id, "o": owner, "id": thread_id, "m": json.dumps(merged, ensure_ascii=False)})).first()
        return _thread(row) if row else None

    async def delete(self, tenant_id: UUID, owner: str, thread_id: UUID) -> bool:
        if self._events is None:
            raise RuntimeError("thread silme olayı bağlanmadı (PgThreads events)")
        async with tenant_session(self._sessions, tenant_id) as s:
            result = await affected(s, text(f"DELETE FROM conversations WHERE {_OWNED} AND id = :id"),
                                     {"t": tenant_id, "o": owner, "id": thread_id})
            if result:
                await self._events(s).publish(ThreadDeleted(tenant_id, thread_id))
        return bool(result)

    async def touch(self, tenant_id: UUID, owner: str, thread_id: UUID) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text(f"UPDATE conversations SET updated_at = now() WHERE {_OWNED} AND id = :id"),
                            {"t": tenant_id, "o": owner, "id": thread_id})
