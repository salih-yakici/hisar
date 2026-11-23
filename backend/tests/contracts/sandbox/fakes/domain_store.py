"""sandbox sözleşme sahtesi: `FakeDomainStore` (paket: `tests/contracts/sandbox/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.sandbox.contract import (
    SandboxDomain,
)


class FakeDomainStore:
    """`DomainStore` (modules/sandbox/ports.py): bellek içi; tekillik kurum içinde, denetim kaydı `audit`'te."""

    def __init__(self) -> None:
        self.rows: dict[UUID, tuple[UUID, SandboxDomain]] = {}
        self.audit: list[tuple[UUID, str, str]] = []           # (kurum, eylem, alan adı)
        self.modes: dict[UUID, str] = {}

    async def list(self, tenant_id):
        return sorted((d for t, d in self.rows.values() if t == tenant_id), key=lambda d: (d.kind, d.domain))

    async def add(self, tenant_id, domain, note, actor, kind="allow"):
        if any(t == tenant_id and d.domain == domain and d.kind == kind for t, d in self.rows.values()):
            raise AppError("sandbox_domain_exists", 409, "Bu alan adı listede zaten var")
        row = SandboxDomain(uuid4(), domain, note, actor, datetime.now(UTC), kind)
        self.rows[row.id] = (tenant_id, row)
        self.audit.append((tenant_id, "sandbox_domain.added", domain))
        return row

    async def add_many(self, tenant_id, domains, note, actor, kind="allow"):
        added = []
        for domain in domains:
            try:
                added.append(await self.add(tenant_id, domain, note, actor, kind))
            except AppError:
                continue
        return added

    async def delete(self, tenant_id, domain_id, actor):
        entry = self.rows.get(domain_id)
        if entry is None or entry[0] != tenant_id:
            return None
        del self.rows[domain_id]
        self.audit.append((tenant_id, "sandbox_domain.removed", entry[1].domain))
        return entry[1].domain

    async def mode(self, tenant_id):
        return self.modes.get(tenant_id, "allowlist")

    async def set_mode(self, tenant_id, mode, actor):
        before = self.modes.get(tenant_id, "allowlist")
        self.modes[tenant_id] = mode
        if before != mode:
            self.audit.append((tenant_id, "sandbox.internet_mode_changed", f"{before}->{mode}"))
        return before
