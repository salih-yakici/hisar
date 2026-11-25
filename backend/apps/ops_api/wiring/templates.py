"""Şablon komutlarının bağlaması: kurum asistanını şablon olarak dışa aktarma (SD eki), ajan paketi yayımı (MP adım 2).

Dışa aktarma portaldakiyle aynı dönüşüm ve YAML; okuma kurumun kendi kapsamında (RLS), denetim kaydı kurumun kaydına
operatör kimliği ve gerekçeyle.
"""
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.ops_api.config import get_ops_settings
from apps.ops_api.dependencies import build_package_publisher
from apps.shared.api.templates import render
from apps.shared.wiring.transaction import PgTenantScope, tenant_scope
from hisar_core.db import make_engine
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit, load_defaults
from modules.marketplace.adapters.package_files import load_package
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.domain.template_export import export_template
from modules.studio.services.publishing import AssistantPublishingService


class NotFoundError(LookupError):
    """Kurum ya da asistan bulunamadı; ileti operatöre gösterilir (beklenmeyen KeyError / IndexError bundan ayrı)."""


@dataclass(frozen=True, slots=True)
class AssistantRow:
    slug: str
    published_version: int | None
    name: str


@dataclass(frozen=True, slots=True)
class ExportedTemplate:
    slug: str
    text: str                   # katalog YAML'ı
    version: int | None         # dışa aktarılan sürüm; None = taslak


@dataclass(frozen=True, slots=True)
class PublishedPackage:
    slug: str
    version: int
    published: bool             # False: içerik aynı
    visibility: str
    kind: str


@asynccontextmanager
async def _tenant(tenant_slug: str) -> AsyncGenerator[tuple[UUID, PgTenantScope, Mapping[Limit, int]]]:
    """Kurumun kimliği, kiracı kapsamı (iş kuyruğusuz) ve kısıt varsayılanları; kurum yoksa NotFoundError."""
    s = get_ops_settings()
    engine = make_engine()
    try:
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        entry = await PgTenantDirectory(sessions).by_org_alias(tenant_slug)
        if entry is None:
            raise NotFoundError(f"kurum bulunamadı: {tenant_slug}")
        defaults = load_defaults(s.limits_file)
        yield entry.tenant_id, tenant_scope(SimpleNamespace(sessions=sessions, limit_defaults=defaults,
                                                            jobs_client=None)), defaults
    finally:
        await engine.dispose()


async def list_assistants(tenant_slug: str) -> list[AssistantRow]:
    """Kurumun arşivde olmayan asistanları."""
    async with _tenant(tenant_slug) as (tenant_id, scope, _), scope(tenant_id) as uow:
        return [AssistantRow(a.slug, a.published_version, a.name) for a in await uow.assistants.list()
                if not getattr(a, "archived_at", None)]


async def export_assistant(tenant_slug: str, assistant_slug: str, reason: str, version: int | None,
                           operator: str) -> ExportedTemplate:
    """Asistanı katalog şablonu olarak (YAML); asistan yoksa NotFoundError. Okuma kurumun denetim kaydına yazılır."""
    s = get_ops_settings()
    async with _tenant(tenant_slug) as (tenant_id, scope, defaults):
        async with scope(tenant_id) as uow:
            assistants = [a for a in await uow.assistants.list() if not getattr(a, "archived_at", None)]
            connections = await uow.mcp.list()
        found = next((a for a in assistants if a.slug == assistant_slug), None)
        if found is None:
            raise NotFoundError(f"asistan bulunamadı: {assistant_slug}")
        skills = frozenset(load_skills(s.catalog_dir / "skills"))
        actor = Principal(tenant_id, Actor.USER, operator, Role.OWNER, ())
        assistant, definition, chosen = await AssistantPublishingService(scope, {}).export_source(
            actor, found.id, version, reason)
        cards = tuple(c.catalog_slug for c in connections if c.slug in definition.mcp and c.catalog_slug)
        out = export_template(assistant.slug, assistant.name, assistant.description, definition,
                              catalog_skills=skills, cards=cards, collections=len(assistant.collection_ids),
                              groups=len(assistant.allowed_groups), max_tools=defaults[Limit.TOOLS_PER_ASSISTANT])
        return ExportedTemplate(assistant.slug, render(out), chosen)


async def publish_package(package: str, publisher: str) -> PublishedPackage:
    """Depodaki ajan paketini doğrula → açık anahtarla mühürle → katalog (`hisar_ops`). OPS_DATABASE_URL gerekli."""
    s = get_ops_settings()
    if not s.ops_database_url:
        raise RuntimeError("OPS_DATABASE_URL gerekli (infra/.env)")
    ops_engine = make_engine(s.ops_database_url)
    try:
        source = load_package(s.catalog_dir / "marketplace" / package, frozenset(load_skills(s.catalog_dir / "skills")))
        done = await build_package_publisher(ops_engine).publish(source, publisher)
        return PublishedPackage(done.slug, done.version, done.status == "published", source.visibility, source.kind)
    finally:
        await ops_engine.dispose()


def write_template(path: Path, text: str) -> None:
    """Dışa aktarılan şablonu dosyaya yazar (dizin yoksa açar)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
