"""knowledge sözleşme sahtesi: `FakeCollectionGroupRefs` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace

from tests.contracts.core.fakes import FakeGroupRefs, now, tree
from tests.contracts.knowledge.fakes.collections import refresh_chunk_acl

_TIERS = ("allowed_groups", "view_groups", "edit_groups", "delete_groups")


class FakeCollectionGroupRefs(FakeGroupRefs):
    """Koleksiyonun dört kademesinde (kullanır / görür / düzenler / siler) grup yolu ve alt yolları; `sole_use` yalnızca
    kullanır listesi. Temizlenen koleksiyonun parça ACL kopyası yenilenir; `granted` ada göre sıralı."""

    kind = "collection"

    def _records(self):
        return {i: c for i, c in self._w.collections.items() if c.tenant_id == self._t}

    def _store(self, changed):
        self._w.collections.update(changed)

    @staticmethod
    def _uses(c, path):
        return any(tree(g, path) for t in _TIERS for g in getattr(c, t))

    async def count(self, path):
        return sum(self._uses(c, path) for c in self._records().values())

    async def remove(self, path):
        changed = {k: replace(c, updated_at=now(), **{t: tuple(g for g in getattr(c, t) if not tree(g, path))
                                                      for t in _TIERS})
                   for k, c in self._records().items() if self._uses(c, path)}
        self._store(changed)
        for c in changed.values():
            refresh_chunk_acl(self._w, c)
        return len(changed)

    async def granted(self, groups):
        return sorted(await super().granted(groups), key=lambda r: r.name)
