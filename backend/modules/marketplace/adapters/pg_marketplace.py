"""`MarketplaceStore` uygulaması (MP adım 3; göç 0058): katalog uygulama rolüyle yalnızca okunur; kitle satırı RLS
ile yalnızca kurumun kendisi; kurulumlar `tenant_session` (RLS + açık tenant_id, ANAYASA §7.1). Mühürlü içerik
yalnızca kurulu ajan sorgusunda (`_AGENTS`, harness'in yüzü, MP adım 4) seçilir; portalın sorgularında hiç yok."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.jobs import Events
from hisar_core.json_values import is_object
from modules.harness.contract import ConfigSchema
from modules.marketplace.contract import (
    Installation,
    InstallationRemoved,
    InstalledAgent,
    InstallStatus,
    PackageCard,
    PackageKind,
)
from modules.marketplace.domain.package import schema_from
from modules.marketplace.ports import CatalogRow
from modules.platform.contract import AuditLogFor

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
            "i.updated_at, i.allowed_groups")


_AGENTS = """
    SELECT i.id, i.slug, v.name, v.description, p.slug AS package, i.version, p.kind, p.hide_tools, i.config, i.status,
           v.config_schema, v.sealed_content, i.created_at, i.updated_at, i.allowed_groups
      FROM installations i
      JOIN agent_packages p ON p.id = i.package_id
      JOIN package_versions v ON v.package_id = i.package_id AND v.version = i.version
     WHERE i.tenant_id = :t AND (CAST(:slug AS text) IS NULL OR i.slug = :slug)
       AND (CAST(:name AS text) IS NULL
            OR strpos(translate(lower(v.name), 'ı', 'i'), translate(lower(:name), 'ı', 'i')) > 0)"""
# Harness kataloğu (Agent Protocol arama / sayım): gruba kısıtlı kurulu ajan listelenmez (YT3 K9; studio gibi)
_CATALOG = " AND cardinality(i.allowed_groups) = 0"
_AGENT_SORT = {"name": "v.name", "created_at": "i.created_at", "updated_at": "i.updated_at"}


def _json(v: Any) -> dict[str, Any]:
    """jsonb sütunu: sözlük gelir; metin gelirse çözülür."""
    return v if is_object(v) else json.loads(v)


def _row(r: Row[Any]) -> CatalogRow:
    card = PackageCard(r.slug, r.publisher, PackageKind(r.kind), r.version, r.name, r.description, r.category,
                       r.release_note, schema_from(_json(r.config_schema)), r.published_at)
    return CatalogRow(r.id, r.visibility, bool(r.in_audience), card)


def _installation(r: Row[Any]) -> Installation:
    return Installation(r.id, r.slug, r.package, r.version, _json(r.config), InstallStatus(r.status), r.installed_by,
                        r.created_at, r.updated_at, tuple(r.allowed_groups))


def _agent(r: Row[Any]) -> InstalledAgent:
    return InstalledAgent(r.id, r.slug, r.name, r.description, r.package, r.version, PackageKind(r.kind),
                          bool(r.hide_tools), _json(r.config), InstallStatus(r.status),
                          schema_from(_json(r.config_schema)), r.sealed_content, r.created_at, r.updated_at,
                          tuple(r.allowed_groups))


class PgMarketplaceStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession],
                 events: Callable[[AsyncSession], Events] | None = None, audit: AuditLogFor | None = None) -> None:
        # events: oturuma bağlı olay yayımcısı (kaldırma olayı veriyle aynı transaction'da; MP adım 4b)
        # audit: denetim kaydı (erişim değişikliği veriyle aynı transaction'da; platform sözleşmesi)
        self._sessions, self._events, self._audit = sessions, events, audit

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

    async def _installed(self, tenant_id: UUID, slug: str) -> Installation:
        """Az önce yazılan kurulum; aynı kiracıda okunamaması tutarsızlıktır (500)."""
        found = await self.installation(tenant_id, slug)
        if found is None:
            raise LookupError(f"kurulum yok: {slug}")
        return found

    async def add_installation(self, tenant_id: UUID, package_id: UUID, version: int, slug: str,
                               config: dict[str, object], actor: str) -> Installation:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                await s.execute(text("""
                    INSERT INTO installations (tenant_id, slug, package_id, version, config, installed_by)
                    VALUES (:t, :s, :p, :v, CAST(:c AS jsonb), :by)"""),
                    {"t": tenant_id, "s": slug, "p": package_id, "v": version,
                     "c": json.dumps(config, ensure_ascii=False, default=str), "by": actor})
        except IntegrityError:
            raise AppError("installation_exists", 409, "Bu kısa adla kurulu bir ajan var") from None
        return await self._installed(tenant_id, slug)

    async def update_installation(self, tenant_id: UUID, slug: str, *, version: int | None = None,
                                  config: dict[str, object] | None = None, status: str | None = None) -> Installation:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                UPDATE installations SET version = coalesce(:v, version),
                       config = coalesce(CAST(:c AS jsonb), config), status = coalesce(:st, status),
                       updated_at = now()
                 WHERE tenant_id = :t AND slug = :s"""),
                {"t": tenant_id, "s": slug, "v": version, "st": status,
                 "c": json.dumps(config, ensure_ascii=False, default=str) if config is not None else None})
        return await self._installed(tenant_id, slug)

    async def remove_installation(self, tenant_id: UUID, slug: str) -> bool:
        if self._events is None:
            raise RuntimeError("kurulum kaldırma olayı bağlanmadı (PgMarketplaceStore events)")
        async with tenant_session(self._sessions, tenant_id) as s:
            removed = (await s.execute(text(
                "DELETE FROM installations WHERE tenant_id = :t AND slug = :s RETURNING id"),
                {"t": tenant_id, "s": slug})).scalar()
            if removed is not None:
                await self._events(s).publish(InstallationRemoved(tenant_id, removed, slug))
        return removed is not None

    async def set_access(self, tenant_id: UUID, slug: str, groups: tuple[str, ...], actor: str) -> Installation:
        if self._audit is None:
            raise RuntimeError("denetim kaydı bağlanmadı (PgMarketplaceStore audit)")
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                UPDATE installations i SET allowed_groups = :g, updated_at = now()
                  FROM installations old
                 WHERE i.tenant_id = :t AND i.slug = :s AND old.tenant_id = i.tenant_id AND old.id = i.id
                RETURNING i.id, old.allowed_groups AS before"""),
                {"t": tenant_id, "s": slug, "g": list(groups)})).first()
            if row is None:
                raise AppError("not_found", 404, "Bulunamadı")
            if tuple(row.before) != groups:
                await self._audit(s, tenant_id).append("installation.access", resource=str(row.id),
                                                       actor_type="user",
                                                       detail={"by": actor, "old_groups": list(row.before),
                                                               "groups": list(groups)})
        found = await self.installation(tenant_id, slug)
        assert found is not None
        return found

    async def agents(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[InstalledAgent]:
        order = f"{_AGENT_SORT[sort]} {'DESC' if descending else 'ASC'}, i.slug"
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"{_AGENTS}{_CATALOG} ORDER BY {order} LIMIT :lim OFFSET :off"),
                                   {"t": tenant_id, "slug": None, "name": name, "lim": limit, "off": offset})
            return [_agent(r) for r in rows]

    async def count_agents(self, tenant_id: UUID, name: str | None) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return int((await s.execute(text(f"SELECT count(*) FROM ({_AGENTS}{_CATALOG}) x"),
                                        {"t": tenant_id, "slug": None, "name": name})).scalar_one())

    async def agent(self, tenant_id: UUID, slug: str) -> InstalledAgent | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(_AGENTS), {"t": tenant_id, "slug": slug, "name": None})).first()
        return _agent(row) if row else None
