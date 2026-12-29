"""Kurum logosu (göç 0139, IKK): RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected

_SAVE = text("""INSERT INTO tenant_logos (tenant_id, image, sha256) VALUES (:t, :image, :sha)
                ON CONFLICT (tenant_id) DO UPDATE SET image = EXCLUDED.image, sha256 = EXCLUDED.sha256,
                  updated_at = now()""")


class PgTenantLogoRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def version(self) -> str | None:
        return (await self._s.execute(text("SELECT left(sha256, 12) FROM tenant_logos WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one_or_none()

    async def get(self) -> tuple[bytes, str] | None:
        row = (await self._s.execute(text("SELECT image, sha256 FROM tenant_logos WHERE tenant_id = :t"),
                                     {"t": self._t})).first()
        return (bytes(row.image), row.sha256) if row else None

    async def save(self, image: bytes, sha256: str) -> None:
        await self._s.execute(_SAVE, {"t": self._t, "image": image, "sha": sha256})

    async def delete(self) -> bool:
        return await affected(self._s, text("DELETE FROM tenant_logos WHERE tenant_id = :t"), {"t": self._t}) == 1
