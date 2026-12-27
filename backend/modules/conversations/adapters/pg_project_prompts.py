"""Projenin hazır prompt'ları (göç 0130, PPY): RLS + açık tenant_id (ANAYASA §7.1) + her sorguda `project_id`; projedeki
yetkiyi servis denetler (`services/project_access.py`). Yazmalar proje başına sıralanır (`PgProjectRepository.lock`):
eşzamanlı eklemeler `project_prompts_max`'ı aşamaz, bu arada silinen projeye yazılmaz."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from modules.conversations.contract import ProjectPrompt

_COLUMNS = "id, name, body, created_at, updated_at, version"


def _prompt(r: Row[Any]) -> ProjectPrompt:
    return ProjectPrompt(r.id, r.name, r.body, r.created_at, r.updated_at, r.version)


class PgProjectPromptRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self, project_id: UUID) -> list[ProjectPrompt]:
        rows = await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM project_prompts WHERE tenant_id = :t AND project_id = :p
             ORDER BY created_at, id"""), {"t": self._t, "p": project_id})
        return [_prompt(r) for r in rows]

    async def count(self, project_id: UUID) -> int:
        return (await self._s.execute(text(
            "SELECT count(*) FROM project_prompts WHERE tenant_id = :t AND project_id = :p"),
            {"t": self._t, "p": project_id})).scalar_one()

    async def get(self, project_id: UUID, prompt_id: UUID) -> ProjectPrompt | None:
        row = (await self._s.execute(text(f"""
            SELECT {_COLUMNS} FROM project_prompts WHERE tenant_id = :t AND project_id = :p AND id = :id"""),
            {"t": self._t, "p": project_id, "id": prompt_id})).first()
        return _prompt(row) if row else None

    async def create(self, project_id: UUID, name: str, body: str) -> ProjectPrompt:
        row = (await self._s.execute(text(f"""
            INSERT INTO project_prompts (tenant_id, project_id, name, body) VALUES (:t, :p, :n, :b)
            RETURNING {_COLUMNS}"""), {"t": self._t, "p": project_id, "n": name, "b": body})).one()
        return _prompt(row)

    async def update(self, project_id: UUID, prompt_id: UUID, name: str, body: str, *,
                     version: int) -> ProjectPrompt | None:
        row = (await self._s.execute(text(f"""
            UPDATE project_prompts SET name = :n, body = :b, version = version + 1, updated_at = now()
             WHERE tenant_id = :t AND project_id = :p AND id = :id AND version = :v RETURNING {_COLUMNS}"""),
            {"t": self._t, "p": project_id, "id": prompt_id, "n": name, "b": body, "v": version})).first()
        return _prompt(row) if row else None

    async def delete(self, project_id: UUID, prompt_id: UUID) -> bool:
        return bool(await affected(self._s, text(
            "DELETE FROM project_prompts WHERE tenant_id = :t AND project_id = :p AND id = :id"),
            {"t": self._t, "p": project_id, "id": prompt_id}))
