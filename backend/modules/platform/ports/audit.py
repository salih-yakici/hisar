"""Merkezi denetim kaydı (`audit_log`, docs/02): yalnızca ekleme; okuma genel bakış ve erişim geçmişi (EG) için."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from modules.platform.domain.access_history import AuditRow


class AuditLog(Protocol):
    """audit_log yalnızca ekleme (docs/02)."""

    async def append(self, action: str, resource: str | None = None, detail: dict[str, Any] | None = None,
                     actor_type: str = "system", user_id: UUID | None = None) -> None: ...

    async def recent(self, limit: int, exclude_prefixes: tuple[str, ...] = ()) -> list[tuple[str, datetime]]: ...

    async def history(self, actions: tuple[str, ...], *, user: UUID | None = None, names: tuple[str, ...] = (),
                      since: datetime | None = None, before: int | None = None, limit: int = 50) -> list[AuditRow]:
        """Erişim geçmişi (EG): yalnızca `actions`, yeniden eskiye (`id`). `user`: kayıt ya da ayrıntıdaki kişi;
        `names`: rol / grup adı kayıtta ya da `detail.via`'da; `before`: imleç (son görülen `id`)."""
        ...
