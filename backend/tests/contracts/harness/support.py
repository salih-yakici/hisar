"""harness sözleşme testlerinin ortak yardımcıları: tablolara iki tarafta aynı yoldan erişim ve Postgres tohumu."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from sqlalchemy import text

from hisar_core.db import tenant_session
from modules.harness.adapters.pg_tables import PgHarnessTables


@asynccontextmanager
async def tables(side, tenant: UUID) -> AsyncIterator[Any]:
    """Postgres: fabrika (`PgHarnessTables`) açık bir kiracı oturumunda; sahte: kapsamın aynı alanları."""
    if side.fake:
        async with side.scope(tenant) as uow:
            yield SimpleNamespace(runs=uow.runs, generated_files=uow.generated_files, webhooks=uow.webhooks,
                                  memory=uow.memory, tasks=uow.tasks, workload=uow.workload, actions=uow.actions)
        return
    async with tenant_session(side.sessions, tenant) as s:
        yield PgHarnessTables(s, tenant)


async def sql(side, tenant: UUID, statement: str, **params) -> list:
    """Yalnızca Postgres tarafı: kiracı oturumunda tohum / temizlik (kendi işleminde, kalıcı); dönen satırlar."""
    async with tenant_session(side.sessions, tenant) as s:
        result = await s.execute(text(statement), {"t": tenant, **params})
        return list(result) if result.returns_rows else []
