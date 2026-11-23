"""sandbox sözleşme sahtesi: `FakeSandboxPolicy` (paket: `tests/contracts/sandbox/fakes/__init__.py`)."""
from __future__ import annotations

from uuid import UUID


class FakeSandboxPolicy:
    """`SandboxPolicy`: kurumun izin listesi, kararlı sırayla; kayıt yoksa boş; açık kipte `*` + `!` engeller."""

    def __init__(self) -> None:
        self.domains: dict[UUID, set[str]] = {}
        self.blocked: dict[UUID, set[str]] = {}
        self.open: set[UUID] = set()                            # IE: açık kipteki kurumlar

    async def list(self, tenant_id: UUID) -> tuple[str, ...]:
        if tenant_id in self.open:
            return ("*", *("!" + d for d in sorted(self.blocked.get(tenant_id, ()))))
        return tuple(sorted(self.domains.get(tenant_id, ())))
