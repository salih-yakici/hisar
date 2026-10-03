"""ADR-016: izleme rolü istatistik okur, kiracı verisine erişemez (hisar DB'ye CONNECT yok)."""
import asyncpg
import pytest

from .conftest import PASSWORDS


def _dsn(pg, db: str) -> str:
    host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
    return f"postgresql://hisar_monitor:{PASSWORDS['monitor']}@{host}:{port}/{db}"


async def test_monitor_reads_statistics_on_postgres_db(migrated):
    conn = await asyncpg.connect(_dsn(migrated, "postgres"))
    try:
        assert await conn.fetchval("SELECT count(*) FROM pg_stat_activity") >= 1
        assert await conn.fetchval("SELECT pg_has_role('hisar_monitor', 'pg_monitor', 'member')")
    finally:
        await conn.close()


async def test_monitor_cannot_connect_to_tenant_database(migrated):
    with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
        await asyncpg.connect(_dsn(migrated, "hisar"))
