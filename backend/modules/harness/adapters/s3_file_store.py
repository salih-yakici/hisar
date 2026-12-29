"""FileStore: nesne deposu (agent-files kullanıcısı) + generated_files tablosu (RLS, ANAYASA §7.1). Göç 0038."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.objectstore import S3Bucket, StorageError
from modules.harness.ports import GeneratedFile
from modules.platform.contract import AuditLogFor
from modules.sandbox.contract import workspace_key


def attachment_prefix(tenant_id: UUID) -> str:
    return f"attachments/{tenant_id}/"


class S3FileStore:
    def __init__(self, bucket: S3Bucket, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._b, self._sessions, self._audit = bucket, sessions, audit   # denetim kaydı platform sözleşmesiyle

    async def aclose(self) -> None:
        await self._b.aclose()

    async def read_attachment(self, tenant_id: UUID, key: str) -> bytes | None:
        if not key.startswith(attachment_prefix(tenant_id)) or ".." in key:
            return None                                  # başka kiracının öneki: hiç sorulmaz
        return await self._b.get(key)

    async def save_generated(self, tenant_id: UUID, user: str, assistant_slug: str, name: str, data: bytes,
                             content_type: str, ttl_days: int, run_id: UUID | None = None) -> GeneratedFile:
        file_id = uuid4()
        key = f"generated/{tenant_id}/{file_id}"
        await self._b.put(key, data, content_type)
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                INSERT INTO generated_files (tenant_id, id, user_subject, assistant_slug, name, size, content_type,
                                             object_key, expires_at, run_id)
                VALUES (:t, :id, :u, :a, :n, :sz, :ct, :k, :exp, :run)"""),
                {"t": tenant_id, "id": file_id, "u": user, "a": assistant_slug, "n": name, "sz": len(data),
                 "ct": content_type, "k": key, "exp": datetime.now(UTC) + timedelta(days=ttl_days), "run": run_id})
            await self._audit(s, tenant_id).append("file.generated", str(file_id),
                                                   {"size": len(data), "assistant": assistant_slug, "by": user})
        return GeneratedFile(file_id, name, len(data), content_type)

    async def run_files(self, tenant_id: UUID, run_id: UUID) -> list[GeneratedFile]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text("""
                SELECT id, name, size, content_type FROM generated_files
                 WHERE tenant_id = :t AND run_id = :r AND expires_at > now() ORDER BY created_at, id"""),
                {"t": tenant_id, "r": run_id})
            return [GeneratedFile(row.id, row.name, row.size, row.content_type) for row in rows]

    async def read_generated(self, key: str) -> bytes | None:
        """Çalıştırma API'sinde indirme (ADR-046): yalnızca generated/ öneki (agent-files politikası)."""
        if not key.startswith("generated/") or ".." in key:
            return None
        return await self._b.get(key)

    async def read_workspace(self, tenant_id: UUID, conversation_id: UUID) -> bytes | None:
        try:
            return await self._b.get(workspace_key(tenant_id, conversation_id))
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def save_workspace(self, tenant_id: UUID, conversation_id: UUID, data: bytes) -> None:
        try:
            await self._b.put(workspace_key(tenant_id, conversation_id), data, "application/gzip")
        except StorageError as exc:
            raise _unavailable(exc) from exc


def _unavailable(exc: StorageError) -> AppError:
    return AppError("storage_unavailable", 502, f"Depolama hatası: {exc.code}")
