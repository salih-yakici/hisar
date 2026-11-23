"""`TemplateCatalogStore` (SK adım 3): `hisar_ops` bağlantısıyla; her yazma işlem kaydıyla tek transaction'da
(göç 0071–0072). Kullanım sayısı `catalog_template_usage()` ile (kurum içeriği yok)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from modules.studio.contract import CatalogEntry, CatalogEvent, CatalogVersion

_ENTRY = """
    SELECT t.slug, t.status, t.audience, t.draft, t.latest_version, t.created_by, t.updated_at,
           coalesce((SELECT array_agg(a.tenant_id ORDER BY a.tenant_id) FROM catalog_template_audience a
                      WHERE a.slug = t.slug), '{}') AS tenants
      FROM catalog_templates t"""


class PgTemplateCatalogStore:
    def __init__(self, ops_engine: AsyncEngine) -> None:
        self._engine = ops_engine

    async def entries(self) -> list[CatalogEntry]:
        async with self._engine.connect() as conn:
            return [_entry(r) for r in await conn.execute(text(_ENTRY + " ORDER BY t.slug"))]

    async def get(self, slug: str) -> CatalogEntry | None:
        async with self._engine.connect() as conn:
            row = (await conn.execute(text(_ENTRY + " WHERE t.slug = :s"), {"s": slug})).first()
            if row is None:
                return None
            versions = await conn.execute(text("""SELECT version, published_by, published_at
                                                    FROM catalog_template_versions WHERE slug = :s
                                                   ORDER BY version DESC"""), {"s": slug})
            events = await conn.execute(text("""SELECT action, actor, at, version, audience, tenants, reason
                                                  FROM catalog_template_events WHERE slug = :s
                                                 ORDER BY at DESC, id DESC LIMIT 50"""), {"s": slug})
            latest = None
            if row.latest_version is not None:
                latest = (await conn.execute(text("""SELECT document FROM catalog_template_versions
                                                      WHERE slug = :s AND version = :v"""),
                                             {"s": slug, "v": row.latest_version})).scalar_one()
            return _entry(row, versions=tuple(CatalogVersion(v.version, v.published_by, v.published_at)
                                              for v in versions),
                          events=tuple(CatalogEvent(e.action, e.actor, e.at, e.version, e.audience, e.tenants,
                                                    e.reason) for e in events), latest=latest)

    async def usage(self) -> dict[str, tuple[int, int]]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("""SELECT template_slug, count(*) AS tenants, sum(assistants) AS n
                                                FROM catalog_template_usage() GROUP BY template_slug"""))
            return {r.template_slug: (int(r.tenants), int(r.n)) for r in rows}

    async def save_draft(self, slug: str, draft: dict[str, Any], event: CatalogEvent) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(text("""
                INSERT INTO catalog_templates (slug, draft, created_by) VALUES (:s, CAST(:d AS jsonb), :by)
                ON CONFLICT (slug) DO UPDATE SET draft = EXCLUDED.draft, updated_at = now()"""),
                {"s": slug, "d": _json(draft), "by": event.actor})
            await _event(conn, slug, event)

    async def publish(self, slug: str, version: int, document: dict[str, Any], audience: str, tenants: list[UUID],
                      event: CatalogEvent) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(text("""INSERT INTO catalog_template_versions (slug, version, document, published_by)
                                       VALUES (:s, :v, CAST(:d AS jsonb), :by)"""),
                               {"s": slug, "v": version, "d": _json(document), "by": event.actor})
            await conn.execute(text("""UPDATE catalog_templates SET status = 'published', latest_version = :v,
                                              audience = :a, published_at = now(), updated_at = now()
                                        WHERE slug = :s"""), {"s": slug, "v": version, "a": audience})
            await _audience(conn, slug, tenants)
            await _event(conn, slug, event)

    async def set_audience(self, slug: str, audience: str, tenants: list[UUID], event: CatalogEvent) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(text("UPDATE catalog_templates SET audience = :a, updated_at = now() WHERE slug = :s"),
                               {"s": slug, "a": audience})
            await _audience(conn, slug, tenants)
            await _event(conn, slug, event)

    async def withdraw(self, slug: str, event: CatalogEvent) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(text("""UPDATE catalog_templates SET status = 'withdrawn', updated_at = now()
                                        WHERE slug = :s"""), {"s": slug})
            await _event(conn, slug, event)


def _entry(r: Row[Any], *, versions: tuple[CatalogVersion, ...] = (), events: tuple[CatalogEvent, ...] = (),
           latest: dict[str, Any] | None = None) -> CatalogEntry:
    return CatalogEntry(r.slug, r.status, r.audience, r.draft, r.latest_version, tuple(r.tenants), r.created_by,
                        r.updated_at, versions, events, latest)


def _json(d: dict[str, Any]) -> str:
    return json.dumps(d, ensure_ascii=False, default=str)


async def _audience(conn: AsyncConnection, slug: str, tenants: list[UUID]) -> None:
    await conn.execute(text("DELETE FROM catalog_template_audience WHERE slug = :s"), {"s": slug})
    for t in tenants:
        await conn.execute(text("INSERT INTO catalog_template_audience (slug, tenant_id) VALUES (:s, :t)"),
                           {"s": slug, "t": t})


async def _event(conn: AsyncConnection, slug: str, e: CatalogEvent) -> None:
    await conn.execute(text("""INSERT INTO catalog_template_events (slug, action, version, audience, tenants, actor,
                                                                    reason)
                               VALUES (:s, :a, :v, :au, :t, :by, :r)"""),
                       {"s": slug, "a": e.action, "v": e.version, "au": e.audience, "t": e.tenants, "by": e.actor,
                        "r": e.reason})
