"""Şablon kataloğu yönetimi (SK, ADR-080): operatör konsolunun gördüğü kayıtlar ve servis sözleşmesi. Kiracısız;
kurum adına içerik yok — kullanım yalnızca sayı."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from modules.studio.contract.templates import Template

Status = Literal["draft", "published", "withdrawn"]
Audience = Literal["all", "selected"]
CatalogAction = Literal["draft_saved", "published", "audience_changed", "withdrawn"]


@dataclass(frozen=True)
class CatalogRow:
    """Konsol listesi: yerleşik (dosya) şablon salt okunur; veritabanı şablonunun durumu ve hedefi."""

    slug: str
    name: str
    category: str
    source: Literal["builtin", "console"]
    status: Status | None = None
    latest_version: int | None = None
    audience: Audience | None = None
    audience_tenants: int = 0
    tenants: int = 0                        # şablondan kurulmuş (arşivde olmayan) asistanı olan kurum sayısı
    assistants: int = 0
    updated_at: datetime | None = None


@dataclass(frozen=True)
class CatalogVersion:
    version: int
    published_by: str
    published_at: datetime


@dataclass(frozen=True)
class CatalogEvent:
    action: CatalogAction
    actor: str
    at: datetime
    version: int | None = None
    audience: Audience | None = None
    tenants: int | None = None
    reason: str | None = None


@dataclass(frozen=True)
class CatalogEntry:
    """Veritabanı şablonu: taslak (ham sözlük, katalog biçimi), durum, hedef kurumlar, sürümler."""

    slug: str
    status: Status
    audience: Audience
    draft: dict[str, Any]
    latest_version: int | None
    audience_tenants: tuple[UUID, ...]
    created_by: str
    updated_at: datetime
    versions: tuple[CatalogVersion, ...] = ()
    events: tuple[CatalogEvent, ...] = ()
    latest_document: dict[str, Any] | None = None


@dataclass(frozen=True)
class CatalogDetail:
    entry: CatalogEntry
    template: Template | None               # taslağın doğrulanmış hâli (kart önizlemesi); kurala uymuyorsa yok
    unpublished_changes: bool
    problem: str | None = None              # taslak bugünkü kurallara uymuyorsa nedeni
    audience_slugs: tuple[str, ...] = ()    # hedef kurumların kısa adları (platform dizininden)


class TemplateCatalogAdmin(Protocol):
    """Operatör (platform-operator ya da catalog-editor) işlemleri; her yazma işlem kaydına (kim, ne; içerik yok)."""

    async def list(self) -> list[CatalogRow]: ...

    async def get(self, slug: str) -> CatalogDetail: ...

    async def save_draft(self, actor: str, raw: dict[str, Any]) -> CatalogDetail: ...

    async def publish(self, actor: str, slug: str, audience: Audience, tenants: list[str]) -> CatalogDetail: ...

    async def set_audience(self, actor: str, slug: str, audience: Audience, tenants: list[str]) -> CatalogDetail: ...

    async def withdraw(self, actor: str, slug: str, reason: str) -> CatalogDetail: ...
