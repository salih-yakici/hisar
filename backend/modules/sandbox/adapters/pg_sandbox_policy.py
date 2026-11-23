"""SandboxDomains: kurumun sandbox ağ izin listesi (göç 0046, RLS, ANAYASA §7.1)."""
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.sandbox.contract import DomainKind, InternetMode


class PgSandboxPolicy:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def list(self, tenant_id: UUID) -> tuple[str, ...]:
        """İzin listesi kipinde alan adları; açık kipte (IE) `*` ve `!` önekli engellenenler."""
        async with tenant_session(self._sessions, tenant_id) as s:
            mode = (await s.execute(text("SELECT mode FROM tenant_sandbox_internet WHERE tenant_id = :t"),
                                    {"t": tenant_id})).scalar_one_or_none() or InternetMode.ALLOWLIST
            kind = DomainKind.BLOCK if mode == InternetMode.OPEN else DomainKind.ALLOW
            rows = (await s.execute(text(
                "SELECT domain FROM tenant_sandbox_domains WHERE tenant_id = :t AND kind = :k ORDER BY domain"),
                {"t": tenant_id, "k": kind})).scalars().all()
        return ("*", *("!" + d for d in rows)) if mode == InternetMode.OPEN else tuple(rows)
