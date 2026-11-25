import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from hisar_core.config import get_settings
from hisar_core.log import configure_logging

config = context.config
# Göçlerin kendi kayıtları (ör. 0111 sayıları) servislerle aynı JSON biçiminde stdout'a (§4.3); alembic.ini'deki
# [loggers] bölümü kullanılmaz (fileConfig çağrılmıyor)
configure_logging("migrations")


def _url() -> str:
    # Testler -x url=... ile geçirebilir; yoksa .env'deki owner bağlantısı.
    url = context.get_x_argument(as_dictionary=True).get("url") or get_settings().migration_database_url
    if not url:
        raise SystemExit("MIGRATION_DATABASE_URL tanımlı değil (infra/.env)")
    return url


def _run(connection) -> None:
    context.configure(connection=connection, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async() -> None:
    engine = create_async_engine(_url())
    async with engine.connect() as conn:
        await conn.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline göç desteklenmiyor; RLS doğrulaması canlı DB ister.")
asyncio.run(_run_async())
