"""LiteLLM takım izni iş akışı (M3 adım 5): portal-api süreç içi işçisinde, `connections` kuyruğu (kurum başına
sıralı). Tek adım: kurumun güncel onaylı bağlantılarından izni yazar; geçit yanıt vermezse üstel geri çekilmeyle
yeniden dener. İş yalnızca kurum kimliği taşır; hata metni DBOS'a yazılmaz."""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.errors import AppError
from modules.connections.contract import TEAM_SYNC_WORKFLOW
from modules.connections.services.mcp_service import McpService
from modules.connections.services.provisioning import ConnectionProvisioning

log = logging.getLogger("hisar.connections")
_service: McpService | None = None
_provisioning: ConnectionProvisioning | None = None


def bind(service: McpService, provisioning: ConnectionProvisioning) -> None:
    """Süreç açılışında bağlanır (apps.portal_api.main): takım izni / olay tüketicisi ve bağlantı açma saga'sı."""
    global _service, _provisioning  # noqa: PLW0603 DZ2 taban (ADR-094)
    _service = service
    _provisioning = provisioning


def bound() -> McpService:
    if _service is None:
        raise RuntimeError("connections iş akışı bağlanmadı (apps.portal_api.main)")
    return _service


def provisioning() -> ConnectionProvisioning:
    if _provisioning is None:
        raise RuntimeError("connections iş akışı bağlanmadı (apps.portal_api.main)")
    return _provisioning


@DBOS.step(retries_allowed=True, max_attempts=6, interval_seconds=10, backoff_rate=2,
           should_retry=lambda exc: isinstance(exc, AppError))
async def _sync(tenant_id: str) -> bool:
    return await bound().sync_team(UUID(tenant_id))


@DBOS.workflow(name=TEAM_SYNC_WORKFLOW)
async def sync_team(tenant_id: str) -> str:
    try:
        return "synced" if await _sync(tenant_id) else "skipped"
    except DBOSMaxStepRetriesExceeded:
        log.warning("connections.team_sync_gave_up", extra={"tenant_id": tenant_id})
        return "failed"
