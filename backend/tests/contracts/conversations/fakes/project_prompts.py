"""conversations sözleşme sahtesi: `FakeProjectPrompts` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from modules.conversations.contract import ProjectPrompt


class FakeProjectPrompts:
    """Hazır prompt'lar (göç 0130): gerçek depo gibi kurum + proje süzgeçli; projesi silinen prompt görünmez
    (CASCADE)."""

    def __init__(self, world, tenant_id) -> None:
        self._t = tenant_id
        self._projects: dict = world.__dict__.setdefault("projects", {})
        self._rows: dict = world.__dict__.setdefault("project_prompts", {})

    async def lock_project(self, project_id):
        """Bellek içi dünya tek iş parçacıklı: sıralama gerekmez."""
        e = self._projects.get(project_id)
        return e is not None and e["tenant"] == self._t

    async def list(self, project_id):
        if not await self.lock_project(project_id):
            return []
        return [e["prompt"] for e in self._rows.values() if (e["tenant"], e["project"]) == (self._t, project_id)]

    async def count(self, project_id):
        return len(await self.list(project_id))

    async def get(self, project_id, prompt_id):
        return next((p for p in await self.list(project_id) if p.id == prompt_id), None)

    async def create(self, project_id, name, body):
        now = datetime.now(UTC)
        prompt = ProjectPrompt(uuid4(), name, body, now, now)
        self._rows[prompt.id] = {"tenant": self._t, "project": project_id, "prompt": prompt}
        return prompt

    async def update(self, project_id, prompt_id, name, body):
        current = await self.get(project_id, prompt_id)
        if current is None:
            return None
        updated = replace(current, name=name, body=body, updated_at=datetime.now(UTC))
        self._rows[prompt_id]["prompt"] = updated
        return updated

    async def delete(self, project_id, prompt_id):
        if await self.get(project_id, prompt_id) is None:
            return False
        del self._rows[prompt_id]
        return True
