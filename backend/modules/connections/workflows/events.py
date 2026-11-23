"""connections'ın olay tüketicisi (ADR-072, KK2): kullanıcı kurumdan çıkınca geçitte onun adına saklanan bütün MCP
belirteçleri silinir. Belirteçler LiteLLM'de; silme geçidin yönetici ucuyla (takım izni iş akışıyla aynı servis).
Geçit yanıt vermezse üstel geri çekilmeyle yeniden dener; iki kez gelse de sonuç aynı. Yalnızca kimlik taşır."""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RETRY_OUTBOX
from hisar_core.errors import AppError
from modules.connections.contract import EVENTS_CLASS, ON_USER_REMOVED
from modules.connections.services.mcp_service import McpService

log = logging.getLogger("hisar.connections")


@DBOS.dbos_class(class_name=EVENTS_CLASS)
class ConnectionEvents(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur; takım izni servisi kurucuda."""

    def __init__(self, service: McpService) -> None:
        self._service = service
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_forget", **RETRY_OUTBOX, should_retry=lambda exc: isinstance(exc, AppError))
    async def _forget(self, tenant_id: str, subject: str) -> int:
        return await self._service.forget_user(UUID(tenant_id), subject)

    @DBOS.workflow(name=ON_USER_REMOVED)
    async def on_user_removed(self, tenant_id: str, subject: str) -> int:
        try:
            return await self._forget(tenant_id, subject)
        except DBOSMaxStepRetriesExceeded:
            log.warning("connections.user_tokens_gave_up", extra={"tenant_id": tenant_id})
            return -1
