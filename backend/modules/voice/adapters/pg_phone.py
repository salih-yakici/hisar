"""Telefon numarası eşlemesinin Postgres uygulaması (göç 0119, TEL, ADR-106): `tenant_directory` deseni.

- `PgPhoneNumberStore` (`hisar_ops`, ops-api): tabloyu yalnızca okur; yazma `voice_phone_assign` /
  `voice_phone_disable` fonksiyonlarıyla. Asistan denetimi, numara, işlem kaydı ve kurumun denetim kaydı fonksiyonun
  tek işleminde; hata veren adımda hiçbiri yazılmaz.
- `PgPhoneDirectory` (uygulama rolü): tabloyu göremez; yalnızca `voice_phone_route` ve
  `voice_phone_assistant_refs` (kurum bağlamından) çağırır.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, TextClause, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError, Shared
from modules.voice.contract import PhoneNumber, PhoneRoute
from modules.voice.domain.phone import PHONE_NUMBER_TAKEN, is_number

_COLS = "id, number, tenant_id, assistant_id, enabled, created_by, created_at, updated_at"
NOT_FOUND_STATE = "P0002"              # asistan o kurumda yok ya da numara yok (göç 0119)
TAKEN_STATE = "VP409"                  # numara başka kurumda (kapalı da olsa)


def _row(r: Row[Any]) -> PhoneNumber:
    return PhoneNumber(r.id, r.number, r.tenant_id, r.assistant_id, r.enabled, r.created_by, r.created_at,
                       r.updated_at)


def _mapped(e: DBAPIError, missing: str) -> AppError | None:
    state = getattr(e.orig, "sqlstate", None)
    if state == NOT_FOUND_STATE:
        return AppError.shared(Shared.NOT_FOUND, missing)
    if state == TAKEN_STATE:
        return AppError(*PHONE_NUMBER_TAKEN)
    return None


class PgPhoneNumberStore:
    def __init__(self, ops_engine: AsyncEngine) -> None:
        self._engine = ops_engine

    async def assign(self, actor: str, number: str, tenant_id: UUID, assistant_id: UUID) -> PhoneNumber:
        return await self._write(text("SELECT voice_phone_assign(:n, :t, :a, :by)"),
                                 {"n": number, "t": tenant_id, "a": assistant_id, "by": actor},
                                 "Asistan bu kurumda bulunamadı")

    async def disable(self, actor: str, number: str) -> PhoneNumber:
        return await self._write(text("SELECT voice_phone_disable(:n, :by)"), {"n": number, "by": actor},
                                 "Numara bulunamadı")

    async def list(self, tenant_id: UUID | None = None) -> list[PhoneNumber]:
        where = "WHERE tenant_id = :t" if tenant_id is not None else ""
        async with self._engine.connect() as conn:
            rows = await conn.execute(text(f"SELECT {_COLS} FROM voice_phone_numbers {where} ORDER BY number"),
                                      {"t": tenant_id})
            return [_row(r) for r in rows]

    async def _write(self, call: TextClause, params: dict[str, Any], missing: str) -> PhoneNumber:
        async with self._engine.begin() as conn:
            try:
                number_id: UUID = (await conn.execute(call, params)).scalar_one()
            except DBAPIError as e:
                mapped = _mapped(e, missing)
                if mapped is None:
                    raise
                raise mapped from None
            return await _get(conn, number_id)


async def _get(conn: AsyncConnection, number_id: UUID) -> PhoneNumber:
    return _row((await conn.execute(text(f"SELECT {_COLS} FROM voice_phone_numbers WHERE id = :i"),
                                    {"i": number_id})).one())


class PgPhoneDirectory:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def resolve(self, number: str) -> PhoneRoute | None:
        if not is_number(number):
            return None
        async with self._sessions() as s:
            row = (await s.execute(text("SELECT number_id, tenant_id, assistant_id FROM voice_phone_route(:n)"),
                                   {"n": number})).one_or_none()
        return PhoneRoute(row.number_id, row.tenant_id, row.assistant_id) if row is not None else None

    async def assistant_refs(self, tenant_id: UUID) -> set[UUID]:
        async with tenant_session(self._sessions, tenant_id) as s:
            return set((await s.execute(text("SELECT voice_phone_assistant_refs()"))).scalars())
