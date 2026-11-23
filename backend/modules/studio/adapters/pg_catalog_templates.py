"""Kurumun gördüğü operatör şablonları (SK, göç 0071): yayındaki son sürüm; hedef herkes ya da bu kurum (hedef
satırı RLS'le yalnızca kurumun kendisi). Yalnızca okur — yazan operatör (ops-api, `hisar_ops`)."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PgCatalogTemplateReader:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def published(self) -> list[tuple[dict[str, Any], int, datetime]]:
        """(son sürümün belgesi, sürüm, yayım zamanı)."""
        rows = await self._s.execute(text("""
            SELECT v.document, v.version, v.published_at
              FROM catalog_templates t
              JOIN catalog_template_versions v ON v.slug = t.slug AND v.version = t.latest_version
             WHERE t.status = 'published'
               AND (t.audience = 'all' OR EXISTS (
                     SELECT 1 FROM catalog_template_audience a WHERE a.slug = t.slug AND a.tenant_id = :t))
             ORDER BY t.slug"""), {"t": self._t})
        return [(r.document, r.version, r.published_at) for r in rows]
