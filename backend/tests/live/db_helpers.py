"""Canlı testler için operatör düzeyi DB kurulumu (hisar_owner, kiracı bağlamında)."""
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.db import make_engine, tenant_session


async def owner_exec(tenant_id: UUID, sql: str, params: dict | None = None):
    engine = make_engine(get_settings().migration_database_url)
    try:
        async with tenant_session(async_sessionmaker(engine), tenant_id) as s:
            result = await s.execute(text(sql), {"t": tenant_id, **(params or {})})
            return result.all() if result.returns_rows else None
    finally:
        await engine.dispose()


async def drop_tenant(tenant_id: UUID) -> None:
    """Kiracıyı ve (yalnızca owner'ın silebildiği) denetim kayıtlarını temizler."""
    await owner_exec(tenant_id, "DELETE FROM audit_log WHERE tenant_id = :t")
    await owner_exec(tenant_id, "DELETE FROM tenants WHERE id = :t")


def fresh_client_ip() -> tuple[str, int]:
    """Her test istemcisine ayrı IP: giriş/kayıt hız sınırı testler arasında birikmesin."""
    import secrets
    return (f"10.{secrets.randbelow(250)}.{secrets.randbelow(250)}.{secrets.randbelow(250) + 1}", 40000)
