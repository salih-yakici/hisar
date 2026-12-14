"""`GuardProfileReferences`'in Postgres uygulaması (KS): taslak tanımı (`assistants.definition`) ya da yayındaki
sürümü (`assistant_versions`, `published_version`) koruma profilini kullanan asistanlar. RLS + açık tenant_id (§7.1)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PgGuardProfileRefs:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def count(self, profile_id: UUID) -> int:
        return (await self._s.execute(text("""
            SELECT count(*) FROM assistants a
              LEFT JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
                                            AND v.version = a.published_version
             WHERE a.tenant_id = :t
               AND (a.definition->>'guard_profile' = :p OR v.definition->>'guard_profile' = :p)"""),
            {"t": self._t, "p": str(profile_id)})).scalar_one()

    async def profile_ids(self) -> set[UUID]:
        rows = await self._s.execute(text("""
            SELECT a.definition->>'guard_profile' FROM assistants a
             WHERE a.tenant_id = :t AND a.definition ? 'guard_profile'
            UNION
            SELECT v.definition->>'guard_profile' FROM assistants a
              JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
                                       AND v.version = a.published_version
             WHERE a.tenant_id = :t AND v.definition ? 'guard_profile'"""), {"t": self._t})
        out: set[UUID] = set()
        for (raw,) in rows:
            try:
                out.add(UUID(str(raw)))
            except ValueError:
                continue                    # biçimsiz değer kayıt yolunda reddedilir; sayılmaz
        return out
