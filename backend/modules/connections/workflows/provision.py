"""Bağlantı açma saga'sı (DZ3 A3, ANAYASA §5): portal-api süreç içi işçisinde, `connections` kuyruğu (kurum başına
sıralı). Girdi yalnızca kiracı + bağlantı kimliği (§8 DBOS); sır satırda şifreli, adım onu kendisi okur.

Adımlar `services/provisioning.py`'de: LiteLLM sunucusu (geçit yanıt vermezse üstel geri çekilmeyle yeniden dener;
deterministik kimlik sayesinde tekrar güvenli) → deneme → hazır. Başarısızlıkta telafi adımı sunucuları siler ve
bağlantıyı `failed` yapar. Sonuç `ready` ya da hata kodu; hata metni DBOS'a yazılmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.errors import AppError
from modules.connections.contract import PROVISION_WORKFLOW
from modules.connections.services.provisioning import PROVISIONED
from modules.connections.workflows import team

log = logging.getLogger("hisar.connections")
TRANSIENT = frozenset({"gateway_unavailable", "mcp_unreachable"})    # geçide ulaşılamadı: yeniden dene


def _transient(exc: BaseException) -> bool:
    return isinstance(exc, AppError) and exc.code in TRANSIENT


@DBOS.step(retries_allowed=True, max_attempts=5, interval_seconds=3, backoff_rate=2, should_retry=_transient)
async def _create(tenant_id: str, connection_id: str) -> None:
    await team.provisioning().create_servers(UUID(tenant_id), UUID(connection_id))


@DBOS.step()
async def _check(tenant_id: str, connection_id: str) -> None:
    await team.provisioning().check(UUID(tenant_id), UUID(connection_id))


@DBOS.step(retries_allowed=True, max_attempts=5, interval_seconds=3, backoff_rate=2, should_retry=_transient)
async def _compensate(tenant_id: str, connection_id: str, error_code: str) -> None:
    await team.provisioning().fail(UUID(tenant_id), UUID(connection_id), error_code)


@DBOS.workflow(name=PROVISION_WORKFLOW)
async def provision(tenant_id: str, connection_id: str) -> str:
    try:
        await _create(tenant_id, connection_id)
        await _check(tenant_id, connection_id)
    except AppError as exc:
        code = exc.code
    except DBOSMaxStepRetriesExceeded:
        code = "gateway_unavailable"
    except Exception:
        log.warning("connections.provision_error", exc_info=True, extra={"tenant_id": tenant_id})
        code = "internal_error"
    else:
        return PROVISIONED
    log.warning("connections.provision_failed", extra={"tenant_id": tenant_id, "error_code": code})
    try:
        await _compensate(tenant_id, connection_id, code)
    except DBOSMaxStepRetriesExceeded:          # geçit uzun süre yok: sunucu LiteLLM'de kalabilir (uyarı ve sayaç)
        log.warning("connections.provision_compensation_gave_up", extra={"tenant_id": tenant_id})
    return code
