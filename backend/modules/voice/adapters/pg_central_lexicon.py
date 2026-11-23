"""Merkezi sözlüğün Postgres uygulaması (göç 0094, ADR-088 ek). Yazma `hisar_ops` bağlantısıyla (ops-api), her yazma
işlem kaydıyla tek transaction'da; okuma uygulama rolüyle (seslendirme) ve süreç önbelleğiyle. Kiracısız tablo:
kurum içeriği yok, RLS yok."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, async_sessionmaker

from hisar_core.errors import AppError, Shared
from modules.voice.contract import CentralEntry, CentralInput
from modules.voice.domain.lexicon import CENTRAL_TERM_EXISTS, CentralTerm

_COLS = "id, term, reading, case_sensitive, stem, domain, updated_by, updated_at"
_MISSING = "Sözlük kaydı bulunamadı"


def _row(r: Row[Any]) -> CentralEntry:
    return CentralEntry(r.id, r.term, r.reading, r.case_sensitive, r.stem, r.domain, r.updated_by, r.updated_at)


class PgCentralLexiconStore:
    def __init__(self, ops_engine: AsyncEngine) -> None:
        self._engine = ops_engine

    async def list(self) -> list[CentralEntry]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text(f"SELECT {_COLS} FROM voice_central_lexicon ORDER BY domain, lower(term)"))
            return [_row(r) for r in rows]

    async def add(self, entry: CentralInput, actor: str) -> CentralEntry:
        try:
            async with self._engine.begin() as conn:
                row = (await conn.execute(text(f"""
                    INSERT INTO voice_central_lexicon (term, reading, case_sensitive, stem, domain, created_by,
                                                       updated_by)
                    VALUES (:term, :r, :cs, :st, :d, :by, :by) RETURNING {_COLS}"""), _params(entry, actor))).one()
                await _event(conn, row.id, row.term, "added", actor)
        except IntegrityError:
            raise AppError(*CENTRAL_TERM_EXISTS) from None
        return _row(row)

    async def update(self, entry_id: UUID, entry: CentralInput, actor: str) -> CentralEntry:
        try:
            async with self._engine.begin() as conn:
                row = (await conn.execute(text(f"""
                    UPDATE voice_central_lexicon SET term = :term, reading = :r, case_sensitive = :cs, stem = :st,
                           domain = :d, updated_by = :by, updated_at = now()
                    WHERE id = :i RETURNING {_COLS}"""), {**_params(entry, actor), "i": entry_id})).one_or_none()
                if row is None:
                    raise AppError.shared(Shared.NOT_FOUND, _MISSING)
                await _event(conn, row.id, row.term, "updated", actor)
        except IntegrityError:
            raise AppError(*CENTRAL_TERM_EXISTS) from None
        return _row(row)

    async def delete(self, entry_id: UUID, actor: str) -> None:
        async with self._engine.begin() as conn:
            term = (await conn.execute(text("DELETE FROM voice_central_lexicon WHERE id = :i RETURNING term"),
                                       {"i": entry_id})).scalar_one_or_none()
            if term is None:
                raise AppError.shared(Shared.NOT_FOUND, _MISSING)
            await _event(conn, entry_id, term, "removed", actor)


def _params(entry: CentralInput, actor: str) -> dict[str, Any]:
    return {"term": entry.term, "r": entry.reading, "cs": entry.case_sensitive, "st": entry.stem, "d": entry.domain,
            "by": actor}


async def _event(conn: AsyncConnection, entry_id: UUID, term: str, action: str, actor: str) -> None:
    await conn.execute(text("""INSERT INTO voice_central_lexicon_events (entry_id, term, action, actor)
                               VALUES (:i, :t, :a, :by)"""), {"i": entry_id, "t": term, "a": action, "by": actor})


class PgCachedCentralLexicon:
    """Seslendirme her istekte veritabanına gitmesin: `ttl_s` saniyelik süreç önbelleği (değişiklik en geç bu kadar
    sonra her yerde geçerli)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], ttl_s: float = 60.0,
                 clock: Callable[[], float] | None = None) -> None:
        self._sessions, self._ttl, self._clock = sessions, ttl_s, clock or time.monotonic
        self._cache: tuple[float, list[CentralTerm]] | None = None

    async def terms(self) -> list[CentralTerm]:
        now = self._clock()
        if self._cache and now - self._cache[0] < self._ttl:
            return self._cache[1]
        async with self._sessions() as s:
            rows = await s.execute(text("SELECT term, reading, case_sensitive, stem FROM voice_central_lexicon"))
            terms = [CentralTerm(r.term, r.reading, r.case_sensitive, r.stem) for r in rows]
        self._cache = (now, terms)
        return terms
