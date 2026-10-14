"""`CatalogWriter` uygulaması (MP adım 2): `hisar_ops` bağlantısıyla, paket başına tek transaction (göç 0058)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from modules.marketplace.domain.package import PackageSource, schema_dict
from modules.marketplace.ports import PackageState


class PgCatalogWriter:
    def __init__(self, ops_engine: AsyncEngine) -> None:
        self._engine = ops_engine

    async def state(self, slug: str) -> PackageState | None:
        async with self._engine.connect() as conn:
            pkg = (await conn.execute(text("SELECT id FROM agent_packages WHERE slug = :s"), {"s": slug})).scalar()
            if pkg is None:
                return None
            rows = await conn.execute(text("SELECT version, content_digest FROM package_versions "
                                           "WHERE package_id = :p"), {"p": pkg})
            return PackageState({r.version: r.content_digest for r in rows})

    async def apply(self, source: PackageSource, sealed: str | None, audience: tuple[UUID, ...], actor: str) -> None:
        p = source.publisher
        async with self._engine.begin() as conn:
            pub = (await conn.execute(text("""
                INSERT INTO publishers (slug, name, kind) VALUES (:s, :n, :k)
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name RETURNING id"""),
                {"s": p.slug, "n": p.name, "k": p.kind})).scalar_one()
            pkg = (await conn.execute(text("""
                INSERT INTO agent_packages (publisher_id, slug, visibility, kind, hide_tools)
                VALUES (:pub, :s, :v, :k, :h)
                ON CONFLICT (slug) DO UPDATE SET visibility = EXCLUDED.visibility, kind = EXCLUDED.kind,
                       hide_tools = EXCLUDED.hide_tools, updated_at = now()
                 WHERE agent_packages.publisher_id = EXCLUDED.publisher_id
                RETURNING id"""),
                {"pub": pub, "s": source.slug, "v": source.visibility, "k": source.kind,
                 "h": source.hide_tools})).scalar()
            if pkg is None:
                raise ValueError(f"{source.slug} başka yayıncının paketi")
            if sealed is not None:
                c = source.card
                await conn.execute(text("""
                    INSERT INTO package_versions (package_id, version, name, description, category, release_note,
                                                  config_schema, sealed_content, content_digest, published_by)
                    VALUES (:p, :v, :n, :d, :c, :r, CAST(:sch AS jsonb), :sealed, :dg, :by)"""),
                    {"p": pkg, "v": source.version, "n": c.name, "d": c.description, "c": c.category,
                     "r": c.release_note, "sch": json.dumps(schema_dict(source.config_schema), ensure_ascii=False),
                     "sealed": sealed, "dg": source.digest, "by": actor})
            await conn.execute(text("DELETE FROM package_audience WHERE package_id = :p"), {"p": pkg})
            for tenant in audience:
                await conn.execute(text("INSERT INTO package_audience (package_id, tenant_id) VALUES (:p, :t)"),
                                   {"p": pkg, "t": tenant})
