"""conversations sözleşme sahteleri: `FakeProjectShares`, `FakeProjectGroupRefs` (paket:
`tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace

from tests.contracts.core.fakes.group_refs import tree


class FakeProjectShares:
    """Proje paylaşımları (göç 0131): proje → satırlar, eklenme sırasıyla; yalnızca kendi kurumunun projeleri."""

    def __init__(self, world, tenant_id) -> None:
        self._t = tenant_id
        self._projects: dict = world.__dict__.setdefault("projects", {})
        self._rows: dict = world.__dict__.setdefault("project_shares", {})

    async def for_projects(self, project_ids):
        return {p: list(self._rows[p]) for p in project_ids
                if self._rows.get(p) and self._projects[p]["tenant"] == self._t}

    async def add(self, project_id, share):
        self._rows.setdefault(project_id, []).append(share)

    async def remove(self, project_id, share):
        self._rows[project_id] = [s for s in self._rows.get(project_id, []) if s.subject != share.subject]


class FakeProjectGroupRefs:
    """`GroupReferences`: grup silinince paylaşım satırı gider, projenin sürümü artar; kayıt adı hiç dönmez."""

    kind = "project"

    def __init__(self, world, tenant_id) -> None:
        self._t = tenant_id
        self._projects: dict = world.__dict__.setdefault("projects", {})
        self._rows: dict = world.__dict__.setdefault("project_shares", {})

    def _touched(self, path):
        return [p for p, rows in self._rows.items() if self._projects[p]["tenant"] == self._t
                and any(s.group_path and tree(s.group_path, path) for s in rows)]

    async def count(self, path):
        return len(self._touched(path))

    async def sole_use(self, path):
        return 0

    async def remove(self, path):
        touched = self._touched(path)
        for p in touched:
            self._rows[p] = [s for s in self._rows[p] if not (s.group_path and tree(s.group_path, path))]
            row = self._projects[p]
            row["project"] = replace(row["project"], version=row["project"].version + 1)
        return len(touched)

    async def granted(self, groups):
        return []
