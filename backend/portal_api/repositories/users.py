from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.identity import Role
from portal_api.domain.tenant import User

_COLUMNS = "id, tenant_id, idp_subject, email, role, groups"


def _user(row) -> User:
    return User(row.id, row.tenant_id, row.idp_subject, row.email, Role(row.role), tuple(row.groups))


class PgUserRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._tenant_id = session, tenant_id

    async def get_by_subject(self, subject: str) -> User | None:
        row = (await self._s.execute(
            text(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t AND idp_subject = :s"),
            {"t": self._tenant_id, "s": subject},
        )).first()
        return _user(row) if row else None

    async def create(self, subject: str, email: str, role: Role) -> User:
        row = (await self._s.execute(
            text(f"""INSERT INTO users (tenant_id, idp_subject, email, role)
                     VALUES (:t, :s, :e, :r) RETURNING {_COLUMNS}"""),
            {"t": self._tenant_id, "s": subject, "e": email, "r": role.value},
        )).one()
        return _user(row)

    async def with_role(self, role: Role) -> list[User]:
        rows = await self._s.execute(
            text(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t AND role = :r ORDER BY created_at"),
            {"t": self._tenant_id, "r": role.value},
        )
        return [_user(r) for r in rows]

    async def record_login(self, subject: str, email: str) -> User:
        row = (await self._s.execute(
            text(f"""
                INSERT INTO users (tenant_id, idp_subject, email, last_login_at)
                VALUES (:t, :s, :e, now())
                ON CONFLICT (tenant_id, idp_subject)
                DO UPDATE SET email = EXCLUDED.email, last_login_at = now()
                RETURNING {_COLUMNS}
            """),
            {"t": self._tenant_id, "s": subject, "e": email},
        )).one()
        return _user(row)
