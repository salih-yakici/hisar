"""connections'ın olay tüketicisi (ADR-072, KK2): kullanıcı kurumdan çıkınca geçitte onun adına saklanan bütün MCP
belirteçleri silinir. Belirteçler LiteLLM'de; silme geçidin yönetici ucuyla (takım izni iş akışıyla aynı servis).
Geçit yanıt vermezse üstel geri çekilmeyle yeniden dener; iki kez gelse de sonuç aynı. Yalnızca kimlik taşır."""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.errors import AppError
from modules.connections.contract import ON_USER_REMOVED
from modules.connections.workflows import team

log = logging.getLogger("hisar.connections")


@DBOS.step(retries_allowed=True, max_attempts=6, interval_seconds=10, backoff_rate=2,
           should_retry=lambda exc: isinstance(exc, AppError))
async def _forget(tenant_id: str, subject: str) -> int:
    service = team.bound()
    return await service.forget_user(UUID(tenant_id), subject)


@DBOS.workflow(name=ON_USER_REMOVED)
async def on_user_removed(tenant_id: str, subject: str) -> int:
    try:
        return await _forget(tenant_id, subject)
    except DBOSMaxStepRetriesExceeded:
        log.warning("connections.user_tokens_gave_up", extra={"tenant_id": tenant_id})
        return -1
