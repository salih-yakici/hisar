"""Ayarlar › Erişim geçmişi (EG): rol ve yetki olayları, yeniden eskiye; kişi, rol, grup ve tarihe göre süzülür.
Kaynak merkezi denetim kaydı (`audit_log`); başka denetim olayı dönmez. Okuma `platform.roles.view`."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.identity import Principal
from modules.platform.domain.access_history import HISTORY_ACTIONS, HISTORY_PAGE_MAX, AccessEvent, to_event
from modules.platform.domain.roles import require_can_view, role_name
from modules.platform.ports import PlatformScope


@dataclass(frozen=True)
class AccessHistory:
    events: tuple[AccessEvent, ...]
    emails: dict[UUID, str]              # olaylardaki kişilerin e-postası (kurumdan çıkmış kişi yok)


class AccessHistoryService:
    def __init__(self, scope: PlatformScope) -> None:
        self._scope = scope

    async def list(self, actor: Principal, *, user: UUID | None = None, role: str | None = None,
                   group: str | None = None, since: datetime | None = None, before: int | None = None,
                   limit: int = 50) -> AccessHistory:
        require_can_view(actor)
        names = tuple(n for n in (role_name(role) if role else None, group.strip("/") if group else None) if n)
        async with self._scope(actor.tenant_id) as uow:
            rows = await uow.audit.history(HISTORY_ACTIONS, user=user, names=names, since=since, before=before,
                                           limit=max(1, min(limit, HISTORY_PAGE_MAX)))
            users = await uow.users.list()
        events = tuple(to_event(r) for r in rows)
        wanted = {i for e in events for i in (e.actor_id, e.target_id) if i}
        return AccessHistory(events, {u.id: u.email for u in users if u.id in wanted})
