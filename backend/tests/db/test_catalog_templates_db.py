"""Şablon kataloğu şeması (göç 0071, SK adım 1): yalnızca operatör yazar, uygulama rolü okur, hata ayıklama rolü
görmez; yayımlanan sürüm değişmez; kurum yalnızca hedefi kendisini tutan seçili şablonu görür (RLS + okuyucu)."""
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.studio.adapters.pg_catalog_templates import PgCatalogTemplateReader


async def _publish(ops_engine, slug: str, audience: str = "all", tenants: tuple = (),
                   status: str = "published") -> None:
    async with ops_engine.begin() as conn:
        await conn.execute(text("""INSERT INTO catalog_templates (slug, status, audience, draft, latest_version,
                                       created_by, published_at)
                                   VALUES (:s, :st, :a, '{}', 1, 'ops:test', now())"""),
                           {"s": slug, "st": status, "a": audience})
        await conn.execute(text("""INSERT INTO catalog_template_versions (slug, version, document, published_by)
                                   VALUES (:s, 1, CAST(:d AS jsonb), 'ops:test')"""),
                           {"s": slug, "d": f'{{"slug": "{slug}"}}'})
        for t in tenants:
            await conn.execute(text("INSERT INTO catalog_template_audience (slug, tenant_id) VALUES (:s, :t)"),
                               {"s": slug, "t": t})


async def _cleanup(owner_engine, *slugs: str) -> None:
    async with owner_engine.begin() as conn:
        await conn.execute(text("DELETE FROM catalog_templates WHERE slug = ANY(:s)"), {"s": list(slugs)})


async def test_only_ops_writes_versions_are_immutable_debug_role_blind(ops_engine, app_engine, ro_engine,
                                                                       owner_engine):
    slug = f"sk-{uuid.uuid4().hex[:8]}"
    await _publish(ops_engine, slug)
    try:
        async with app_engine.connect() as conn:
            assert (await conn.execute(text("SELECT count(*) FROM catalog_template_versions WHERE slug = :s"),
                                       {"s": slug})).scalar() == 1
        for sql in ("INSERT INTO catalog_templates (slug, draft, created_by) VALUES ('saldiri', '{}', 'x')",
                    "UPDATE catalog_templates SET status = 'withdrawn'", "DELETE FROM catalog_template_audience"):
            with pytest.raises(DBAPIError, match="permission denied"):
                async with app_engine.begin() as conn:
                    await conn.execute(text(sql))
        with pytest.raises(DBAPIError, match="permission denied"):          # yayımlanan sürüm değişmez
            async with ops_engine.begin() as conn:
                await conn.execute(text("UPDATE catalog_template_versions SET document = '{}' WHERE slug = :s"),
                                   {"s": slug})
        for table in ("catalog_templates", "catalog_template_versions", "catalog_template_audience"):
            with pytest.raises(DBAPIError, match="permission denied"):
                async with ro_engine.connect() as conn:
                    await conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))
    finally:
        await _cleanup(owner_engine, slug)


async def test_reader_filters_by_audience_and_status(ops_engine, app_engine, owner_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    tag = uuid.uuid4().hex[:8]
    everyone, selected, withdrawn = f"sk-herkes-{tag}", f"sk-secili-{tag}", f"sk-geri-{tag}"
    await _publish(ops_engine, everyone)
    await _publish(ops_engine, selected, audience="selected", tenants=(acme,))
    await _publish(ops_engine, withdrawn, status="withdrawn")
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    try:
        async with tenant_session(sessions, acme) as s:
            seen = {d["slug"] for d, _, _ in await PgCatalogTemplateReader(s, acme).published()}
        assert {everyone, selected} <= seen and withdrawn not in seen
        async with tenant_session(sessions, globex) as s:
            seen = {d["slug"] for d, _, _ in await PgCatalogTemplateReader(s, globex).published()}
            assert everyone in seen and selected not in seen
            # hedef satırı kiracının: başka kurumun hedefi görünmez (RLS)
            assert (await s.execute(text("SELECT count(*) FROM catalog_template_audience WHERE slug = :s"),
                                    {"s": selected})).scalar() == 0
    finally:
        await _cleanup(owner_engine, everyone, selected, withdrawn)


async def test_store_round_trip_events_and_usage_counts(ops_engine, app_engine, owner_engine, tenants):
    """SK adım 3, gerçek SQL: taslak → yayım (sürüm + hedef + kayıt tek transaction) → hedef → geri çekme; kullanım
    sayısı kurum bağlamı döngüsüyle (içerik yok); kayıt yalnızca eklenir."""
    from modules.studio.adapters.pg_assistants import PgAssistantRepository
    from modules.studio.adapters.pg_catalog_store import PgTemplateCatalogStore
    from modules.studio.contract import CatalogEvent, Definition
    acme = tenants["acme"]["tenant"]
    slug = f"sk-depo-{uuid.uuid4().hex[:8]}"
    store = PgTemplateCatalogStore(ops_engine)
    now = datetime.now(UTC)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    aid = None
    try:
        await store.save_draft(slug, {"slug": slug, "name": "Depo"}, CatalogEvent("draft_saved", "ops:a", now))
        await store.publish(slug, 1, {"slug": slug, "name": "Depo", "version": 1}, "selected", [acme],
                            CatalogEvent("published", "ops:a", now, 1, "selected", 1))
        e = await store.get(slug)
        assert (e.status, e.latest_version, e.audience_tenants, e.latest_document["version"]) == \
            ("published", 1, (acme,), 1)
        await store.set_audience(slug, "all", [], CatalogEvent("audience_changed", "ops:b", now, 1, "all", 0))
        await store.withdraw(slug, CatalogEvent("withdrawn", "ops:b", now, 1, reason="deneme"))
        e = await store.get(slug)
        assert e.status == "withdrawn" and e.audience_tenants == () and [v.version for v in e.versions] == [1]
        assert [x.action for x in e.events] == ["withdrawn", "audience_changed", "published", "draft_saved"]
        assert slug in {x.slug for x in await store.entries()}
        async with tenant_session(sessions, acme) as s:
            aid = await PgAssistantRepository(s, acme).create(f"{slug}-a", "Depo", None, slug, 1,
                                                              Definition("strong", "Talimat", ()), None)
        assert (await store.usage())[slug] == (1, 1)
        for sql in ("UPDATE catalog_template_events SET actor = 'x'", "DELETE FROM catalog_template_events"):
            with pytest.raises(DBAPIError, match="permission denied"):            # kayıt yalnızca eklenir
                async with ops_engine.begin() as conn:
                    await conn.execute(text(sql))
        for sql in ("SELECT 1 FROM catalog_template_events LIMIT 1", "SELECT * FROM catalog_template_usage()"):
            with pytest.raises(DBAPIError, match="permission denied"):            # uygulama rolü görmez
                async with app_engine.connect() as conn:
                    await conn.execute(text(sql))
    finally:
        if aid is not None:
            async with tenant_session(sessions, acme) as s:
                await s.execute(text("DELETE FROM assistants WHERE id = :i"), {"i": aid})
        await _cleanup(owner_engine, slug)
