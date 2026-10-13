"""studio sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from hisar_core.assistants import Definition
from hisar_core.skills import Skill
from modules.studio.contract import StoredAssistant


@dataclass
class _Assistant:
    name: str
    draft: Definition
    links: tuple[UUID, ...] = ()
    versions: dict[int, tuple[Definition, tuple[UUID, ...], dict | None]] = field(default_factory=dict)
    published: int | None = None
    test: int | None = None


class FakeAssistantCatalog:
    """`AssistantCatalog`: taslak, yayın sürümü (`None` / sayı), test etiketi (`"test"`), kurum ayarları, yayımlı
    kurum skill'leri. Kiracılar ayrıdır."""

    def __init__(self) -> None:
        self.assistants: dict[tuple[UUID, str], _Assistant] = {}
        self.general_settings: dict[UUID, tuple[bool, str]] = {}
        self.instructions: dict[UUID, str] = {}
        self.skills: dict[tuple[UUID, str], Skill] = {}

    # --- kurulum (yalnızca testler) ---
    def add(self, tenant_id: UUID, slug: str, name: str, draft: Definition, links=(), versions=None,
            published=None, test=None) -> None:
        self.assistants[(tenant_id, slug)] = _Assistant(name, draft, tuple(links), dict(versions or {}), published,
                                                        test)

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

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        return self.general_settings.get(tenant_id, (True, ""))

    async def tenant_instructions(self, tenant_id: UUID) -> str:
        return self.instructions.get(tenant_id, "")

    async def tenant_skills(self, tenant_id: UUID, slugs: tuple[str, ...]) -> dict[str, Skill]:
        return {s: self.skills[(tenant_id, s)] for s in slugs if (tenant_id, s) in self.skills}
