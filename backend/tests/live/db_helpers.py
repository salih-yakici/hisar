"""Canlı testlerin tohum ve temizliği (hisar_owner, kiracı bağlamında). Test akışının kendisi uygulama kullanıcısıyla
(kasanın geçici kullanıcısı, RLS'e tabi); bu yardımcı yalnızca kurulum ve silme içindir."""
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

