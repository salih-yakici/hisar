"""evaluation sözleşmesinin `AssistantFacts`'i studio'da (M4 adım 3, ANAYASA §15.24 kapandı): değerlendirme asistanın
bağlı koleksiyonlarını, taslak parmak izini ve ortam sürümlerini studio deposundan, çağıranın işleminde okur."""
from __future__ import annotations

from uuid import UUID

from modules.evaluation.contract import EvalAssistant
from modules.studio.contract import Definition
from modules.studio.ports import AssistantRepository


class AssistantFactsAdapter:
    def __init__(self, assistants: AssistantRepository) -> None:
        self._repo = assistants

    async def get(self, assistant_id: UUID) -> EvalAssistant | None:
        a = await self._repo.get(assistant_id)
        if a is None:
            return None
        return EvalAssistant(a.id, tuple(a.collection_ids), a.draft_fingerprint, a.test_version, a.published_version,
                             a.grants)

    async def version_fingerprint(self, assistant_id: UUID, version: int) -> str | None:
        found = await self._repo.version(assistant_id, version)
        return found.fingerprint if found else None

    async def version_definition(self, assistant_id: UUID, version: int) -> tuple[Definition, list[UUID]] | None:
        found = await self._repo.version(assistant_id, version)
        return (found.definition, list(found.collection_ids)) if found else None

    async def draft(self, assistant_id: UUID) -> tuple[Definition, list[UUID]] | None:
        a = await self._repo.get(assistant_id)
        return (a.definition, list(a.collection_ids)) if a else None
