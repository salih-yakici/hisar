"""FileStore: nesne deposu (agent-files kullanıcısı) + generated_files tablosu (RLS, ANAYASA §7.1). Göç 0038."""
from __future__ import annotations

import asyncio
import io
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from minio import Minio
from minio.error import S3Error
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_service.ports import GeneratedFile
from hisar_core.db import tenant_session


def attachment_prefix(tenant_id: UUID) -> str:
    return f"attachments/{tenant_id}/"


def workspace_key(tenant_id: UUID, workspace: UUID) -> str:
    """Kalıcı çalışma alanı (ADR-053): kiracı önekli; süpürücü yaşına göre siler."""
    return f"workspaces/{tenant_id}/{workspace}.tgz"


class MinioFileStore:
    def __init__(self, client: Minio, bucket: str, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._c, self._bucket, self._sessions = client, bucket, sessions

    async def read_attachment(self, tenant_id: UUID, key: str) -> bytes | None:
        if not key.startswith(attachment_prefix(tenant_id)) or ".." in key:
            return None                                  # başka kiracının öneki: hiç sorulmaz

        def _read() -> bytes | None:
            try:
                r = self._c.get_object(self._bucket, key)
            except S3Error:
                return None
            try:
                return r.read()
            finally:
                r.close()
                r.release_conn()
        return await asyncio.to_thread(_read)

    async def save_generated(self, tenant_id: UUID, user: str, assistant_slug: str, name: str, data: bytes,
                             content_type: str, ttl_days: int, run_id: UUID | None = None) -> GeneratedFile:
        file_id = uuid4()
        key = f"generated/{tenant_id}/{file_id}"
        await asyncio.to_thread(self._c.put_object, self._bucket, key, io.BytesIO(data), len(data),
                                content_type=content_type)
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                INSERT INTO generated_files (tenant_id, id, user_subject, assistant_slug, name, size, content_type,
                                             object_key, expires_at, run_id)
                VALUES (:t, :id, :u, :a, :n, :sz, :ct, :k, :exp, :run)"""),
                {"t": tenant_id, "id": file_id, "u": user, "a": assistant_slug, "n": name, "sz": len(data),
                 "ct": content_type, "k": key, "exp": datetime.now(UTC) + timedelta(days=ttl_days), "run": run_id})
            await s.execute(text("""
                INSERT INTO audit_log (tenant_id, actor_type, action, resource, detail)
                VALUES (:t, 'system', 'file.generated', :r, CAST(:d AS jsonb))"""),
                {"t": tenant_id, "r": str(file_id),
                 "d": json.dumps({"size": len(data), "assistant": assistant_slug, "by": user})})
        return GeneratedFile(file_id, name, len(data), content_type)

    async def load_workspace(self, tenant_id: UUID, workspace: UUID, max_age_s: int) -> bytes | None:
        key = workspace_key(tenant_id, workspace)

        def _read() -> bytes | None:
            try:
                stat = self._c.stat_object(self._bucket, key)
                if stat.last_modified is None or datetime.now(UTC) - stat.last_modified > timedelta(
                        seconds=max_age_s):
                    return None                          # süresi doldu: süpürücü siler
                r = self._c.get_object(self._bucket, key)
            except S3Error:
                return None
            try:
                return r.read()
            finally:
                r.close()
                r.release_conn()
        return await asyncio.to_thread(_read)

    async def save_workspace(self, tenant_id: UUID, workspace: UUID, data: bytes) -> None:
        await asyncio.to_thread(self._c.put_object, self._bucket, workspace_key(tenant_id, workspace),
                                io.BytesIO(data), len(data), content_type="application/gzip")

    async def read_generated(self, key: str) -> bytes | None:
        """Çalıştırma API'sinde indirme (ADR-046): yalnızca generated/ öneki (agent-files politikası)."""
        if not key.startswith("generated/") or ".." in key:
            return None

        def _read() -> bytes | None:
            try:
                r = self._c.get_object(self._bucket, key)
            except S3Error:
                return None
            try:
                return r.read()
            finally:
                r.close()
                r.release_conn()
        return await asyncio.to_thread(_read)
