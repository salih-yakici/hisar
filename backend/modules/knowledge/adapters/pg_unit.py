"""knowledge'ın kendi kiracı işlemi (`KnowledgeScope`; M2 adım 6): genel RAG API'si rag-service'te portalın UoW'sini
kullanmaz. Tablolar + iş kuyruğu (DBOS, verisiyle aynı transaction) + denetim / idempotency (platform sözleşmeleri) +
kısıtlar. Olay aboneleri yok: API'de koleksiyon silme yok (silme olayının tüketicileri portal sürecinde)."""
from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from uuid import UUID

from dbos import DBOSClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.jobs import JobEvents
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.platform.contract import AuditLogFor, IdempotencyFor


class PgKnowledgeUnit:
    def __init__(self, session: AsyncSession, tenant_id: UUID, defaults: Mapping[Limit, int], jobs: DBOSClient,
                 audit: AuditLogFor, idempotency: IdempotencyFor) -> None:
        tables = PgKnowledgeTables(session, tenant_id)
        self.collections, self.documents = tables.collections, tables.documents
        self.jobs = DbosJobs(session, jobs)
        self.events = JobEvents(self.jobs, ())
        self.audit = audit(session, tenant_id)
        self.idempotency = idempotency(session, tenant_id)
        self._limits, self._tenant_id = LimitsService(defaults, PgLimitStore(session)), tenant_id

    async def effective_limits(self) -> Mapping[Limit, int]:
        return await self._limits.effective(self._tenant_id)


class PgKnowledgeScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int], jobs: DBOSClient,
                 *, audit: AuditLogFor, idempotency: IdempotencyFor) -> None:
        self._sessions, self._defaults, self._jobs = sessions, defaults, jobs
        self._audit, self._idempotency = audit, idempotency

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncIterator[PgKnowledgeUnit]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgKnowledgeUnit(s, tenant_id, self._defaults, self._jobs, self._audit, self._idempotency)
