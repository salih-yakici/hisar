"""Kişisel projeler (göç 0128, KPA): RLS + açık tenant_id (ANAYASA §7.1) + her sorguda `user_id` (sahibi)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from modules.conversations.contract import Project

_SELECT = """
    SELECT p.id, p.name, p.instructions, p.created_at, p.updated_at,
           (SELECT count(*) FROM conversations c
             WHERE c.tenant_id = p.tenant_id AND c.user_id = p.user_id AND c.project_id = p.id) AS conversation_count
      FROM projects p
     WHERE p.tenant_id = :t AND p.user_id = :u"""


def _project(r: Row[Any]) -> Project:
    return Project(r.id, r.name, r.instructions, r.conversation_count, r.created_at, r.updated_at)


class PgProjectRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self, user_id: UUID) -> list[Project]:
        rows = await self._s.execute(text(f"{_SELECT} ORDER BY p.updated_at DESC, p.id"), {"t": self._t, "u": user_id})
        return [_project(r) for r in rows]

    async def count(self, user_id: UUID) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM projects WHERE tenant_id = :t AND user_id = :u"),
                                      {"t": self._t, "u": user_id})).scalar_one()

    async def get(self, user_id: UUID, project_id: UUID) -> Project | None:
        row = (await self._s.execute(text(f"{_SELECT} AND p.id = :id"),
                                     {"t": self._t, "u": user_id, "id": project_id})).first()
        return _project(row) if row else None

    async def create(self, user_id: UUID, name: str, instructions: str) -> Project:
        row = (await self._s.execute(text("""
            INSERT INTO projects (tenant_id, user_id, name, instructions) VALUES (:t, :u, :n, :i)
            RETURNING id, name, instructions, created_at, updated_at, 0 AS conversation_count"""),
            {"t": self._t, "u": user_id, "n": name, "i": instructions})).one()
        return _project(row)

    async def update(self, user_id: UUID, project_id: UUID, name: str, instructions: str) -> Project | None:
        changed = await affected(self._s, text("""
            UPDATE projects SET name = :n, instructions = :i, updated_at = now()
             WHERE tenant_id = :t AND user_id = :u AND id = :id"""),
            {"t": self._t, "u": user_id, "id": project_id, "n": name, "i": instructions})
        return await self.get(user_id, project_id) if changed else None

    async def conversation_ids(self, user_id: UUID, project_id: UUID) -> list[UUID]:
        rows = await self._s.execute(text("""
            SELECT id FROM conversations WHERE tenant_id = :t AND user_id = :u AND project_id = :p"""),
            {"t": self._t, "u": user_id, "p": project_id})
        return list(rows.scalars())

    async def delete(self, user_id: UUID, project_id: UUID) -> bool:
        return bool(await affected(self._s, text(
            "DELETE FROM projects WHERE tenant_id = :t AND user_id = :u AND id = :id"),
            {"t": self._t, "u": user_id, "id": project_id}))
