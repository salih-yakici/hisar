"""connections sözleşme sahtesi: `FakeConnectionGroupRefs` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.core.fakes import FakeGroupRefs


class FakeConnectionGroupRefs(FakeGroupRefs):
    """Bağlantının tek kademesi (kullanır): grup yolu ve alt yolları sayılır ve temizlenir; `granted` tam eşleşme, ada
    göre sıralı (Postgres `ORDER BY name`)."""

    kind = "connection"

    def _records(self):
        return {i: c for i, (t, c) in self._w.mcp.items() if t == self._t}

    def _store(self, changed):
        self._w.mcp.update({i: (self._t, c) for i, c in changed.items()})

    async def granted(self, groups):
        return sorted(await super().granted(groups), key=lambda r: r.name)
