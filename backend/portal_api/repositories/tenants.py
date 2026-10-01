from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from portal_api.domain.tenant import Tenant, TenantStatus

_COLUMNS = "id, name, slug, status"


def _tenant(row) -> Tenant:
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

    async def create(self, name: str, slug: str, requested_by: str) -> Tenant:
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(
                    text(f"""INSERT INTO tenants (id, name, slug, requested_by)
                             VALUES (:t, :n, :s, :r) RETURNING {_COLUMNS}"""),
                    {"t": self._tenant_id, "n": name, "s": slug, "r": requested_by},
                )).one()
        except IntegrityError as exc:
            if "tenants_slug_key" in str(exc.orig):
                raise AppError("slug_taken", 409, "Bu kısa ad kullanımda") from None
            raise
        return _tenant(row)

    async def transition(self, allowed_from: set[TenantStatus], to: TenantStatus) -> bool:
        result = await self._s.execute(
            text("UPDATE tenants SET status = :to WHERE id = :t AND status = ANY(:allowed)"),
            {"t": self._tenant_id, "to": to.value, "allowed": [s.value for s in allowed_from]},
        )
        return result.rowcount == 1

    async def set_idp_org(self, org_id: str) -> None:
        await self._s.execute(text("UPDATE tenants SET idp_org_id = :o WHERE id = :t"),
                              {"t": self._tenant_id, "o": org_id})

    async def set_litellm_team(self, team_id: str) -> None:
        await self._s.execute(text("UPDATE tenants SET litellm_team_id = :m WHERE id = :t"),
                              {"t": self._tenant_id, "m": team_id})

    async def litellm_team(self) -> str | None:
        return (await self._s.execute(
            text("SELECT litellm_team_id FROM tenants WHERE id = :t"), {"t": self._tenant_id}
        )).scalar_one_or_none()
