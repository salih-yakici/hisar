"""studio sözleşme sahtesi: `FakeAssistantGroupRefs` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace

from tests.contracts.core.fakes import FakeGroupRefs, tree


class FakeAssistantGroupRefs(FakeGroupRefs):
    """Asistanın dört kademesinde (kullanır / görür / düzenler / siler) grup yolu ve alt yolları (`PgAssistantGroupRefs`
    gibi); `sole_use` yalnızca kullanır listesi; `granted` ada göre sıralı."""

    kind = "assistant"
    _TIERS = ("allowed_groups", "view_groups", "edit_groups", "delete_groups")

    def _records(self):
        return {i: a for i, (t, a) in self._w.assistants.items() if t == self._t}

    def _store(self, changed):
        self._w.assistants.update({i: (self._t, a) for i, a in changed.items()})

    def _uses(self, a, path):
        return any(tree(g, path) for t in self._TIERS for g in getattr(a, t))

    async def count(self, path):
        return sum(self._uses(a, path) for a in self._records().values())

    async def remove(self, path):
        changed = {k: replace(a, **{t: tuple(g for g in getattr(a, t) if not tree(g, path)) for t in self._TIERS})
                   for k, a in self._records().items() if self._uses(a, path)}
        self._store(changed)
        return len(changed)

    async def granted(self, groups):
        return sorted(await super().granted(groups), key=lambda r: r.name)
