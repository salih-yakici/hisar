"""`KnowledgeTablesFor`'un uygulaması: çağıranın açık transaction'ında knowledge tabloları (portalın kiracı işlemi)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.resource_access import GroupReferences
from modules.knowledge.adapters.pg_collections import PgCollectionRepository
from modules.knowledge.adapters.pg_documents import PgDocumentRepository
from modules.knowledge.adapters.pg_group_refs import PgCollectionGroupRefs
from modules.knowledge.contract import CollectionRepository, DocumentRepository


class PgKnowledgeTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        # Sözleşmenin (`KnowledgeTables`) türleriyle: protokol öznitelikleri değişmez türlü (invariant)
        self.collections: CollectionRepository = PgCollectionRepository(session, tenant_id)
        self.documents: DocumentRepository = PgDocumentRepository(session, tenant_id)
        self.group_refs: GroupReferences = PgCollectionGroupRefs(session, tenant_id)
