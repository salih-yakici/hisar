"""`DomainStore` uygulaması (göç 0046; M1 adım 2): RLS + açık tenant_id (ANAYASA §7.1); ekleme ve silme denetim
kaydıyla aynı transaction'da (platform `AuditLogFor`)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.platform.contract import AuditLogFor
from modules.sandbox.contract import DomainKind, InternetMode, SandboxDomain

_COLS = "id, domain, note, created_by, created_at, kind"


def _row(r: Row[Any]) -> SandboxDomain:
    return SandboxDomain(r.id, r.domain, r.note, r.created_by, r.created_at, DomainKind(r.kind))


class PgDomainStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    async def list(self, tenant_id: UUID) -> list[SandboxDomain]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"SELECT {_COLS} FROM tenant_sandbox_domains WHERE tenant_id = :t "
                                        "ORDER BY kind, domain"), {"t": tenant_id})
            return [_row(r) for r in rows]

    async def add(self, tenant_id: UUID, domain: str, note: str | None, actor: str,
                  kind: str = "allow") -> SandboxDomain:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                row = (await s.execute(text(f"""
                    INSERT INTO tenant_sandbox_domains (tenant_id, domain, note, created_by, kind)
                    VALUES (:t, :d, :n, :by, :k) RETURNING {_COLS}"""),
                    {"t": tenant_id, "d": domain, "n": note, "by": actor, "k": kind})).one()
                await self._audit(s, tenant_id).append("sandbox_domain.added", resource=str(row.id),
                                                       actor_type="user",
                                                       detail={"by": actor, "domain": domain, "kind": kind})
        except IntegrityError:
            raise AppError("sandbox_domain_exists", 409, "Bu alan adı listede zaten var") from None
        return _row(row)

    async def add_many(self, tenant_id: UUID, domains: list[str], note: str | None, actor: str,
                       kind: str = "allow") -> list[SandboxDomain]:
        added: list[SandboxDomain] = []
        async with tenant_session(self._sessions, tenant_id) as s:
            for domain in domains:
                row = (await s.execute(text(f"""
                    INSERT INTO tenant_sandbox_domains (tenant_id, domain, note, created_by, kind)
                    VALUES (:t, :d, :n, :by, :k) ON CONFLICT (tenant_id, kind, domain) DO NOTHING
                    RETURNING {_COLS}"""),
                    {"t": tenant_id, "d": domain, "n": note, "by": actor, "k": kind})).one_or_none()
                if row is None:
                    continue
                await self._audit(s, tenant_id).append("sandbox_domain.added", resource=str(row.id),
                                                       actor_type="user",
                                                       detail={"by": actor, "domain": domain, "kind": kind})
                added.append(_row(row))
        return added

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> str | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            removed = (await s.execute(text("""
                DELETE FROM tenant_sandbox_domains WHERE tenant_id = :t AND id = :i RETURNING domain"""),
                {"t": tenant_id, "i": domain_id})).scalar_one_or_none()
            if removed is not None:
                await self._audit(s, tenant_id).append("sandbox_domain.removed", resource=str(domain_id),
                                                       actor_type="user", detail={"by": actor, "domain": removed})
        return removed

    async def mode(self, tenant_id: UUID) -> InternetMode:
        async with tenant_session(self._sessions, tenant_id) as s:
            mode = (await s.execute(text("SELECT mode FROM tenant_sandbox_internet WHERE tenant_id = :t"),
                                    {"t": tenant_id})).scalar_one_or_none()
        return InternetMode(mode or InternetMode.ALLOWLIST)

    async def set_mode(self, tenant_id: UUID, mode: InternetMode, actor: str) -> InternetMode:
        async with tenant_session(self._sessions, tenant_id) as s:
            before = (await s.execute(text("SELECT mode FROM tenant_sandbox_internet WHERE tenant_id = :t FOR UPDATE"),
                                      {"t": tenant_id})).scalar_one_or_none() or InternetMode.ALLOWLIST
            await s.execute(text("""
                INSERT INTO tenant_sandbox_internet (tenant_id, mode, updated_by) VALUES (:t, :m, :by)
                ON CONFLICT (tenant_id) DO UPDATE SET mode = :m, updated_by = :by, updated_at = now()"""),
                {"t": tenant_id, "m": mode, "by": actor})
            if before != mode:
                await self._audit(s, tenant_id).append("sandbox.internet_mode_changed", resource=str(tenant_id),
                                                       actor_type="user",
                                                       detail={"by": actor, "from": before, "to": mode})
        return InternetMode(before)
