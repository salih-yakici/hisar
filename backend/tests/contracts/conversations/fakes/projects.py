"""conversations sözleşme sahtesi: `FakeProjects` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from modules.conversations.contract import Project


class FakeProjects:
    """Kişisel projeler (göç 0128, 0131): gerçek depo gibi kurum süzgeçli; sohbet sayısı isteyenin. Silmede sahibin proje
    sohbetleri gider, başkalarınınki projesiz kalır (FK `SET NULL`). Proje sohbeti sahte konuşma kaydında `project`
    anahtarıyla."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        self._rows: dict = world.__dict__.setdefault("projects", {})
        self._shares: dict = world.__dict__.setdefault("project_shares", {})      # proje → [ProjectShare]

    def _chats(self, project_id) -> list[tuple]:
        return [(cid, e) for cid, e in self._w.conversations.items()
                if e["tenant"] == self._t and e.get("project") == project_id]

    def _view(self, e, viewer_id) -> Project:
        mine = [c for _, c in self._chats(e["project"].id) if c["user"] == viewer_id]
        return replace(e["project"], conversation_count=len(mine))

    def _mine(self, user_id):
        return [e for e in self._rows.values() if e["tenant"] == self._t and e["user"] == user_id]

    async def list(self, user_id):
        return [self._view(e, user_id) for e in sorted(self._mine(user_id), key=lambda e: e["project"].updated_at,
                                                       reverse=True)]

    async def shared(self, user_id, groups, scope, limit):
        def reached(share) -> bool:
            return share.everyone if scope == "org" else share.user_id == user_id or share.group_path in groups
        rows = [e for e in self._rows.values() if e["tenant"] == self._t and e["user"] != user_id
                and any(reached(s) for s in self._shares.get(e["project"].id, []))]
        rows.sort(key=lambda e: e["project"].updated_at, reverse=True)
        return [self._view(e, user_id) for e in rows[:limit]]

    async def lock_owner(self, user_id):
        """Bellek içi dünya tek iş parçacıklı: sıralama gerekmez."""

    async def count(self, user_id):
        return len(self._mine(user_id))

    def _row(self, project_id):
        e = self._rows.get(project_id)
        return e if e and e["tenant"] == self._t else None

    async def lock(self, project_id):
        return self._row(project_id) is not None

    async def lock_for_delete(self, project_id):
        return self._row(project_id) is not None

    async def lock_for_chat(self, project_id):
        return self._row(project_id) is not None

    async def find(self, project_id, viewer_id):
        e = self._row(project_id)
        return self._view(e, viewer_id) if e else None

    async def previews(self, project_ids, viewer_id):
        return [self._view(e, viewer_id) for p in project_ids if (e := self._row(p))]

    async def create(self, user_id, name, instructions):
        now = datetime.now(UTC)
        project = Project(uuid4(), name, instructions, 0, now, now, user_id)
        self._rows[project.id] = {"tenant": self._t, "user": user_id, "project": project}
        return project

    async def update(self, project_id, viewer_id, name, instructions, *, version, by_other):
        e = self._row(project_id)
        if e is None or e["project"].version != version:
            return None
        e["project"] = replace(e["project"], name=name, instructions=instructions, version=version + 1,
                               instructions_by_other=by_other, updated_at=datetime.now(UTC))
        return self._view(e, viewer_id)

    async def bump(self, project_id):
        e = self._rows[project_id]
        e["project"] = replace(e["project"], version=e["project"].version + 1)
        return e["project"].version

    async def conversation_ids(self, user_id, project_id):
        return [cid for cid, e in self._chats(project_id) if e["user"] == user_id]

    async def others_conversation_count(self, owner_id, project_id):
        return sum(1 for _, e in self._chats(project_id) if e["user"] != owner_id)

    async def delete(self, user_id, project_id):
        e = self._row(project_id)
        if e is None or e["user"] != user_id:
            return None
        gone = []
        for cid, chat in self._chats(project_id):
            if chat["user"] == user_id:
                gone.append(cid)
                del self._w.conversations[cid]
            else:
                chat["project"], chat["conv"] = None, replace(chat["conv"], project_id=None)
        self._shares.pop(project_id, None)
        del self._rows[project_id]
        return gone
