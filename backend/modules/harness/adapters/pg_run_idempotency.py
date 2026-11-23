"""RunIdempotency'nin uygulaması: platformun idempotency kaydı (ANAYASA §2 `idempotency_keys`, platform sözleşmesi),
her çağrı kendi kiracı oturumunda (RLS)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.contract import IdempotencyFor


class PgRunIdempotency:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], idempotency: IdempotencyFor) -> None:
        self._sessions, self._for = sessions, idempotency

    async def reserve(self, tenant_id: UUID, scope: str, key: str, request_hash: str) -> dict[str, Any] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await self._for(s, tenant_id).reserve(scope, key, request_hash)

    async def complete(self, tenant_id: UUID, scope: str, key: str, response: dict[str, Any]) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await self._for(s, tenant_id).complete(scope, key, response)

    async def release(self, tenant_id: UUID, scope: str, key: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await self._for(s, tenant_id).release(scope, key)
