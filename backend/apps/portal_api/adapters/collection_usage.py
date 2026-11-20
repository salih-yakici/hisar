"""`CollectionUsage`'ın portal uygulaması (knowledge, YT3 K12 b): koleksiyonu kullanan asistanlar studio'nun
tablosunda; bileşim studio sözleşmesinden (`AssistantLookup`) okur, knowledge yalnızca portu bilir (B2, B7).
Taslak bağı ve yayın / test sürümlerinin bağı birlikte sayılır."""
from __future__ import annotations

from uuid import UUID

from apps.portal_api.wiring.transaction import PgTenantScope


class StudioCollectionUsage:
    def __init__(self, scope: PgTenantScope) -> None:
        self._scope = scope

    async def assistants(self, tenant_id: UUID, collection_id: UUID) -> tuple[str, ...]:
        names: list[str] = []
        async with self._scope(tenant_id) as uow:
            for a in await uow.assistants.list():
                bound = set(a.collection_ids)
                for number in {a.published_version, a.test_version} - {None}:
                    version = await uow.assistants.version(a.id, number)
                    bound |= set(version.collection_ids) if version else set()
                if collection_id in bound:
                    names.append(a.name)
        return tuple(sorted(names))
