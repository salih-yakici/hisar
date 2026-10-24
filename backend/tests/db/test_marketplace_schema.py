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


async def test_catalog_writer_publishes_versions_and_audience(ops_engine, app_engine, tenants):
    """MP adım 2, gerçek SQL: operatör yazar (yayıncı, paket, sürüm, kitle tek transaction'da), kurum yalnızca kendi
    kitle satırını görür; mühürlü içerik yalnızca gizli anahtarla açılır."""
    import json
    from dataclasses import replace

    from hisar_core.sealedbox import SealedBox, SealedBoxOpener, public_key_of
    from modules.marketplace.adapters.pg_catalog_writer import PgCatalogWriter
    from modules.marketplace.services.publishing import PackagePublisher
    from tests.modules.marketplace.test_packages import META, _build
    acme, globex = tenants["acme"], tenants["globex"]
    slug = f"deneme-{uuid.uuid4().hex[:8]}"
    async with ops_engine.connect() as conn:
        acme_slug = (await conn.execute(text("SELECT slug FROM tenant_directory WHERE tenant_id = :t"),
                                        {"t": acme["tenant"]})).scalar_one()
    src = replace(_build(META | {"visibility": "private", "audience": [acme_slug]}), slug=slug)
    secret = "q" * 40
    async def tenant_ids(slugs):
        return {acme_slug: acme["tenant"]} if acme_slug in slugs else {}
    publisher = PackagePublisher(PgCatalogWriter(ops_engine), SealedBox(public_key_of(secret)), tenant_ids)
    assert (await publisher.publish(src, "ops:test")).status == "published"
    assert (await publisher.publish(src, "ops:test")).status == "unchanged"
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    for tenant, seen in ((acme["tenant"], 1), (globex["tenant"], 0)):
        async with tenant_session(sessions, tenant) as s:
            assert (await s.execute(text("""SELECT count(*) FROM package_audience a JOIN agent_packages p
                                            ON p.id = a.package_id WHERE p.slug = :s"""), {"s": slug})).scalar() == seen
    async with app_engine.connect() as conn:
        sealed, schema = (await conn.execute(text("""SELECT v.sealed_content, v.config_schema FROM package_versions v
                          JOIN agent_packages p ON p.id = v.package_id WHERE p.slug = :s"""), {"s": slug})).one()
    assert json.loads(SealedBoxOpener(secret).open(sealed, f"{slug}:1"))["definition"]["mcp"] == ["jira"]
    assert schema["fields"][0] == {"key": "jira", "type": "connection", "label": "Jira", "required": False}
    await publisher.publish(replace(src, visibility="internal", audience=()), "ops:test")      # kitle daraldı
    async with tenant_session(sessions, acme["tenant"]) as s:
        assert (await s.execute(text("""SELECT count(*) FROM package_audience a JOIN agent_packages p
                                        ON p.id = a.package_id WHERE p.slug = :s"""), {"s": slug})).scalar() == 0


class _Published:
    def __init__(self):
        self.events = []

    async def publish(self, event):
        self.events.append(event)


async def test_marketplace_store_audience_and_installations(ops_engine, app_engine, tenants):
    """MP adım 3, gerçek SQL: kitle bilgisi kuruma göre (RLS), mühürlü içerik okunmaz; kurulum ekle / değiştir / sil,
    aynı kısa ad `installation_exists`, kurulum başka kuruma görünmez."""
    from hisar_core.errors import AppError
    from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    pkg, version = await _package(ops_engine, "c" * 64)
    async with ops_engine.begin() as conn:
        slug = (await conn.execute(text("SELECT slug FROM agent_packages WHERE id = :p"), {"p": pkg})).scalar_one()
        await conn.execute(text("INSERT INTO package_audience (package_id, tenant_id) VALUES (:p, :t)"),
                           {"p": pkg, "t": acme})
    published = _Published()
    store = PgMarketplaceStore(async_sessionmaker(app_engine, expire_on_commit=False), lambda session: published)
    for tenant, seen in ((acme, True), (globex, False)):
        row = await store.package(tenant, slug)
        assert (row.visibility, row.in_audience, row.card.version) == ("internal", seen, version)
        assert slug in [r.card.slug for r in await store.packages(tenant)]
    assert "mühürlü" not in repr(row)                                # kart + şema; mühürlü içerik seçilmez
    assert (await store.version_schema(slug, version)).fields == ()
    made = await store.add_installation(acme, pkg, version, "ornek-db", {"ton": "resmi"}, "u-1")
    assert (made.package, made.config, made.status) == (slug, {"ton": "resmi"}, "active")
    with pytest.raises(AppError) as e:
        await store.add_installation(acme, pkg, version, "ornek-db", {}, "u-1")
    assert e.value.code == "installation_exists"
    changed = await store.update_installation(acme, "ornek-db", config={"ton": "samimi"}, status="needs_config")
    assert (changed.config, changed.status, changed.version) == ({"ton": "samimi"}, "needs_config", version)
    assert await store.installation(globex, "ornek-db") is None and await store.count_installations(acme) >= 1
    assert not await store.remove_installation(globex, "ornek-db")   # başka kurum silemez
    assert published.events == []
    assert await store.remove_installation(acme, "ornek-db")
    assert await store.installation(acme, "ornek-db") is None
    (event,) = published.events                                       # kaldırma olayı (MP adım 4b), yalnızca kimlik
    assert event.args() == (str(acme), "ornek-db") and event.key == str(made.id)


async def test_installed_agents_for_harness_follow_the_flag(ops_engine, app_engine, tenants):
    """MP adım 4a, gerçek SQL: harness'in yüzü kurulu ajanı mühürlü içeriğiyle verir; pazaryeri kapalı kurumda yok;
    ad araması Türkçe harf duyarsız; başka kurum görmez."""
    from hisar_core.limits import Limit
    from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
    from modules.marketplace.services.catalog import InstalledAgentDirectory
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    pkg, version = await _package(ops_engine, "d" * 64)
    store = PgMarketplaceStore(async_sessionmaker(app_engine, expire_on_commit=False), lambda session: _Published())
    await store.add_installation(acme, pkg, version, "kurulu-db", {"ton": "resmi"}, "u-1")

    class Flag:
        value = 0

        async def get(self, tenant_id, limit):
            assert limit is Limit.MARKETPLACE_ENABLED
            return self.value

    flag = Flag()
    agents = InstalledAgentDirectory(store, flag)
    assert await agents.get(acme, "kurulu-db") is None and await agents.count(acme, None) == 0
    assert await agents.search(acme, name=None, sort="name", descending=False, limit=10, offset=0) == []
    flag.value = 1
    got = await agents.get(acme, "kurulu-db")
    assert (got.name, got.version, got.kind, got.config) == ("Örnek", version, "sealed", {"ton": "resmi"})
    assert got.sealed_content == "v1.mühürlü" and got.seal_context == f"{got.package}:{version}"
    found = await agents.search(acme, name="ÖRN", sort="updated_at", descending=True, limit=50, offset=0)
    assert "kurulu-db" in [a.slug for a in found] and await agents.count(acme, "örn") >= 1
    assert await agents.get(globex, "kurulu-db") is None
    assert await store.remove_installation(acme, "kurulu-db")
