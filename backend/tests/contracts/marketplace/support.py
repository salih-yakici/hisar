"""marketplace sözleşme testlerinin ortak kurulumu: iki tarafta aynı katalog ve kurumlar.

Postgres tarafında her test kendi iki kurumuyla (kurulum sınırı ve sayımları paylaşılan kurumları etkilemesin);
katalog operatörün `hisar_ops` bağlantısıyla yazılır (tests/contracts/harness/test_agent_sources.py düzeni) ve test
sonunda sahip rolüyle silinir (herkese açık paket başka testlerin kataloğunda kalmasın). Sahte tarafta katalog
`FakeMarketplaceStore.publish`, kurumun kayıtları sahte `Library` / `ToolCatalog`'da."""
from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.limits import Limit
from modules.harness.adapters.pydantic_context_validator import PydanticContextValidator
from modules.harness.contract import ConfigSchema
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.domain.package import schema_dict
from modules.marketplace.services.catalog import InstalledAgentDirectory, MarketplaceService
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits
from tests.contracts.conftest import DEFAULTS
from tests.contracts.connections.fakes import FakeToolCatalog
from tests.contracts.knowledge.fakes import FakeLibrary, _Collection
from tests.contracts.marketplace.fakes import FakeMarketplaceLimits, FakeMarketplaceStore
from tests.fixtures.db import _seed_tenant


class RecordingEvents:
    """Olay yayımcısı (`Events`): kaldırma olayını kaydeder (veriyle aynı işlemde yayımlanır)."""

    def __init__(self) -> None:
        self.published: list = []

    def __call__(self, session):
        return self

    async def publish(self, event) -> None:
        self.published.append(event)


@dataclass
class Market:
    kind: str
    acme: UUID
    globex: UUID
    collection: UUID                   # acme'nin koleksiyonu
    foreign_collection: UUID           # globex'in koleksiyonu
    token: str
    service: Any = None                # Catalog + Installations
    agents: Any = None                 # InstalledAgents
    closed: Any = None                 # pazaryeri kapalı kurumun servisi ve dizini
    store: Any = None
    events: list = field(default_factory=list)
    _publish: Any = None
    _audit: Any = None

    async def publish(self, name: str, version: int, schema: ConfigSchema = ConfigSchema(), *,
                      visibility: str = "public", audience: tuple[UUID, ...] = (), kind: str = "sealed",
                      hide_tools: bool = False, sealed: str = "mühürlü") -> str:
        """Paketin sürümü (kısa ad testin belirteciyle); döner: paketin kısa adı."""
        slug = f"{name}-{self.token}"
        await self._publish(slug, version, f"{name.title()} {self.token}", schema, visibility, audience, kind,
                            hide_tools, sealed)
        return slug

    async def audit(self, tenant: UUID) -> list[tuple[str, dict]]:
        return await self._audit(tenant)


@asynccontextmanager
async def market(kind: str, app_engine, owner_engine, ops_engine, cap: int = 20) -> AsyncIterator[Market]:
    token = uuid4().hex[:6]
    if kind == "sahte":
        acme, globex, col, foreign = uuid4(), uuid4(), uuid4(), uuid4()
        store, library = FakeMarketplaceStore(), FakeLibrary()
        library.collections[col] = _Collection(acme, "Belgeler")
        library.collections[foreign] = _Collection(globex, "Belgeler")
        contexts = PydanticContextValidator(library, FakeToolCatalog())

        async def publish(slug, version, name, schema, visibility, audience, pkind, hide_tools, sealed):
            store.publish(slug, version, name, schema, visibility=visibility, audience=audience, kind=pkind,
                          hide_tools=hide_tools, sealed=sealed)

        async def audit(tenant):
            return [(a, d) for t, a, _, d in store.audit if t == tenant]
        limits, off = FakeMarketplaceLimits(cap=cap), FakeMarketplaceLimits(enabled=0)
        yield Market(kind, acme, globex, col, foreign, token, MarketplaceService(store, limits, contexts),
                     InstalledAgentDirectory(store, limits),
                     (MarketplaceService(store, off, contexts), InstalledAgentDirectory(store, off)), store,
                     store.events, publish, audit)
        return
    owner = async_sessionmaker(owner_engine)
    a, b = await _seed_tenant(owner, f"pazar-{token}"), await _seed_tenant(owner, f"pazar2-{token}")
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    events = RecordingEvents()
    store = PgMarketplaceStore(sessions, events, PgAuditLog)
    from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
    from modules.knowledge.adapters.pg_library import PgLibrary
    contexts = PydanticContextValidator(PgLibrary(sessions), PgToolCatalog(sessions, PgAuditLog))
    limits = PgTenantLimits(sessions, {**DEFAULTS, Limit.MARKETPLACE_ENABLED: 1, Limit.INSTALLATIONS_PER_TENANT: cap})
    off = PgTenantLimits(sessions, {**DEFAULTS, Limit.MARKETPLACE_ENABLED: 0})
    publisher: dict = {}
    packages: dict[str, UUID] = {}

    async def publish(slug, version, name, schema, visibility, audience, pkind, hide_tools, sealed):
        async with ops_engine.begin() as conn:
            if "id" not in publisher:
                publisher["id"] = (await conn.execute(text(
                    "INSERT INTO publishers (slug, name, kind) VALUES (:s, 'Hisar', 'hisar') RETURNING id"),
                    {"s": f"hisar-{token}"})).scalar_one()
            if slug not in packages:
                packages[slug] = (await conn.execute(text(
                    "INSERT INTO agent_packages (publisher_id, slug, kind, visibility, hide_tools) "
                    "VALUES (:p, :s, :k, :v, :h) RETURNING id"),
                    {"p": publisher["id"], "s": slug, "k": pkind, "v": visibility, "h": hide_tools})).scalar_one()
            await conn.execute(text("UPDATE agent_packages SET visibility = :v, kind = :k, hide_tools = :h "
                                    "WHERE id = :p"), {"p": packages[slug], "v": visibility, "k": pkind,
                                                       "h": hide_tools})
            await conn.execute(text("DELETE FROM package_audience WHERE package_id = :p"), {"p": packages[slug]})
            for tenant in audience:
                await conn.execute(text("INSERT INTO package_audience (package_id, tenant_id) VALUES (:p, :t)"),
                                   {"p": packages[slug], "t": tenant})
            await conn.execute(text("""
                INSERT INTO package_versions (package_id, version, name, description, config_schema, sealed_content,
                                              content_digest, published_by)
                VALUES (:p, :v, :n, 'Açıklama', CAST(:sch AS jsonb), :c, :h, 'ops:test')"""),
                {"p": packages[slug], "v": version, "n": name, "c": sealed,
                 "sch": json.dumps(schema_dict(schema), ensure_ascii=False),
                 "h": hashlib.sha256(f"{slug}:{version}".encode()).hexdigest()})

    async def audit(tenant):
        async with tenant_session(sessions, tenant) as s:
            rows = await s.execute(text("SELECT action, detail FROM audit_log WHERE tenant_id = :t "
                                        "AND action = 'installation.access' ORDER BY id"), {"t": tenant})
            return [(r.action, dict(r.detail)) for r in rows]
    try:
        yield Market(kind, a["tenant"], b["tenant"], a["collection"], b["collection"], token,
                     MarketplaceService(store, limits, contexts), InstalledAgentDirectory(store, limits),
                     (MarketplaceService(store, off, contexts), InstalledAgentDirectory(store, off)), store,
                     events.published, publish, audit)
    finally:
        ids = list(packages.values())
        for tenant in (a["tenant"], b["tenant"]):                    # kurulumlar RLS altında, kurumun işleminde
            async with tenant_session(sessions, tenant) as s:
                await s.execute(text("DELETE FROM installations WHERE tenant_id = :t"), {"t": tenant})
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM package_audience WHERE package_id = ANY(:i)"), {"i": ids})
            await conn.execute(text("DELETE FROM package_versions WHERE package_id = ANY(:i)"), {"i": ids})
            await conn.execute(text("DELETE FROM agent_packages WHERE id = ANY(:i)"), {"i": ids})
            await conn.execute(text("DELETE FROM publishers WHERE slug = :s"), {"s": f"hisar-{token}"})
