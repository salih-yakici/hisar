"""Kurum sözlüğünün Postgres uygulaması (göç 0085; SES S3): RLS + açık tenant_id (ANAYASA §7.1); değişiklik denetim
kaydıyla aynı transaction'da (platform `AuditLogFor`). Denetimde yalnızca tür ve kimlik; yazılış / okunuş içerik
sayılmaz ama kurumun ürün adı olabilir — denetim ayrıntısına yazılmaz."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.platform.contract import AuditLogFor
from modules.voice.contract import LexiconEntry, LexiconInput, LexiconKind

_COLS = "id, kind, term, reading, case_sensitive, note, created_by, updated_at"
_EXISTS = ("lexicon_entry_exists", 409, "Bu yazılış sözlükte zaten var")


def _row(r: Row[Any]) -> LexiconEntry:
    return LexiconEntry(r.id, LexiconKind(r.kind), r.term, r.reading, r.case_sensitive, r.note, r.created_by,
                        r.updated_at)


class PgLexiconStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    async def list(self, tenant_id: UUID, kind: str | None = None) -> list[LexiconEntry]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"""
                SELECT {_COLS} FROM voice_lexicon_entries
                WHERE tenant_id = :t AND (CAST(:k AS text) IS NULL OR kind = :k) ORDER BY kind, lower(term)"""),
                {"t": tenant_id, "k": kind})
            return [_row(r) for r in rows]

    async def count(self, tenant_id: UUID) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return (await s.execute(text("SELECT count(*) FROM voice_lexicon_entries WHERE tenant_id = :t"),
                                    {"t": tenant_id})).scalar_one()

    async def add(self, tenant_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                row = (await s.execute(text(f"""
                    INSERT INTO voice_lexicon_entries (tenant_id, kind, term, reading, case_sensitive, note, created_by)
                    VALUES (:t, :k, :term, :r, :cs, :n, :by) RETURNING {_COLS}"""),
                    {"t": tenant_id, "k": entry.kind, "term": entry.term, "r": entry.reading,
                     "cs": entry.case_sensitive, "n": entry.note, "by": actor})).one()
                await self._audit(s, tenant_id).append("voice.lexicon_added", resource=str(row.id), actor_type="user",
                                                       detail={"by": actor, "kind": entry.kind})
        except IntegrityError:
            raise AppError(*_EXISTS) from None
        return _row(row)

    async def update(self, tenant_id: UUID, entry_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                row = (await s.execute(text(f"""
                    UPDATE voice_lexicon_entries SET term = :term, reading = :r, case_sensitive = :cs, note = :n,
                           updated_at = now()
                    WHERE tenant_id = :t AND id = :i AND kind = :k RETURNING {_COLS}"""),
                    {"t": tenant_id, "i": entry_id, "k": entry.kind, "term": entry.term, "r": entry.reading,
                     "cs": entry.case_sensitive, "n": entry.note})).one_or_none()
                if row is None:
                    raise AppError("not_found", 404, "Sözlük kaydı bulunamadı")
                await self._audit(s, tenant_id).append("voice.lexicon_updated", resource=str(entry_id),
                                                       actor_type="user", detail={"by": actor, "kind": entry.kind})
        except IntegrityError:
            raise AppError(*_EXISTS) from None
        return _row(row)

    async def delete(self, tenant_id: UUID, entry_id: UUID, actor: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            kind = (await s.execute(text("""
                DELETE FROM voice_lexicon_entries WHERE tenant_id = :t AND id = :i RETURNING kind"""),
                {"t": tenant_id, "i": entry_id})).scalar_one_or_none()
            if kind is None:
                raise AppError("not_found", 404, "Sözlük kaydı bulunamadı")
            await self._audit(s, tenant_id).append("voice.lexicon_removed", resource=str(entry_id),
                                                   actor_type="user", detail={"by": actor, "kind": kind})


class PgCachedLexicon:
    """Seslendirme ve yazıya dökme her istekte veritabanına gitmesin: kurum başına `ttl_s` saniyelik süreç önbelleği
    (değişiklik en geç bu kadar sonra her yerde geçerli). Yalnızca okuma."""

    def __init__(self, store: PgLexiconStore, ttl_s: float = 60.0,
                 clock: Callable[[], float] | None = None) -> None:
        import time
        self._store, self._ttl, self._clock = store, ttl_s, clock or time.monotonic
        self._cache: dict[UUID, tuple[float, list[LexiconEntry]]] = {}

    async def entries(self, tenant_id: UUID) -> list[LexiconEntry]:
        now = self._clock()
        hit = self._cache.get(tenant_id)
        if hit and now - hit[0] < self._ttl:
            return hit[1]
        entries = await self._store.list(tenant_id)
        self._cache[tenant_id] = (now, entries)
        return entries
