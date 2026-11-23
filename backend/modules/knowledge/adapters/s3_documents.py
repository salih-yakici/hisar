"""ObjectStore'un S3 uygulaması (RustFS, ADR-028). ingest kullanıcısı: doküman kovasını okur / siler (sandbox
kovasının süpürmesi sandbox modülünde: `S3SandboxObjects`)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.objectstore import S3Bucket
from modules.knowledge.domain.documents.keys import OBJECT_KEY_PARTS, tenant_prefix


class S3ObjectStore:
    def __init__(self, documents: S3Bucket) -> None:
        self._docs = documents

    async def read(self, key: str) -> bytes:
        data = await self._docs.get(key)
        if data is None:
            raise FileNotFoundError(key)
        return data

    async def document_objects(self, tenant_id: UUID) -> dict[UUID, tuple[UUID, list[str]]]:
        found: dict[UUID, tuple[UUID, list[str]]] = {}
        async for obj in self._docs.list(tenant_prefix(tenant_id)):
            parts = obj.key.split("/")                          # t/<t>/c/<c>/d/<d>/v<n>
            if len(parts) != OBJECT_KEY_PARTS or parts[4] != "d":
                continue
            try:
                collection_id, document_id = UUID(parts[3]), UUID(parts[5])
            except ValueError:
                continue
            found.setdefault(document_id, (collection_id, []))[1].append(obj.key)
        return found

    async def delete(self, keys: list[str]) -> None:
        await self._docs.delete(keys)
