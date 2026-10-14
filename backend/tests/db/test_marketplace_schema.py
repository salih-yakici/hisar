"""Ajan pazaryeri şeması (göç 0058, MP adım 1): katalog yalnızca operatörce yazılır, uygulama rolü okur; kişisel
hata ayıklama rolü mühürlü içeriği ve kurulumun yapılandırma değerlerini göremez; kurulumlar kiracıya ayrılır
(RLS + FORCE); paket sürümü ve içerik özeti tekildir."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session


async def _package(ops_engine, digest: str = "a" * 64) -> tuple[uuid.UUID, int]:
    """hisar_ops: yayıncı + paket + sürüm (operatörün yayımı, `make package-publish` MP adım 2)."""
    tag = uuid.uuid4().hex[:8]
    async with ops_engine.begin() as conn:
        pub = (await conn.execute(text("INSERT INTO publishers (slug, name, kind) VALUES (:s, 'Hisar', 'hisar') "
                                       "RETURNING id"), {"s": f"hisar-{tag}"})).scalar_one()
        pkg = (await conn.execute(text("""INSERT INTO agent_packages (publisher_id, slug, kind)
                                          VALUES (:p, :s, 'sealed') RETURNING id"""),
                                  {"p": pub, "s": f"ornek-{tag}"})).scalar_one()
        await conn.execute(text("""INSERT INTO package_versions (package_id, version, name, description,
                                       sealed_content, content_digest, published_by)
                                   VALUES (:p, 1, 'Örnek', 'Örnek ajan', 'v1.mühürlü', :d, 'ops:test')"""),
                           {"p": pkg, "d": digest})
    return pkg, 1


async def test_ops_publishes_and_app_only_reads_catalog(ops_engine, app_engine):
    pkg, version = await _package(ops_engine)
    async with app_engine.connect() as conn:
        row = (await conn.execute(text("SELECT name, visibility FROM package_versions v JOIN agent_packages p "
                                       "ON p.id = v.package_id WHERE p.id = :p"), {"p": pkg})).one()
    assert tuple(row) == ("Örnek", "internal")                       # görünürlük varsayılanı: yalnızca platform
    for sql in ("INSERT INTO publishers (slug, name, kind) VALUES ('saldiri', 'x', 'partner')",
                "UPDATE agent_packages SET visibility = 'public'", "DELETE FROM package_versions"):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with app_engine.begin() as conn:
                await conn.execute(text(sql))
    with pytest.raises(IntegrityError):                              # aynı içerik ikinci kez yayımlanmaz
        async with ops_engine.begin() as conn:
            await conn.execute(text("""INSERT INTO package_versions (package_id, version, name, description,
                                           sealed_content, content_digest, published_by)
                                       VALUES (:p, 2, 'Örnek', 'Örnek ajan', 'v1.x', :d, 'ops:test')"""),
                               {"p": pkg, "d": "a" * 64})


async def test_debug_role_cannot_read_sealed_content_or_config(ro_engine):
    for sql in ("SELECT sealed_content FROM package_versions", "SELECT config FROM installations"):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with ro_engine.connect() as conn:
                await conn.execute(text(sql))
    async with ro_engine.connect() as conn:                          # kart ve kurulum özeti okunur
        await conn.execute(text("SELECT name, content_digest FROM package_versions LIMIT 1"))
        await conn.execute(text("SELECT slug, status FROM installations LIMIT 1"))


async def test_installations_are_tenant_isolated(app_engine, ops_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    pkg, version = await _package(ops_engine, "b" * 64)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("""INSERT INTO installations (tenant_id, slug, package_id, version, config, installed_by)
                                VALUES (:t, 'ornek', :p, :v, '{"site": "acme.test"}', 'u-1')"""),
                        {"t": acme, "p": pkg, "v": version})
    async with tenant_session(sessions, globex) as s:
        assert (await s.execute(text("SELECT count(*) FROM installations WHERE package_id = :p"),
                                {"p": pkg})).scalar() == 0
        with pytest.raises(DBAPIError):                              # başka kiracı adına yazılamaz
            await s.execute(text("""INSERT INTO installations (tenant_id, slug, package_id, version, installed_by)
                                    VALUES (:t, 'sizdir', :p, :v, 'u-2')"""), {"t": acme, "p": pkg, "v": version})
    with pytest.raises(IntegrityError):                              # kurumda kısa ad tekil (agent:<kısa ad>)
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("""INSERT INTO installations (tenant_id, slug, package_id, version, installed_by)
                                    VALUES (:t, 'ornek', :p, :v, 'u-1')"""), {"t": acme, "p": pkg, "v": version})
    async with tenant_session(sessions, acme) as s:                  # kendi deneme satırını temizle
        await s.execute(text("DELETE FROM installations WHERE tenant_id = :t AND package_id = :p"),
                        {"t": acme, "p": pkg})
