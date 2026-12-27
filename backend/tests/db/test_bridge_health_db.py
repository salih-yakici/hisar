"""ARC adım 4, köprünün deposu gerçek süreç kullanıcısıyla (`hisar_svc_api_bridge`, `infra/openbao/db-roles.toml`):
sağlık yazımı çalışır, başka kurumda 0 satır (G-T13); eski denetim düzenlenen ucun `unknown` değerini ezmez (G-T14);
bağlantı, açık liste ve uç tek sorguda okunur (G-P1)."""
import secrets

import psycopg
import pytest
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.crypto import LocalCrypto
from hisar_core.db import make_engine, tenant_session
from hisar_core.secretbox import SecretBox
from modules.connections.adapters.pg_api_connections import PgApiConnectionRepository
from modules.connections.adapters.pg_bridge_store import PgApiStore
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.contract import ConnectionStatus, Health, HealthSource, HealthStatus, ProvisionStatus
from modules.connections.domain.api_tools import manual_operation
from scripts.db_roles import load_processes, render_sql, service_role
from tests.fixtures.db import _url
from tests.test_modules import table_owners

BRIDGE = service_role("api-bridge")
DESC = "Personel numarasına göre kalan yıllık izin gününü getirir."
READ, WRITE = (manual_operation({"method": m, "path": f"/{n}", "name": n, "description": DESC})
               for m, n in (("get", "oku"), ("post", "yaz")))
OK = Health(HealthStatus.OK, None, 12, source=HealthSource.CHECK)


@pytest.fixture(scope="module")
def bridge_url(migrated):
    password = secrets.token_urlsafe(12)
    with psycopg.connect(_url(migrated, "hisar").replace("+psycopg", ""), autocommit=True) as conn:
        conn.execute(render_sql(table_owners(), load_processes()))
        conn.execute(f"ALTER ROLE {BRIDGE} WITH PASSWORD '{password}'")
    return make_url(_url(migrated, "hisar")).set(username=BRIDGE, password=password).render_as_string(
        hide_password=False)


@pytest.fixture
async def store(bridge_url):
    engine = make_engine(bridge_url)
    yield PgApiStore(async_sessionmaker(engine, expire_on_commit=False), LocalCrypto(SecretBox("k" * 40)))
    await engine.dispose()


@pytest.fixture
async def connection(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        cid = await PgMcpRepository(s, acme).create("kopru-saglik", "Köprü", None, "https://ik.acme.example.com/v1",
                                                    "on-prem", "hacme_kopru_saglik", None, None, kind="api")
        await PgApiConnectionRepository(s, acme).create(cid, "none", None, None, "manual", None, None, [READ, WRITE])
    yield sessions, acme, tenants["globex"]["tenant"], cid
    async with tenant_session(sessions, acme) as s:
        await PgMcpRepository(s, acme).delete(cid)


async def test_health_write_as_the_service_role(store, connection):
    sessions, acme, globex, cid = connection
    assert await store.record_health(globex, cid, READ, OK, every_s=0) is False
    assert await store.record_health(acme, cid, READ, OK, every_s=0) is True
    async with tenant_session(sessions, acme) as s:
        repo = PgApiConnectionRepository(s, acme)
        assert (await repo.operations_health(cid))["oku"].status == "ok"
        edited = manual_operation({"method": "get", "path": "/oku2", "name": "oku", "description": DESC})
        await repo.replace_operation(cid, "oku", edited, keep_health=False)
    assert await store.record_health(acme, cid, READ, OK, every_s=0) is False          # eski tanımın sonucu
    async with tenant_session(sessions, acme) as s:
        assert (await PgApiConnectionRepository(s, acme).operations_health(cid))["oku"] == Health()


async def test_call_reads_connection_list_and_operation_together(store, connection):
    sessions, acme, globex, cid = connection

    async def seen(name):
        found = await store.call(acme, cid, name)
        return found.target.active, found.opened
    assert await seen("oku") == (False, False)
    async with tenant_session(sessions, acme) as s:
        mcp = PgMcpRepository(s, acme)
        await mcp.set_provision_status(cid, ProvisionStatus.READY)
        await mcp.set_status(cid, ConnectionStatus.APPROVED, None)
        await mcp.set_tools(cid, ("oku", "yaz"), ())                  # yazan uç okuma listesinde: açık sayılmaz
    assert (await seen("oku"), await seen("yaz")) == ((True, True), (True, False))
    async with tenant_session(sessions, acme) as s:
        await PgMcpRepository(s, acme).set_tools(cid, (), ("oku", "yaz"))
    assert (await seen("oku"), await seen("yaz")) == ((True, False), (True, True))
    assert (await store.call(acme, cid, "yaz")).operation == WRITE
    assert await store.call(acme, cid, "yok") is None and await store.call(globex, cid, "oku") is None
