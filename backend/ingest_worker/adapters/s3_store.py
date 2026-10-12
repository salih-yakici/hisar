"""ObjectStore'un S3 uygulaması (RustFS, ADR-028). ingest kullanıcısı: doküman kovasını okur / siler; sandbox
kovasında yalnızca süpürme (infra/objectstore/sandbox-sweep-policy.json)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from hisar_core.documents.keys import tenant_prefix
from hisar_core.objectstore import S3Bucket


class S3ObjectStore:
    def __init__(self, documents: S3Bucket, sandbox: S3Bucket) -> None:
        self._docs, self._sandbox = documents, sandbox

    async def read(self, key: str) -> bytes:
        data = await self._docs.get(key)
        if data is None:
            raise FileNotFoundError(key)
        return data

    async def document_objects(self, tenant_id: UUID) -> dict[UUID, tuple[UUID, list[str]]]:
        found: dict[UUID, tuple[UUID, list[str]]] = {}
        async for obj in self._docs.list(tenant_prefix(tenant_id)):
            parts = obj.key.split("/")                          # t/<t>/c/<c>/d/<d>/v<n>
            if len(parts) != 7 or parts[4] != "d":
                continue
            try:
                collection_id, document_id = UUID(parts[3]), UUID(parts[5])
            except ValueError:
                continue
            found.setdefault(document_id, (collection_id, []))[1].append(obj.key)
        return found

    async def sandbox_expired(self, prefix: str, older_than: timedelta) -> list[str]:
        cutoff = datetime.now(UTC) - older_than
        return [o.key async for o in self._sandbox.list(prefix) if o.last_modified < cutoff]

    async def delete_sandbox(self, keys: list[str]) -> None:
        await self._sandbox.delete(keys)

    async def delete(self, keys: list[str]) -> None:
        await self._docs.delete(keys)
