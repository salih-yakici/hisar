"""Kurumun sandbox ağ izin listesi (göç 0046): RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from portal_api.domain.sandbox_domains import SandboxDomain

_COLS = "id, domain, note, created_by, created_at"


class PgSandboxDomainRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[SandboxDomain]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM tenant_sandbox_domains WHERE tenant_id = :t "
                                          "ORDER BY domain"), {"t": self._t})
        return [SandboxDomain(r.id, r.domain, r.note, r.created_by, r.created_at) for r in rows]

    async def add(self, domain: str, note: str | None, actor: str) -> SandboxDomain:
        try:
            async with self._s.begin_nested():
                r = (await self._s.execute(text(f"""
                    INSERT INTO tenant_sandbox_domains (tenant_id, domain, note, created_by)
                    VALUES (:t, :d, :n, :by) RETURNING {_COLS}"""),
                    {"t": self._t, "d": domain, "n": note, "by": actor})).one()
        except IntegrityError:
            raise AppError("sandbox_domain_exists", 409, "Bu alan adı listede zaten var") from None
        return SandboxDomain(r.id, r.domain, r.note, r.created_by, r.created_at)

    async def delete(self, domain_id: UUID) -> str | None:
        return (await self._s.execute(text("""
            DELETE FROM tenant_sandbox_domains WHERE tenant_id = :t AND id = :i RETURNING domain"""),
            {"t": self._t, "i": domain_id})).scalar_one_or_none()
