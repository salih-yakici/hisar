"""studio sözleşme sahtesi: `FakeTemplateCatalogStore` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID, uuid4

from modules.studio.contract import (
    CatalogEntry,
    CatalogEvent,
    CatalogVersion,
)
from tests.contracts.core.fakes import now


# --- şablon kataloğu (SK, `hisar_ops`) ----------------------------------------------------------------------------
class FakeTemplateCatalogStore:
    """`TemplateCatalogStore`: taslak, değişmez sürümler, hedef kurumlar (kimliğe göre sıralı), işlem kaydı (yeni
    önce). `used`: kullanım sayısı (şablon → (kurum, asistan)); `tenant_map`: test kolaylığı (kısa ad → kimlik)."""

    def __init__(self, tenants: dict[str, UUID] | None = None) -> None:
        self.entries_: dict[str, CatalogEntry] = {}
        self.documents: dict[tuple[str, int], dict] = {}
        self.events: list[tuple[str, CatalogEvent]] = []
        self.tenants = dict(tenants) if tenants is not None else {"acme": uuid4(), "globex": uuid4()}
        self.used: dict[str, tuple[int, int]] = {"general-document": (2, 5)}

    async def entries(self) -> list[CatalogEntry]:
        return [self.entries_[s] for s in sorted(self.entries_)]

    async def get(self, slug: str) -> CatalogEntry | None:
        e = self.entries_.get(slug)
        if e is None:
            return None
        return replace(e, latest_document=self.documents.get((slug, e.latest_version or 0)),
                       events=tuple(ev for s, ev in reversed(self.events) if s == slug)[:50])

    async def usage(self) -> dict[str, tuple[int, int]]:
        return dict(self.used)

    async def tenant_map(self) -> dict[str, UUID]:
        return dict(self.tenants)

    async def save_draft(self, slug: str, draft: dict, event: CatalogEvent) -> None:
        at = now()
        old = self.entries_.get(slug)
        self.entries_[slug] = replace(old, draft=draft, updated_at=at) if old else CatalogEntry(
            slug, "draft", "all", draft, None, (), event.actor, at)
        self.events.append((slug, event))

    async def publish(self, slug: str, version: int, document: dict, audience, tenants: list[UUID],
                      event: CatalogEvent) -> None:
        self.documents[(slug, version)] = document
        e = self.entries_[slug]
        self.entries_[slug] = replace(e, status="published", latest_version=version, audience=audience,
                                      audience_tenants=tuple(sorted(tenants)), updated_at=now(),
                                      versions=(CatalogVersion(version, event.actor, event.at), *e.versions))
        self.events.append((slug, event))

    async def set_audience(self, slug: str, audience, tenants: list[UUID], event: CatalogEvent) -> None:
        self.entries_[slug] = replace(self.entries_[slug], audience=audience, audience_tenants=tuple(sorted(tenants)),
                                      updated_at=now())
        self.events.append((slug, event))

    async def withdraw(self, slug: str, event: CatalogEvent) -> None:
        self.entries_[slug] = replace(self.entries_[slug], status="withdrawn", updated_at=now())
        self.events.append((slug, event))
