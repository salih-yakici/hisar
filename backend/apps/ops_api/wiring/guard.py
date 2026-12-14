"""Koruma modeli seçiminin ve durumunun bağlaması (KS adım 10, 11): `guard_model_changes` ops-api'nin `hisar_ops`
bağlantısıyla (okur ve ekler; modül rolüne INSERT verilmez, security notu), katalog süreç başına bir kez; durum
guard-service'ten B3 HTTP."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from apps.ops_api.config import get_ops_settings
from apps.shared.wiring.catalog import get_model_catalog
from modules.guard.adapters.http_status import HttpGuardStatus
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.adapters.pg_settings import PgModelChanges
from modules.guard.contract import GuardStatus
from modules.guard.ports import GuardModelChanges
from modules.guard.services.model import ChangesScope, GuardModelService
from modules.inference.contract import ModelCatalog


def changes_scope(ops_engine: AsyncEngine) -> ChangesScope:
    sessions = async_sessionmaker(ops_engine, expire_on_commit=False)

    @asynccontextmanager
    async def scope() -> AsyncGenerator[GuardModelChanges]:
        session: AsyncSession
        async with sessions() as session, session.begin():
            yield PgModelChanges(session)
    return scope


def get_guard_model(request: Request, catalog: ModelCatalog = Depends(get_model_catalog)) -> GuardModelService:
    return GuardModelService(changes_scope(request.app.state.ops_engine), catalog)


def get_guard_status(request: Request) -> GuardStatus:
    """Servis ve yargıç sağlığı (K3 uyarısı): guard-service `GET /internal/status`, ops-api'nin kendi belirteciyle
    (`GUARD_TOKEN_OPS`); ulaşılamazsa `UNREACHABLE`."""
    s = get_ops_settings()
    return HttpGuardStatus(HttpGuardTransport(request.app.state.http, s.guard_service_url,
                                              s.guard_service_token or "", timeout_s=s.guard_timeout_s))
