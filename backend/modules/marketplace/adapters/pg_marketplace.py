"""`MarketplaceStore` uygulaması (MP adım 3; göç 0058): katalog uygulama rolüyle yalnızca okunur, mühürlü içerik
sütunu hiç seçilmez; kitle satırı RLS ile yalnızca kurumun kendisi; kurulumlar `tenant_session` (RLS + açık
tenant_id, ANAYASA §7.1)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.harness.contract import ConfigSchema
from modules.marketplace.contract import Installation, PackageCard
from modules.marketplace.domain.package import schema_from
from modules.marketplace.ports import CatalogRow

_LATEST = """
    SELECT DISTINCT ON (p.id) p.id, p.slug, p.visibility, p.kind, pub.name AS publisher, v.version, v.name,
           v.description, v.category, v.release_note, v.config_schema, v.published_at,
           EXISTS (SELECT 1 FROM package_audience a WHERE a.package_id = p.id AND a.tenant_id = :t) AS in_audience
      FROM agent_packages p
      JOIN publishers pub ON pub.id = p.publisher_id
      JOIN package_versions v ON v.package_id = p.id
     WHERE (CAST(:slug AS text) IS NULL OR p.slug = :slug)
     ORDER BY p.id, v.version DESC"""
_INSTALL = ("i.id, i.slug, p.slug AS package, i.version, i.config, i.status, i.installed_by, i.created_at, "
            "i.updated_at")


def _json(v):
    return v if isinstance(v, dict) else json.loads(v)


def _row(r) -> CatalogRow:
    card = PackageCard(r.slug, r.publisher, r.kind, r.version, r.name, r.description, r.category, r.release_note,
                       schema_from(_json(r.config_schema)), r.published_at)
    return CatalogRow(r.id, r.visibility, bool(r.in_audience), card)


def _installation(r) -> Installation:
    return Installation(r.id, r.slug, r.package, r.version, _json(r.config), r.status, r.installed_by, r.created_at,
                        r.updated_at)


class PgMarketplaceStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def packages(self, tenant_id: UUID) -> list[CatalogRow]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(_LATEST), {"t": tenant_id, "slug": None})
            return sorted((_row(r) for r in rows), key=lambda r: r.card.name)

    async def package(self, tenant_id: UUID, slug: str) -> CatalogRow | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(_LATEST), {"t": tenant_id, "slug": slug})).first()
        return _row(row) if row else None

    async def version_schema(self, package: str, version: int) -> ConfigSchema | None:
        async with self._sessions() as s:
            raw = (await s.execute(text("""
                SELECT v.config_schema FROM package_versions v JOIN agent_packages p ON p.id = v.package_id
                 WHERE p.slug = :p AND v.version = :v"""), {"p": package, "v": version})).scalar()
        return schema_from(_json(raw)) if raw is not None else None

    async def installations(self, tenant_id: UUID) -> list[Installation]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"""
                SELECT {_INSTALL} FROM installations i JOIN agent_packages p ON p.id = i.package_id
                 WHERE i.tenant_id = :t ORDER BY i.slug"""), {"t": tenant_id})
            return [_installation(r) for r in rows]

    async def installation(self, tenant_id: UUID, slug: str) -> Installation | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                SELECT {_INSTALL} FROM installations i JOIN agent_packages p ON p.id = i.package_id
                 WHERE i.tenant_id = :t AND i.slug = :s"""), {"t": tenant_id, "s": slug})).first()
        return _installation(row) if row else None

    async def count_installations(self, tenant_id: UUID) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return int((await s.execute(text("SELECT count(*) FROM installations WHERE tenant_id = :t"),
                                        {"t": tenant_id})).scalar_one())

    async def add_installation(self, tenant_id: UUID, package_id: UUID, version: int, slug: str,
                               config: dict, actor: str) -> Installation:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                await s.execute(text("""
                    INSERT INTO installations (tenant_id, slug, package_id, version, config, installed_by)
                    VALUES (:t, :s, :p, :v, CAST(:c AS jsonb), :by)"""),
                    {"t": tenant_id, "s": slug, "p": package_id, "v": version,
                     "c": json.dumps(config, ensure_ascii=False, default=str), "by": actor})
        except IntegrityError:
            raise AppError("installation_exists", 409, "Bu kısa adla kurulu bir ajan var") from None
        return await self.installation(tenant_id, slug)

    async def update_installation(self, tenant_id: UUID, slug: str, *, version: int | None = None,
                                  config: dict | None = None, status: str | None = None) -> Installation:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                UPDATE installations SET version = coalesce(:v, version),
                       config = coalesce(CAST(:c AS jsonb), config), status = coalesce(:st, status),
                       updated_at = now()
                 WHERE tenant_id = :t AND slug = :s"""),
                {"t": tenant_id, "s": slug, "v": version, "st": status,
                 "c": json.dumps(config, ensure_ascii=False, default=str) if config is not None else None})
        return await self.installation(tenant_id, slug)

    async def remove_installation(self, tenant_id: UUID, slug: str) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            result = await s.execute(text("DELETE FROM installations WHERE tenant_id = :t AND slug = :s"),
                                     {"t": tenant_id, "s": slug})
        return bool(result.rowcount)
