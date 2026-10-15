"""Sandbox kovasının süpürme yüzü (ADR-042): yalnızca listeleme ve silme. Bağlayan süreç silme yetkisi olan
kullanıcıyı verir (ingest-worker, infra/objectstore/sandbox-sweep-policy.json)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from hisar_core.objectstore import S3Bucket


class S3SandboxObjects:
    def __init__(self, bucket: S3Bucket) -> None:
        self._b = bucket

    async def expired(self, prefix: str, older_than: timedelta) -> list[str]:
        cutoff = datetime.now(UTC) - older_than
        return [o.key async for o in self._b.list(prefix) if o.last_modified < cutoff]

    async def delete(self, keys: list[str]) -> None:
        await self._b.delete(keys)
