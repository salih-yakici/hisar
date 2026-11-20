"""`KnowledgeTablesFor`'un uygulaması: çağıranın açık transaction'ında knowledge tabloları (portalın kiracı işlemi)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from modules.knowledge.adapters.pg_collections import PgCollectionRepository
from modules.knowledge.adapters.pg_documents import PgDocumentRepository
from modules.knowledge.adapters.pg_group_refs import PgCollectionGroupRefs


class PgKnowledgeTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.collections = PgCollectionRepository(session, tenant_id)
        self.documents = PgDocumentRepository(session, tenant_id)
        self.group_refs = PgCollectionGroupRefs(session, tenant_id)
