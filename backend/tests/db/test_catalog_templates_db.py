"""Şablon kataloğu şeması (göç 0071, SK adım 1): yalnızca operatör yazar, uygulama rolü okur, hata ayıklama rolü
görmez; yayımlanan sürüm değişmez; kurum yalnızca hedefi kendisini tutan seçili şablonu görür (RLS + okuyucu)."""
import uuid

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
