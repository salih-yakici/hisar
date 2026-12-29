"""Kişisel projeler (göç 0128, KPA; paylaşım göç 0131, PPY): RLS + açık tenant_id (ANAYASA §7.1). Kendi projelerin
sahibe süzülür; `find` ve `shared` başkasının projesini de okur, yetkiye servis tek kuralla karar verir. Sohbet sayısı
her zaman isteyenin kendi sohbetleridir.

Açma kişi başına işlem kilidiyle (`pg_advisory_xact_lock`) sıralanır: eşzamanlı açmalar `projects_per_user`'ı aşamaz.
Kilit iki anahtarlı biçimdedir (sınıf, kurum:kişi özeti); web araması sınıfıyla (107001) ve tek anahtarlı kilitlerle
çakışmaz (docs/07 › Danışma kilidi ad alanı). Projeye yazma satır kilidiyle: `lock` sohbet açmanın FK kilidini
(`KEY SHARE`; cevabı kaydeden işlem `lock_for_chat` ile önceden alır) bekletmez, `lock_for_delete` bekletir."""
from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from modules.conversations.contract import Project, SharedScope

LOCK_CLASS = 110_001            # iki anahtarlı danışma kilidinin sınıfı (ADR-110); ikinci anahtar hashtext(kurum:kişi)
PREVIEW_CHARS = 1000            # kart listesinde okunan talimat; ilk satırı servis keser
_LOCK = text("SELECT pg_advisory_xact_lock(CAST(:c AS integer), hashtext(CAST(:k AS text)))")
_COLUMNS = """p.id, p.user_id, p.name, p.created_at, p.updated_at, p.version, p.instructions_by_other,
           (SELECT count(*) FROM conversations c
             WHERE c.tenant_id = p.tenant_id AND c.user_id = :u AND c.project_id = p.id) AS conversation_count"""
_SELECT = f"SELECT p.instructions, {_COLUMNS} FROM projects p WHERE p.tenant_id = :t"
_PREVIEW = f"SELECT left(p.instructions, :c) AS instructions, {_COLUMNS} FROM projects p WHERE p.tenant_id = :t"
_REACHED_BY = {
    SharedScope.SHARED: "(s.user_id = :u OR s.group_path = ANY(CAST(:g AS text[])))",
    SharedScope.ORG: "s.everyone",
}


def _project(r: Row[Any]) -> Project:
    return Project(r.id, r.name, r.instructions, r.conversation_count, r.created_at, r.updated_at, r.user_id, r.version,
                   r.instructions_by_other)


class PgProjectRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self, owner_id: UUID) -> list[Project]:
        rows = await self._s.execute(text(f"{_SELECT} AND p.user_id = :u ORDER BY p.updated_at DESC, p.id"),
                                     {"t": self._t, "u": owner_id})
        return [_project(r) for r in rows]

    async def shared(self, user_id: UUID, groups: Sequence[str], scope: SharedScope, limit: int) -> list[Project]:
        params: dict[str, object] = {"t": self._t, "u": user_id, "n": limit, "c": PREVIEW_CHARS}
        if scope is SharedScope.SHARED:
            params["g"] = [*groups]
        rows = await self._s.execute(text(f"""
            {_PREVIEW} AND p.user_id <> :u
               AND EXISTS (SELECT 1 FROM project_shares s
                            WHERE s.tenant_id = p.tenant_id AND s.project_id = p.id AND {_REACHED_BY[scope]})
             ORDER BY p.updated_at DESC, p.id LIMIT :n"""), params)
        return [_project(r) for r in rows]

    async def count(self, owner_id: UUID) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM projects WHERE tenant_id = :t AND user_id = :u"),
                                      {"t": self._t, "u": owner_id})).scalar_one()

    async def lock_owner(self, user_id: UUID) -> None:
        await self._s.execute(_LOCK, {"c": LOCK_CLASS, "k": f"{self._t}:{user_id}"})

    async def lock(self, project_id: UUID) -> bool:
        return (await self._s.execute(text(
            "SELECT 1 FROM projects WHERE tenant_id = :t AND id = :p FOR NO KEY UPDATE"),
            {"t": self._t, "p": project_id})).first() is not None

    async def lock_for_delete(self, project_id: UUID) -> bool:
        return (await self._s.execute(text("SELECT 1 FROM projects WHERE tenant_id = :t AND id = :p FOR UPDATE"),
                                      {"t": self._t, "p": project_id})).first() is not None

    async def lock_for_chat(self, project_id: UUID) -> bool:
        return (await self._s.execute(text("SELECT 1 FROM projects WHERE tenant_id = :t AND id = :p FOR KEY SHARE"),
                                      {"t": self._t, "p": project_id})).first() is not None

    async def find(self, project_id: UUID, viewer_id: UUID) -> Project | None:
        row = (await self._s.execute(text(f"{_SELECT} AND p.id = :id"),
                                     {"t": self._t, "u": viewer_id, "id": project_id})).first()
        return _project(row) if row else None

    async def previews(self, project_ids: Collection[UUID], viewer_id: UUID) -> list[Project]:
        rows = await self._s.execute(text(f"{_PREVIEW} AND p.id = ANY(CAST(:ids AS uuid[]))"),
                                     {"t": self._t, "u": viewer_id, "c": PREVIEW_CHARS, "ids": [*project_ids]})
        return [_project(r) for r in rows]

    async def create(self, owner_id: UUID, name: str, instructions: str) -> Project:
        row = (await self._s.execute(text("""
            INSERT INTO projects (tenant_id, user_id, name, instructions) VALUES (:t, :u, :n, :i)
            RETURNING id, user_id, name, instructions, created_at, updated_at, version, instructions_by_other,
                      0 AS conversation_count"""),
            {"t": self._t, "u": owner_id, "n": name, "i": instructions})).one()
        return _project(row)

    async def update(self, project_id: UUID, viewer_id: UUID, name: str, instructions: str, *, version: int,
                     by_other: bool) -> Project | None:
        changed = await affected(self._s, text("""
            UPDATE projects SET name = :n, instructions = :i, instructions_by_other = :o, version = version + 1,
                                updated_at = now()
             WHERE tenant_id = :t AND id = :id AND version = :v"""),
            {"t": self._t, "id": project_id, "n": name, "i": instructions, "o": by_other, "v": version})
        return await self.find(project_id, viewer_id) if changed else None

    async def bump(self, project_id: UUID) -> int:
        return (await self._s.execute(text(
            "UPDATE projects SET version = version + 1 WHERE tenant_id = :t AND id = :id RETURNING version"),
            {"t": self._t, "id": project_id})).scalar_one()

    async def conversation_ids(self, user_id: UUID, project_id: UUID) -> list[UUID]:
        rows = await self._s.execute(text("""
            SELECT id FROM conversations WHERE tenant_id = :t AND user_id = :u AND project_id = :p"""),
            {"t": self._t, "u": user_id, "p": project_id})
        return list(rows.scalars())

    async def others_conversation_count(self, owner_id: UUID, project_id: UUID) -> int:
        return (await self._s.execute(text("""
            SELECT count(*) FROM conversations WHERE tenant_id = :t AND user_id <> :u AND project_id = :p"""),
            {"t": self._t, "u": owner_id, "p": project_id})).scalar_one()

    async def delete(self, owner_id: UUID, project_id: UUID) -> list[UUID] | None:
        params = {"t": self._t, "u": owner_id, "id": project_id}
        gone = list((await self._s.execute(text(
            "DELETE FROM conversations WHERE tenant_id = :t AND user_id = :u AND project_id = :id RETURNING id"),
            params)).scalars())
        deleted = await affected(self._s, text(
            "DELETE FROM projects WHERE tenant_id = :t AND user_id = :u AND id = :id"), params)
        return gone if deleted else None
