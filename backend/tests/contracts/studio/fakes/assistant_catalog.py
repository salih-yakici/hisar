"""studio sözleşme sahtesi: `FakeAssistantCatalog` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from modules.harness.contract import fold_name
from modules.studio.contract import (
    ASSISTANT_SORTS,
    AssistantSummary,
    Definition,
    GeneralAssistantSettings,
    GeneralAssistantSetup,
    Skill,
    StoredAssistant,
)


@dataclass
class _Assistant:
    name: str
    draft: Definition
    links: tuple[UUID, ...] = ()
    versions: dict[int, tuple[Definition, tuple[UUID, ...], dict | None]] = field(default_factory=dict)
    published: int | None = None
    test: int | None = None
    description: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class FakeAssistantCatalog:
    """`AssistantCatalog`: taslak, yayın sürümü (`None` / sayı), test etiketi (`"test"`), kurum ayarları, yayımlı
    kurum skill'leri. Kiracılar ayrıdır."""

    def __init__(self) -> None:
        self.assistants: dict[tuple[UUID, str], _Assistant] = {}
        self.general_setups: dict[UUID, GeneralAssistantSetup] = {}       # genel asistan ayarı + bağlı koleksiyonlar
        self.instructions: dict[UUID, str] = {}
        self.skills: dict[tuple[UUID, str], Skill] = {}

    # --- kurulum (yalnızca testler) ---
    def add(self, tenant_id: UUID, slug: str, name: str, draft: Definition, links=(), versions=None,
            published=None, test=None, description=None, created_at=None, updated_at=None) -> None:
        now = datetime.now(UTC)
        self.assistants[(tenant_id, slug)] = _Assistant(name, draft, tuple(links), dict(versions or {}), published,
                                                        test, description, created_at or now, updated_at or now)

    # --- sözleşme ---
    async def get(self, tenant_id: UUID, slug: str, version: int | str | None = None) -> StoredAssistant | None:
        a = self.assistants.get((tenant_id, slug))
        if a is None:
            return None
        if version == "draft":
            return StoredAssistant(slug, a.name, a.draft, a.links, None)
        number = a.test if version == "test" else (version if isinstance(version, int) else a.published)
        if number is None or number not in a.versions:
            return None
        definition, collections, snapshot = a.versions[number]
        return StoredAssistant(slug, a.name, definition, collections, snapshot)

    def _published(self, tenant_id: UUID, name: str | None, slug: str | None) -> list[tuple[str, _Assistant]]:
        return [(s, a) for (t, s), a in self.assistants.items()
                if t == tenant_id and a.published is not None and (slug is None or s == slug)
                and (name is None or fold_name(name) in fold_name(a.name))]

    async def published(self, tenant_id: UUID, *, name: str | None = None, slug: str | None = None,
                        sort: str = "name", descending: bool = False, limit: int = 10,
                        offset: int = 0) -> list[AssistantSummary]:
        if sort not in ASSISTANT_SORTS:
            raise KeyError(sort)
        rows = sorted(self._published(tenant_id, name, slug), key=lambda r: r[0])          # eşitlikte kısa ad
        rows.sort(key=lambda r: getattr(r[1], sort), reverse=descending)
        return [AssistantSummary(s, a.name, a.description, a.published, a.created_at, a.updated_at)
                for s, a in rows[offset:offset + limit]]

    async def count_published(self, tenant_id: UUID, name: str | None = None) -> int:
        return len(self._published(tenant_id, name, None))

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        settings = (await self.general_settings(tenant_id)).settings
        return settings.enabled, settings.instructions

    async def general_settings(self, tenant_id: UUID) -> GeneralAssistantSetup:
        return self.general_setups.get(tenant_id, GeneralAssistantSetup(GeneralAssistantSettings()))

    async def tenant_instructions(self, tenant_id: UUID) -> str:
        return self.instructions.get(tenant_id, "")

    async def tenant_skills(self, tenant_id: UUID, slugs: tuple[str, ...]) -> dict[str, Skill]:
        return {s: self.skills[(tenant_id, s)] for s in slugs if (tenant_id, s) in self.skills}
