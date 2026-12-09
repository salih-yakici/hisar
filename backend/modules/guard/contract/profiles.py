"""Koruma profillerinin dar okuması (KS, §2): studio asistan kaydında profili ve tabanın anlamsal zorunluluğunu
denetler. Uygulama çağıranın açık işleminde (bileşim aynı oturumu verir); studio sözleşmesini içe aktarmaz."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol
from uuid import UUID

from modules.guard.contract.types import Category


class GuardProfiles(Protocol):
    async def exists(self, tenant_id: UUID, profile_id: UUID) -> bool:
        """Profil bu kurumda var mı (başka kurumun profili yok sayılır)."""
        ...

    async def floor_semantic(self, tenant_id: UUID) -> frozenset[Category]:
        """Kurum tabanının girdi ya da çıktıda zorladığı (kapalı olmayan) anlamsal kategoriler."""
        ...


# Bileşimin kiracı işleminde guard tabloları (portal-api, ops-api; `modules/guard/adapters/pg_tables.py`): oturum ve
# kurum → profiller, taban, etkinlik (studio `StudioTablesFor` emsali)
GuardTablesFor = Callable[[Any, UUID], Any]
