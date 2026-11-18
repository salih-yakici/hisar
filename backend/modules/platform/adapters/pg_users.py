from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.permissions import Perm, expand, permissions_for_role
from modules.platform.contract import User

_COLUMNS = "id, tenant_id, idp_subject, email, role, groups, permissions"


def _user(row) -> User:
    return User(row.id, row.tenant_id, row.idp_subject, row.email, Role(row.role), tuple(row.groups),
                frozenset(row.permissions))


class PgMemberCheck:
    """Kişi hâlâ kurumun üyesi mi (AM5, kişisel bellek): `tenant_session` ile, RLS altında."""

    def __init__(self, sessions) -> None:
        self._sessions = sessions

    async def __call__(self, tenant_id: UUID, subject: str) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await PgUserRepository(s, tenant_id).get_by_subject(subject) is not None


class PgUserRepository:
    """Üyeliğin doğruluk kaynağı (ADR-015). RLS + her sorguda açık tenant_id filtresi."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._tenant_id = session, tenant_id

    async def get(self, user_id: UUID) -> User | None:
        return await self._one(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t AND id = :id", id=user_id)

    async def get_by_subject(self, subject: str) -> User | None:
        return await self._one(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t AND idp_subject = :s", s=subject)

    async def list(self) -> list[User]:
        rows = await self._s.execute(
            text(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t ORDER BY created_at"), {"t": self._tenant_id}
        )
        return [_user(r) for r in rows]

    async def with_role(self, role: Role) -> list[User]:
        rows = await self._s.execute(
            text(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t AND role = :r ORDER BY created_at"),
            {"t": self._tenant_id, "r": role.value},
        )
        return [_user(r) for r in rows]

    async def with_permission(self, permission: Perm) -> list[User]:
        """İzni olanlar (etkin izinler genişletilmiş saklanır; onaylayıcı adayları, bildirim alıcıları)."""
        rows = await self._s.execute(
            text(f"SELECT {_COLUMNS} FROM users WHERE tenant_id = :t AND :p = ANY(permissions) ORDER BY created_at"),
            {"t": self._tenant_id, "p": permission.value},
        )
        return [_user(r) for r in rows]

    async def set_permissions(self, user_id: UUID, permissions: frozenset[str]) -> None:
        await self._s.execute(text("UPDATE users SET permissions = :p WHERE tenant_id = :t AND id = :id"),
                              {"t": self._tenant_id, "id": user_id, "p": sorted(expand(permissions))})

    async def lock_owners(self) -> int:
        rows = await self._s.execute(
            text("SELECT id FROM users WHERE tenant_id = :t AND role = 'owner' FOR UPDATE"), {"t": self._tenant_id}
        )
        return len(rows.all())

    async def create(self, subject: str, email: str, role: Role, groups: tuple[str, ...] = ()) -> User:
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(
                    text(f"""INSERT INTO users (tenant_id, idp_subject, email, role, groups, permissions)
                             VALUES (:t, :s, :e, :r, :g, :p) RETURNING {_COLUMNS}"""),
                    # İlk değer sistem rolünün varsayılanı; Keycloak'taki gerçek hâli giriş ve uzlaştırma yazar
                    {"t": self._tenant_id, "s": subject, "e": email, "r": role.value, "g": list(groups),
                     "p": sorted(permissions_for_role(role.value))},
                )).one()
        except IntegrityError as exc:
            constraint = str(exc.orig)
            if "tenant_members_pkey" in constraint or "tenant_members_email_key" in constraint:
                raise AppError("user_in_other_tenant", 409, "Bu kişi başka bir kurumun üyesi") from None
            if "users_tenant_id_email_key" in constraint or "users_tenant_id_idp_subject_key" in constraint:
                raise AppError("user_exists", 409, "Bu kullanıcı zaten kurumda") from None
            raise
        return _user(row)

    async def update(self, user_id: UUID, role: Role, groups: tuple[str, ...]) -> User:
        row = (await self._s.execute(
            text(f"""UPDATE users SET role = :r, groups = :g WHERE tenant_id = :t AND id = :id
                     RETURNING {_COLUMNS}"""),
            {"t": self._tenant_id, "id": user_id, "r": role.value, "g": list(groups)},
        )).one()
        return _user(row)

    async def set_subject(self, user_id: UUID, subject: str) -> None:
        """Kimliği kurum realm'indeki hesaba taşır (YT1: başvuru hisar realm'inde, kurum kendi realm'inde);
        tenant_members izdüşümünü tetikleyici günceller."""
        await self._s.execute(text("UPDATE users SET idp_subject = :s WHERE tenant_id = :t AND id = :id"),
                              {"t": self._tenant_id, "id": user_id, "s": subject})

    async def delete(self, user_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM users WHERE tenant_id = :t AND id = :id"),
                              {"t": self._tenant_id, "id": user_id})

    async def touch_login(self, subject: str, email: str, permissions: frozenset[str] | None = None) -> User | None:
        if permissions is None:
            return await self._one(
                f"""UPDATE users SET email = :e, last_login_at = now()
                    WHERE tenant_id = :t AND idp_subject = :s RETURNING {_COLUMNS}""",
                s=subject, e=email,
            )
        return await self._one(
            f"""UPDATE users SET email = :e, last_login_at = now(), permissions = :p
                WHERE tenant_id = :t AND idp_subject = :s RETURNING {_COLUMNS}""",
            s=subject, e=email, p=sorted(expand(permissions)),
        )

    async def _one(self, sql: str, **params) -> User | None:
        row = (await self._s.execute(text(sql), {"t": self._tenant_id, **params})).first()
        return _user(row) if row else None
