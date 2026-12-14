"""`GuardTablesFor`'un uygulaması: çağıranın açık transaction'ında guard tabloları (bileşimin kiracı işlemi)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from modules.guard.adapters.pg_activity import PgActivityRepository
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.adapters.pg_reader import PgGuardProfiles


class PgGuardTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.profiles = PgProfileRepository(session, tenant_id)
        self.floor = PgFloorRepository(session, tenant_id)
        self.activity = PgActivityRepository(session, tenant_id)
        self.reader = PgGuardProfiles(self.profiles, self.floor, tenant_id)     # dar okuma (studio, adım 12)
