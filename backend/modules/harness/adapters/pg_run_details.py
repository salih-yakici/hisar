"""`RunDetailStore`'un Postgres uygulaması (KAY, göç 0141 `run_details`): tenant_session (RLS) + açık tenant_id.

K9: koşu satırı kilitlenir, kimliği duruyor mu ve kişi hâlâ üye mi aynı işlemde bakılır. Kişi çıkarma işi de aynı satırı
günceller (`_forget_user_memory`): hangisi önce gelirse gelsin geride ayrıntı kalmaz.
Kurtarılan koşu ikinci kez yazarsa ilk kayıt korunur."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.domain.run_detail import RunDetailStoreError
from modules.platform.contract import Members

_PERSON = text("SELECT user_subject FROM runs WHERE tenant_id = :t AND id = :r FOR UPDATE")
_INSERT = text("INSERT INTO run_details (tenant_id, run_id, steps, truncated) "
               "VALUES (:t, :r, CAST(:steps AS jsonb), :truncated) ON CONFLICT (run_id) DO NOTHING")


class PgRunDetails:
    def __init__(self, sessions: async_sessionmaker[AsyncSession],
                 members: Callable[[AsyncSession, UUID], Members]) -> None:
        self._sessions, self._members = sessions, members

    async def save(self, tenant_id: UUID, run_id: UUID, steps: list[dict[str, Any]], *, truncated: bool) -> bool:
        try:
            return await self._save(tenant_id, run_id, steps, truncated=truncated)
        except SQLAlchemyError as exc:                 # istisna metni içerik taşır: yalnız türü
            reason = type(exc).__name__
        raise RunDetailStoreError(reason)

    async def _save(self, tenant_id: UUID, run_id: UUID, steps: list[dict[str, Any]], *, truncated: bool) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            person = (await s.execute(_PERSON, {"t": tenant_id, "r": run_id})).scalar_one_or_none()
            if person is None or await self._members(s, tenant_id).get_by_subject(person) is None:
                return False
            await s.execute(_INSERT, {"t": tenant_id, "r": run_id, "truncated": truncated,
                                      "steps": json.dumps(steps, ensure_ascii=False)})
        return True
