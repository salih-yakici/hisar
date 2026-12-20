"""GR K9: `PgTenantPresence` gerçek Postgres'te, ingest-worker'ın süreç kullanıcısıyla (`hisar_svc_ingest_worker`,
`infra/openbao/db-roles.toml`). Resim süpürücüsü "kurum kaydı hâlâ var mı" kararını buna dayandırır: kayıt varsa
durumu ne olursa olsun (onay bekliyor, kuruluyor, açık, askıda, reddedildi) True; kayıt yoksa False."""
import secrets
import uuid

import psycopg
import pytest
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.shared.wiring.tenants import PgTenantPresence
from hisar_core.db import make_engine, tenant_session
from modules.platform.contract import TenantStatus
from scripts.db_roles import load_processes, render_sql, service_role
from tests.fixtures.db import _url
from tests.test_modules import table_owners

WORKER = service_role("ingest-worker")


@pytest.fixture(scope="module")
def worker_url(migrated):
    """Süreç rolleri db-roles.toml'dan kurulur; parola koşu başına üretilir (kasanın döndürdüğü yerine)."""
    password = secrets.token_urlsafe(12)
    with psycopg.connect(_url(migrated, "hisar").replace("+psycopg", ""), autocommit=True) as conn:
        conn.execute(render_sql(table_owners(), load_processes()))
        conn.execute(f"ALTER ROLE {WORKER} WITH PASSWORD '{password}'")
    url = make_url(_url(migrated, "hisar")).set(username=WORKER, password=password)
    return url.render_as_string(hide_password=False)


@pytest.fixture
async def worker_engine(worker_url):
    engine = make_engine(worker_url)
    yield engine
    await engine.dispose()


@pytest.fixture
def presence(worker_engine):
    return PgTenantPresence(async_sessionmaker(worker_engine, expire_on_commit=False))


@pytest.fixture
async def by_status(owner_engine):
    """Her durumdan bir kurum; sahip rolü durum korumasından muaf olduğundan doğrudan o durumda açılır."""
    sessions = async_sessionmaker(owner_engine)
    made: dict[TenantStatus, uuid.UUID] = {}
    for status in TenantStatus:
        tid = uuid.uuid4()
        async with tenant_session(sessions, tid) as s:
            await s.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:id, :n, :n, :st)"),
                            {"id": tid, "n": f"varlik-{status.value.replace('_', '-')}-{tid.hex[:6]}",
                             "st": status.value})
        made[status] = tid
    return made


async def test_existing_tenant_is_present_in_every_status(presence, by_status):
    assert set(by_status) == set(TenantStatus)
    for status, tid in by_status.items():
        assert await presence.exists(tid) is True, status


async def test_missing_tenant_is_absent(presence):
    assert await presence.exists(uuid.uuid4()) is False


async def test_presence_sets_its_own_tenant_context(presence, worker_engine, by_status):
    """Süreç kullanıcısı RLS'e tabi: bağlamsız okumada satır görünmez; yine de kurum, kendi bağlamı kurulduğu için
    var sayılır (bağlam yokluğu yanlış False'a dönmez)."""
    async with worker_engine.connect() as conn:
        assert (await conn.execute(text("SELECT current_user"))).scalar_one() == WORKER
        assert (await conn.execute(text("SELECT count(*) FROM tenants"))).scalar_one() == 0
    assert await presence.exists(by_status[TenantStatus.SUSPENDED]) is True
