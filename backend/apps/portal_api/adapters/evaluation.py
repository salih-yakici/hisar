"""evaluation'ın portal-api'deki kiracı işlemi (H19, ADR-058): portalın kiracı işlemi → `EvalUnit`. Asistanın varlığı ve
sürümleri studio'nun `AssistantFacts` uygulamasıyla (bağlamada verilir) aynı işlemde okunur. Bileşim (M6)."""
from __future__ import annotations

from collections.abc import AsyncGenerator, Callable, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any
from uuid import UUID

from apps.portal_api.wiring.transaction import PgTenantScope, PgTenantUnitOfWork
from hisar_core.limits import Limit
from modules.evaluation.contract import AssistantFacts


class _Unit:
    def __init__(self, uow: PgTenantUnitOfWork, facts: Callable[[Any], AssistantFacts]) -> None:
        self.evals, self.audit, self.jobs = uow.evals, uow.audit, uow.jobs
        self.assistants = facts(uow.assistants)
        self._uow = uow

    async def limits(self) -> Mapping[Limit, int]:
        return await self._uow.effective_limits()


def eval_scope(scope: PgTenantScope, facts: Callable[[Any], AssistantFacts]
               ) -> Callable[[UUID], AbstractAsyncContextManager[_Unit]]:
    """`facts`: studio deposu → `AssistantFacts` (studio'nun uygulaması, bağlamadan)."""
    @asynccontextmanager
    async def unit(tenant_id: UUID) -> AsyncGenerator[_Unit]:
        async with scope(tenant_id) as uow:
            yield _Unit(uow, facts)
    return unit
