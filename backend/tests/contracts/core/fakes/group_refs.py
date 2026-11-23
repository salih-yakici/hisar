"""core sözleşme sahtesi: `FakeGroupRefs` (paket: `tests/contracts/core/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


def tree(g: str, path: str) -> bool:
    return g == path or g.startswith(f"{path}/")


class FakeGroupRefs:
    """GroupReferences (YT3 K6): kayıtların kullanır listesinde grup yolu ve alt yolları; sayar, temizler."""

    kind = ""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def count(self, path):
        return sum(any(tree(g, path) for g in r.allowed_groups) for r in self._records().values())

    async def sole_use(self, path):
        return sum(bool(r.allowed_groups) and all(tree(g, path) for g in r.allowed_groups)
                   for r in self._records().values())

    async def remove(self, path):
        changed = {k: replace(r, allowed_groups=tuple(g for g in r.allowed_groups if not tree(g, path)))
                   for k, r in self._records().items() if any(tree(g, path) for g in r.allowed_groups)}
        self._store(changed)
        return len(changed)

    async def granted(self, groups):
        from hisar_core.resource_access import GrantedRecord, Grants
        out = []
        for k, r in self._records().items():
            grants = Grants(*(tuple(getattr(r, c, ())) for c in
                              ("allowed_groups", "view_groups", "edit_groups", "delete_groups")))
            if set(groups) & {*grants.allowed, *grants.view, *grants.edit, *grants.delete}:
                out.append(GrantedRecord(self.kind, str(k), getattr(r, "name", str(k)), grants))
        return out
