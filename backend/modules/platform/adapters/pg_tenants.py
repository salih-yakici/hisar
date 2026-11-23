from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.config import get_settings
from hisar_core.db import affected
from hisar_core.errors import AppError
from modules.platform.contract import Tenant, TenantStatus
from modules.platform.domain.tenant import rejected_slug

_COLUMNS = "id, name, slug, status"


def _tenant(row: Row[Any]) -> Tenant:
    return Tenant(row.id, row.name, row.slug, TenantStatus(row.status))


class PgTenantRepository:
    """Kapsamın kiracısı dışında satır göremez (RLS) ve sorgular yine de id ile filtreli."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._tenant_id = session, tenant_id

    async def get(self) -> Tenant | None:
        row = (await self._s.execute(
            text(f"SELECT {_COLUMNS} FROM tenants WHERE id = :t"), {"t": self._tenant_id}
        )).first()
        return _tenant(row) if row else None

    async def create(self, name: str, slug: str, requested_by: str, requester_email: str | None = None) -> Tenant:
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(
                    text(f"""INSERT INTO tenants (id, name, slug, requested_by, requester_email)
                             VALUES (:t, :n, :s, :r, :e) RETURNING {_COLUMNS}"""),
                    {"t": self._tenant_id, "n": name, "s": slug, "r": requested_by, "e": requester_email},
                )).one()
        except IntegrityError as exc:
            if "tenants_slug_key" in str(exc.orig):
                raise AppError("slug_taken", 409, "Bu kısa ad kullanımda") from None
            if "tenants_one_open_application" in str(exc.orig):   # eşzamanlı ikinci başvuru
                raise AppError("signup_pending", 409, "Bekleyen bir başvurun var") from None
            raise
        return _tenant(row)

    async def transition(self, allowed_from: set[TenantStatus], to: TenantStatus) -> bool:
        result = await affected(self._s,
            text("UPDATE tenants SET status = :to WHERE id = :t AND status = ANY(:allowed)"),
            {"t": self._tenant_id, "to": to.value, "allowed": [s.value for s in allowed_from]},
        )
        return result == 1

    async def release_slug(self) -> None:
        tenant = await self.get()
        if tenant is not None:
            await self._s.execute(text("UPDATE tenants SET slug = :s WHERE id = :t"),
                                  {"t": self._tenant_id, "s": rejected_slug(tenant.slug, self._tenant_id)})

    async def set_litellm_team(self, team_id: str) -> None:
        await self._s.execute(text("UPDATE tenants SET litellm_team_id = :m WHERE id = :t"),
                              {"t": self._tenant_id, "m": team_id})

    async def timezone(self) -> str:
        """Kurumun dilimi; boşsa kurulum varsayılanı (`Settings.default_timezone`)."""
        stored = (await self._s.execute(text("SELECT timezone FROM tenants WHERE id = :t"),
                                        {"t": self._tenant_id})).scalar_one_or_none()
        return stored or get_settings().default_timezone

    async def set_timezone(self, name: str | None) -> None:
        await self._s.execute(text("UPDATE tenants SET timezone = :z WHERE id = :t"),
                              {"t": self._tenant_id, "z": name})

    async def litellm_team(self) -> str | None:
        return (await self._s.execute(
            text("SELECT litellm_team_id FROM tenants WHERE id = :t"), {"t": self._tenant_id}
        )).scalar_one_or_none()
