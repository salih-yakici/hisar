"""Proje paylaşımları (göç 0131, PPY): RLS + açık tenant_id (ANAYASA §7.1). Satırı kimin yazabileceğine ve kişinin bu
kurumda olduğuna servis karar verir (`services/project_shares.py`)."""
from __future__ import annotations

from collections.abc import Collection
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.conversations.contract import ProjectShare, ShareLevel


class PgProjectShareRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def for_projects(self, project_ids: Collection[UUID]) -> dict[UUID, list[ProjectShare]]:
        out: dict[UUID, list[ProjectShare]] = {}
        if not project_ids:
            return out
        rows = await self._s.execute(text("""
            SELECT project_id, user_id, group_path, level FROM project_shares
             WHERE tenant_id = :t AND project_id = ANY(:p) ORDER BY created_at, id"""),
            {"t": self._t, "p": list(project_ids)})
        for r in rows:
            out.setdefault(r.project_id, []).append(ProjectShare(ShareLevel(r.level), r.user_id, r.group_path))
        return out

    async def add(self, project_id: UUID, share: ProjectShare) -> None:
        # `now()` işlem boyunca aynı: birlikte eklenenlerin sırası duvar saatiyle korunur
        await self._s.execute(text("""
            INSERT INTO project_shares (tenant_id, project_id, user_id, group_path, everyone, level, created_at)
            VALUES (:t, :p, :u, :g, :e, :l, clock_timestamp())"""),
            {"t": self._t, "p": project_id, "u": share.user_id, "g": share.group_path, "e": share.everyone,
             "l": share.level.value})

    async def remove(self, project_id: UUID, share: ProjectShare) -> None:
        await self._s.execute(text("""
            DELETE FROM project_shares
             WHERE tenant_id = :t AND project_id = :p
               AND (user_id = :u OR group_path = :g OR (everyone AND CAST(:e AS boolean)))"""),
            {"t": self._t, "p": project_id, "u": share.user_id, "g": share.group_path, "e": share.everyone})
