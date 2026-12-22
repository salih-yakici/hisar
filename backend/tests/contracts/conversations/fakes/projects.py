"""conversations sözleşme sahtesi: `FakeProjects` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from modules.conversations.contract import Project


class FakeProjects:
    """Kişisel projeler (göç 0128): gerçek depo gibi kurum + kullanıcı süzgeçli; silmede projenin sohbetleri de gider
    (CASCADE). Proje sohbeti sahte konuşma kaydında `project` anahtarıyla."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        self._rows: dict = world.__dict__.setdefault("projects", {})

    def _count(self, project_id) -> int:
        return sum(1 for e in self._w.conversations.values() if e["tenant"] == self._t and e.get("project") == project_id)

    def _view(self, e) -> Project:
        return replace(e["project"], conversation_count=self._count(e["project"].id))

    def _mine(self, user_id):
        return [e for e in self._rows.values() if e["tenant"] == self._t and e["user"] == user_id]

    async def list(self, user_id):
        return [self._view(e) for e in sorted(self._mine(user_id), key=lambda e: e["project"].updated_at,
                                               reverse=True)]

    async def lock_owner(self, user_id):
        """Bellek içi dünya tek iş parçacıklı: sıralama gerekmez."""

    async def count(self, user_id):
        return len(self._mine(user_id))

    async def get(self, user_id, project_id):
        e = self._rows.get(project_id)
        return self._view(e) if e and e["tenant"] == self._t and e["user"] == user_id else None

    async def create(self, user_id, name, instructions):
        now = datetime.now(UTC)
        project = Project(uuid4(), name, instructions, 0, now, now)
        self._rows[project.id] = {"tenant": self._t, "user": user_id, "project": project}
        return project

    async def update(self, user_id, project_id, name, instructions):
        if await self.get(user_id, project_id) is None:
            return None
        e = self._rows[project_id]
        e["project"] = replace(e["project"], name=name, instructions=instructions, updated_at=datetime.now(UTC))
        return self._view(e)

    async def conversation_ids(self, user_id, project_id):
        return [cid for cid, e in self._w.conversations.items()
                if e["tenant"] == self._t and e["user"] == user_id and e.get("project") == project_id]

    async def delete(self, user_id, project_id):
        if await self.get(user_id, project_id) is None:
            return False
        for cid in await self.conversation_ids(user_id, project_id):
            del self._w.conversations[cid]
        del self._rows[project_id]
        return True
