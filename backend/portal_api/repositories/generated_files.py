"""Üretilen dosyalar (göç 0038, ADR-042): RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.generated_file import GeneratedFile


class PgGeneratedFileRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self, file_id: UUID) -> GeneratedFile | None:
        row = (await self._s.execute(text("""
            SELECT id, user_subject, assistant_slug, name, size, content_type, object_key, created_at, expires_at
              FROM generated_files WHERE tenant_id = :t AND id = :id"""), {"t": self._t, "id": file_id})).first()
        return GeneratedFile(row.id, row.user_subject, row.assistant_slug, row.name, row.size, row.content_type,
                             row.object_key, row.created_at, row.expires_at) if row else None
