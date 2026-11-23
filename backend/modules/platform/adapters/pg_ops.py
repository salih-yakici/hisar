"""Operatör aracı için: kiracılar arası listeleme ve onay kilidi."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from hisar_core.errors import AppError
from modules.platform.contract import TenantStatus
from modules.platform.domain.billing import Billing

# Tüm onaylar için tek kilit (ADR-014 madde 7); sabit, rastgele seçilmiş anahtar
_PROVISIONING_LOCK = 7_212_100_001
# psycopg float'ı double precision gönderir; fonksiyon numeric bekler
_SET_BILLING = text("SELECT set_tenant_billing(:t, CAST(:f AS numeric), CAST(:b AS numeric), :a)")


class PgOpsDirectory:
    """tenant_directory'yi hisar_ro ile okur — uygulama rolüne listeleme verilmez."""

    def __init__(self, ro_engine: AsyncEngine) -> None:
        self._engine = ro_engine

    async def list(self, status: TenantStatus | None = None) -> list[dict[str, Any]]:
        sql = ("SELECT tenant_id, slug, status, created_at, name, requester_email_domain "
               "FROM tenant_directory")
        params: dict[str, str] = {}
        if status is not None:
            sql += " WHERE status = :s"
            params["s"] = status.value
        async with self._engine.connect() as conn:
            rows = await conn.execute(text(sql + " ORDER BY created_at"), params)
            return [dict(m) for m in rows.mappings()]


    async def stats(self) -> list[dict[str, Any]]:
        """Kurum başına sayılar (göç 0017): içerik yok, yalnızca sayı, son etkinlik ve LiteLLM takımı."""
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("SELECT * FROM tenant_ops_stats()"))
            return [dict(m) for m in rows.mappings()]


    async def set_billing(self, tenant_id: UUID, billing: Billing, actor: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(_SET_BILLING,
                               {"t": tenant_id, "f": billing.price_factor, "b": billing.monthly_budget, "a": actor})


    async def assistant_health(self, since: datetime) -> list[dict[str, Any]]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("SELECT * FROM assistant_ops_health(:s)"), {"s": since})
            return [dict(m) for m in rows.mappings()]


    async def sso_queue(self) -> list[dict[str, Any]]:
        """Onay bekleyen ve canlı SSO bağlantıları (göç 0025): sır ve grup eşlemesi dönmez."""
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("SELECT * FROM tenant_sso_queue()"))
            return [dict(m) for m in rows.mappings()]


class PgProvisioningLock:
    """Oturum düzeyi danışma kilidi; dış çağrılar sürerken de tutulur."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @asynccontextmanager
    async def __call__(self) -> AsyncGenerator[None]:
        async with self._engine.connect() as conn:
            got = (await conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": _PROVISIONING_LOCK})).scalar()
            if not got:
                raise AppError("provisioning_in_progress", 409, "Başka bir onay işlemi sürüyor")
            try:
                yield
            finally:
                await conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _PROVISIONING_LOCK})
