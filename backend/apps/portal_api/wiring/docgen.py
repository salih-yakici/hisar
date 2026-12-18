"""Sunum şablonlarının bağlaması (SM): docgen'in kiracı işlemi — şablon tablosu, denetim kaydı ve idempotency
(platform sözleşmesi), kısıtlar — tek `tenant_session` içinde. Bileşimin ortak `PgTenantScope`'una katılmaz: docgen
tablosuna yalnızca portal-api'nin şablon uçları dokunur (security koşul 6; ops-api ve öbür süreçler `docgen` rolü
almaz). Uçlar ve docgen-service istemcisi adım 6–7'de buraya bağlanır."""
from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore
from modules.docgen.adapters.pg_templates import PgTemplateRepository
from modules.docgen.ports import DocgenScope
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency


class PgDocgenUnit:
    def __init__(self, session: AsyncSession, tenant_id: UUID, defaults: Mapping[Limit, int]) -> None:
        self.presentation_templates = PgTemplateRepository(session, tenant_id)
        self.audit = PgAuditLog(session, tenant_id)
        self.idempotency = PgIdempotency(session, tenant_id)
        self._limits, self._tenant_id = LimitsService(defaults, PgLimitStore(session)), tenant_id

    async def effective_limits(self) -> Mapping[Limit, int]:
        return await self._limits.effective(self._tenant_id)


def docgen_scope(sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int]) -> DocgenScope:
    @asynccontextmanager
    async def scope(tenant_id: UUID) -> AsyncGenerator[PgDocgenUnit]:
        async with tenant_session(sessions, tenant_id) as s:
            yield PgDocgenUnit(s, tenant_id, defaults)
    return scope
