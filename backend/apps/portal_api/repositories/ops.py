"""Operatör aracı için: kiracılar arası listeleme ve onay kilidi."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.portal_api.domain.billing import Billing
from apps.portal_api.domain.tenant import TenantStatus
from hisar_core.errors import AppError

# Tüm onaylar için tek kilit (ADR-014 madde 7); sabit, rastgele seçilmiş anahtar
_PROVISIONING_LOCK = 7_212_100_001
# psycopg float'ı double precision gönderir; fonksiyon numeric bekler
_SET_BILLING = text("SELECT set_tenant_billing(:t, CAST(:f AS numeric), CAST(:b AS numeric), :a)")


class PgOpsDirectory:
    """tenant_directory'yi hisar_ro ile okur — uygulama rolüne listeleme verilmez."""

    def __init__(self, ro_engine: AsyncEngine) -> None:
        self._engine = ro_engine

    async def list(self, status: TenantStatus | None = None) -> list[dict]:
        sql = ("SELECT tenant_id, slug, status, idp_org_id, created_at, name, requester_email_domain "
               "FROM tenant_directory")
        params = {}
        if status is not None:
            sql += " WHERE status = :s"
            params["s"] = status.value
        async with self._engine.connect() as conn:
            rows = await conn.execute(text(sql + " ORDER BY created_at"), params)
            return [dict(r._mapping) for r in rows]


    async def stats(self) -> list[dict]:
        """Kurum başına sayılar (göç 0017): içerik yok, yalnızca sayı, son etkinlik ve LiteLLM takımı."""
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("SELECT * FROM tenant_ops_stats()"))
            return [dict(r._mapping) for r in rows]


    async def set_billing(self, tenant_id, billing: Billing, actor: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(_SET_BILLING,
                               {"t": tenant_id, "f": billing.price_factor, "b": billing.monthly_budget, "a": actor})


    async def assistant_health(self, since) -> list[dict]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("SELECT * FROM assistant_ops_health(:s)"), {"s": since})
            return [dict(r._mapping) for r in rows]


    async def sso_queue(self) -> list[dict]:
        """Onay bekleyen ve canlı SSO bağlantıları (göç 0025): sır ve grup eşlemesi dönmez."""
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("SELECT * FROM tenant_sso_queue()"))
            return [dict(r._mapping) for r in rows]


class PgOpsMcpQueue:
    """mcp_review_queue (göç 0014): operatörün kiracılar arası onay kuyruğu, hisar_ops ile salt okunur."""

    def __init__(self, ro_engine: AsyncEngine) -> None:
        self._engine = ro_engine

    async def pending(self) -> list[dict]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("""
                SELECT q.connection_id, q.tenant_id, d.slug AS tenant_slug, q.name, q.url, q.catalog_slug,
                       q.hosting, q.created_at
                  FROM mcp_review_queue q JOIN tenant_directory d ON d.tenant_id = q.tenant_id
                 WHERE q.status = 'pending' ORDER BY q.created_at"""))
            return [dict(r._mapping) for r in rows]

    async def tenant_of(self, connection_id) -> object | None:
        async with self._engine.connect() as conn:
            return (await conn.execute(text("SELECT tenant_id FROM mcp_review_queue WHERE connection_id = :i"),
                                       {"i": connection_id})).scalar_one_or_none()


class PgProvisioningLock:
    """Oturum düzeyi danışma kilidi; dış çağrılar sürerken de tutulur."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[None]:
        async with self._engine.connect() as conn:
            got = (await conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": _PROVISIONING_LOCK})).scalar()
            if not got:
                raise AppError("provisioning_in_progress", 409, "Başka bir onay işlemi sürüyor")
            try:
                yield
            finally:
                await conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _PROVISIONING_LOCK})
