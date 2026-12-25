"""ADR-051 gerçek SQL: portal REST bağlantısını yazar (işlemler, şifreli sır), köprü okur (sır çözülür, işlemler
sırasıyla); kiracı ayrımı; bağlantı silinince API tabloları gider. Sağlık sütunları (göç 0132): varsayılan ve CHECK'ler,
yazım `updated_at`'i değiştirmez."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.crypto import LocalCrypto
from hisar_core.db import tenant_session
from hisar_core.secretbox import SecretBox
from modules.connections.adapters.pg_api_connections import PgApiConnectionRepository
from modules.connections.adapters.pg_bridge_store import PgApiStore
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.contract import Health, HealthSource, HealthStatus
from modules.connections.domain.api_tools import manual_operation

BOX = SecretBox("k" * 40)
CRYPTO = LocalCrypto(BOX)          # servisler asenkron Crypto portunu alır (SG F1.7)
OPS = [manual_operation({"method": "get", "path": "/izin/{no}", "name": "izin_bakiyesi",
                         "description": "Personel numarasına göre kalan yıllık izin gününü getirir.",
                         "params": [{"name": "no", "in": "path"}, {"name": "yil", "in": "query", "type": "integer"}]}),
       manual_operation({"method": "post", "path": "/talepler", "name": "talep_olustur",
                         "description": "Personel adına izin talebi oluşturur; gün ve personel numarasıyla.",
                         "body": {"type": "object", "properties": {"gun": {"type": "integer"}}},
                         "body_required": True})]


async def test_portal_writes_bridge_reads_and_isolation(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        cid = await PgMcpRepository(s, acme).create("izin-api", "İzin API", None, "https://ik.acme.example.com/v1",
                                                    "on-prem", "hacme_izin_api", None, None, kind="api")
        repo = PgApiConnectionRepository(s, acme)
        await repo.create(cid, "api_key_header", "X-API-Key", BOX.seal("gizli", str(cid)), "manual", None, None, OPS)
        info = await repo.get(cid)
        assert info.has_secret and info.auth_name == "X-API-Key"
        assert [o.name for o in await repo.operations(cid)] == ["izin_bakiyesi", "talep_olustur"]
        assert (await PgMcpRepository(s, acme).get(cid)).kind == "api"
    store = PgApiStore(sessions, CRYPTO)
    target = await store.target(acme, cid)
    assert (target.base_url, target.auth, target.secret) == ("https://ik.acme.example.com/v1", "api_key_header",
                                                             "gizli")
    ops = await store.operations(acme, cid)
    assert ops == OPS                                                             # gidiş-dönüş aynı
    assert await store.target(globex, cid) is None and await store.operations(globex, cid) == []    # ANAYASA §7.1 + RLS
    async with tenant_session(sessions, acme) as s:
        await PgMcpRepository(s, acme).delete(cid)
        left = (await s.execute(text("SELECT count(*) FROM api_operations WHERE tenant_id = :t AND connection_id = :c"),
                                {"t": acme, "c": cid})).scalar_one()
        assert left == 0                                                          # CASCADE


async def test_health_columns_defaults_checks_and_updated_at(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        cid = await PgMcpRepository(s, acme).create("saglik-api", "Sağlık API", None, "https://ik.acme.example.com/v1",
                                                    "on-prem", "hacme_saglik_api", None, None, kind="api")
        await PgApiConnectionRepository(s, acme).create(cid, "none", None, None, "manual", None, None, OPS)
    fields = text("""SELECT c.updated_at, a.updated_at AS api_updated_at, c.health, o.health AS op_health, a.retired_names
                       FROM mcp_connections c JOIN api_connections a ON a.connection_id = c.id
                       JOIN api_operations o ON o.connection_id = c.id
                      WHERE c.tenant_id = :t AND c.id = :c AND o.name = 'izin_bakiyesi'""")
    try:
        async with tenant_session(sessions, acme) as s:
            before = (await s.execute(fields, {"t": acme, "c": cid})).one()
        assert (before.health, before.op_health, before.retired_names) == ("unknown", "unknown", [])
        async with tenant_session(sessions, acme) as s:
            health = Health(HealthStatus.UNREACHABLE, "timeout", 10_000, source=HealthSource.CHECK)
            await PgMcpRepository(s, acme).set_health(cid, health)
            assert await PgApiConnectionRepository(s, acme).record_health(cid, OPS[0], health, every_s=0)
        async with tenant_session(sessions, acme) as s:
            after = (await s.execute(fields, {"t": acme, "c": cid})).one()
        assert (after.health, after.op_health) == ("unreachable", "unreachable")
        assert (after.updated_at, after.api_updated_at) == (before.updated_at, before.api_updated_at)
        for table, column, value in (("mcp_connections", "health", "iyi"), ("api_operations", "health", "iyi"),
                                     ("mcp_connections", "health_reason", "Ham hata: 10.0.0.1"),   # kod dışı metin
                                     ("api_operations", "health_source", "manual")):
            with pytest.raises(IntegrityError):
                async with tenant_session(sessions, acme) as s:
                    await s.execute(text(f"UPDATE {table} SET {column} = :v WHERE tenant_id = :t"),
                                    {"v": value, "t": acme})
    finally:
        async with tenant_session(sessions, acme) as s:
            await PgMcpRepository(s, acme).delete(cid)
