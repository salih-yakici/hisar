"""platform sözleşmesi (ANAYASA §2, B2; HS): diğer modüllerin platforma dayandığı TEK yüzey.

Kiracı kısıtları, kiracı bağlantısı (durum, LiteLLM takımı), kiracı listesi ve denetim kaydı. Denetim kaydı
çağıranın açık transaction'ında yazılır (işlem geri alınırsa kayıt da yoktur); modüller `audit_log`'a doğrudan yazmaz.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol
from uuid import UUID

from hisar_core.limits import Limit


class TenantLimits(Protocol):
    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        """Kiracının etkin kısıt değeri (kiracı değeri ?? platform varsayılanı)."""
        ...

    async def effective(self, tenant_id: UUID) -> Mapping[Limit, int]: ...


class TenantGuard(Protocol):
    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        """(durum, litellm_team_id) ya da kiracı yoksa None."""
        ...


class TenantDirectory(Protocol):
    async def tenant_ids(self) -> list[UUID]:
        """Verisi olabilecek kiracılar (yalnızca kimlik; tarama her kiracının kendi RLS bağlamında)."""
        ...


class AuditLog(Protocol):
    """Yalnızca ekler; içerik yazılmaz (ANAYASA §7.7), ayrıntıda kimlik ve sayı."""

    async def append(self, action: str, resource: str | None = None, detail: dict[str, Any] | None = None,
                     actor_type: str = "system", user_id: UUID | None = None) -> None: ...


# (açık transaction, kiracı) → AuditLog. Transaction çağıranın veritabanı oturumudur (tür sözleşmede açık değil:
# sözleşme çerçeve bilmez); kayıt işlemle birlikte yazılır ya da geri alınır.
AuditLogFor = Callable[[Any, UUID], AuditLog]
