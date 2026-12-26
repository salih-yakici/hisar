"""Koşunun teslim edilmiş dosyaları (göç 0038, 0039; CY): kurtarılan koşu kayıttan okur. Başka koşu, başka kurum ve
süresi dolan dosya görünmez."""
from uuid import uuid4

from sqlalchemy.ext.asyncio import async_sessionmaker

from modules.harness.adapters.s3_file_store import S3FileStore
from modules.platform.adapters.pg_audit import PgAuditLog


class Bucket:
    async def put(self, key, data, content_type):
        pass


async def test_run_files_are_read_by_run_and_tenant(app_engine, tenants):
    acme, globex, run = tenants["acme"]["tenant"], tenants["globex"]["tenant"], uuid4()
    store = S3FileStore(Bucket(), async_sessionmaker(app_engine, expire_on_commit=False), PgAuditLog)

    async def save(tenant, name, days=1, run_id=run):
        return await store.save_generated(tenant, "u-ayse", "veri", name, b"x", "text/csv", days, run_id=run_id)
    saved = [await save(acme, "a.csv"), await save(acme, "b.csv")]
    await save(acme, "eski.csv", days=-1)
    await save(acme, "baska-kosu.csv", run_id=uuid4())
    await save(acme, "kosusuz.csv", run_id=None)
    other = await save(globex, "globex.csv")
    assert await store.run_files(acme, run) == saved
    assert await store.run_files(globex, run) == [other]
