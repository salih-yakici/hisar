"""ADR-016: izleme rolü istatistik okur, kiracı verisine erişemez (hisar DB'ye CONNECT yok)."""
import psycopg
import pytest

from tests.fixtures.db import PASSWORDS


def _dsn(pg, db: str) -> str:
    host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
    return f"postgresql://hisar_monitor:{PASSWORDS['monitor']}@{host}:{port}/{db}"


async def test_monitor_reads_statistics_on_postgres_db(migrated):
    async with await psycopg.AsyncConnection.connect(_dsn(migrated, "postgres")) as conn:
        assert (await (await conn.execute("SELECT count(*) FROM pg_stat_activity")).fetchone())[0] >= 1
        assert (await (await conn.execute("SELECT pg_has_role('hisar_monitor', 'pg_monitor', 'member')")).fetchone())[0]


async def test_monitor_cannot_connect_to_tenant_database(migrated):
    with pytest.raises(psycopg.OperationalError, match="CONNECT privilege"):
        await psycopg.AsyncConnection.connect(_dsn(migrated, "hisar"))
