from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from modules.platform.contract import DirectoryEntry, TenantStatus


class PgTenantDirectory:
    """TenantDirectory: yalnızca SECURITY DEFINER fonksiyonları (ADR-014); tablo okunmaz."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def by_org_alias(self, alias: str) -> DirectoryEntry | None:
        async with self._sessions() as s:
            row = (await s.execute(text("SELECT * FROM tenant_for_org_alias(:a)"), {"a": alias})).first()
        return DirectoryEntry(row.tenant_id, alias, TenantStatus(row.status)) if row else None

    async def tenant_for_subject(self, subject: str) -> DirectoryEntry | None:
        async with self._sessions() as s:
            row = (await s.execute(text("SELECT * FROM tenant_for_subject(:s)"), {"s": subject})).first()
        return DirectoryEntry(row.tenant_id, None, TenantStatus(row.status)) if row else None

    async def realm_slug_for_email(self, email: str) -> str | None:
        async with self._sessions() as s:
            return (await s.execute(text("SELECT tenant_for_login_email(:e)"), {"e": email})).scalar()

    async def sso_slug_for_email(self, email: str) -> str | None:
        async with self._sessions() as s:
            return (await s.execute(text("SELECT sso_tenant_for_email(:e)"), {"e": email})).scalar()

    async def signup_for_subject(self, subject: str) -> DirectoryEntry | None:
        async with self._sessions() as s:
            row = (await s.execute(text("SELECT * FROM signup_for_subject(:s)"), {"s": subject})).first()
        return DirectoryEntry(row.tenant_id, row.slug, TenantStatus(row.status)) if row else None

    async def active_count(self) -> int:
        async with self._sessions() as s:
            return (await s.execute(text("SELECT active_tenant_count()"))).scalar_one()

    async def tenant_ids(self) -> list[UUID]:
        async with self._sessions() as s:
            return list((await s.execute(text("SELECT tenant_ids()"))).scalars())

