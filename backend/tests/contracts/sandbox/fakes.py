"""sandbox sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.sandbox.contract import SandboxDomain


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
