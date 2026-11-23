"""LiteLLM takım izni iş akışı (M3 adım 5): portal-api süreç içi işçisinde, `connections.team` kuyruğu (kurum başına
sıralı). Tek adım: kurumun güncel onaylı bağlantılarından izni yazar; geçit yanıt vermezse üstel geri çekilmeyle
yeniden dener. İş yalnızca kurum kimliği taşır; hata metni DBOS'a yazılmaz."""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RETRY_OUTBOX
from hisar_core.errors import AppError
from modules.connections.contract import TEAM_CLASS, TEAM_SYNC_WORKFLOW
from modules.connections.services.mcp_service import McpService

log = logging.getLogger("hisar.connections")


@DBOS.dbos_class(class_name=TEAM_CLASS)
class TeamSyncWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur; takım izni servisi kurucuda."""

    def __init__(self, service: McpService) -> None:
        self._service = service
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_sync", **RETRY_OUTBOX, should_retry=lambda exc: isinstance(exc, AppError))
    async def _sync(self, tenant_id: str) -> bool:
        return await self._service.sync_team(UUID(tenant_id))

    @DBOS.workflow(name=TEAM_SYNC_WORKFLOW)
    async def sync_team(self, tenant_id: str) -> str:
        try:
            return "synced" if await self._sync(tenant_id) else "skipped"
        except DBOSMaxStepRetriesExceeded:
            log.warning("connections.team_sync_gave_up", extra={"tenant_id": tenant_id})
            return "failed"
