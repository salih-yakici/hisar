"""E-posta bildirimi iş akışı (H17, K2): portal-api süreç içi işçisinde, `notify` kuyruğu.

Tek adım: alıcıyı ve metni çözer, gönderir. SMTP yanıt vermezse adım üstel geri çekilmeyle yeniden denenir; denemeler
tükenirse iş `failed` biter (logda). İş yalnızca kimlik taşır; hata metni DBOS'a yazılmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from apps.portal_api.ports import NOTIFY_WORKFLOW
from apps.portal_api.services.notification_service import NoticeUndelivered, NotificationService

log = logging.getLogger("hisar.notify")
_service: NotificationService | None = None


def bind(service: NotificationService) -> None:
    """Süreç açılışında bağlanır (apps.portal_api.main)."""
    global _service
    _service = service


@DBOS.step(retries_allowed=True, max_attempts=6, interval_seconds=30, backoff_rate=2,
           should_retry=lambda exc: isinstance(exc, NoticeUndelivered))
async def _send(tenant_id: str, kind: str, ref: str, user_id: str) -> bool:
    if _service is None:
        raise RuntimeError("bildirim iş akışı bağlanmadı (apps.portal_api.main)")
    try:
        return await _service.send(UUID(tenant_id), kind, ref, UUID(user_id) if user_id else None)
    except NoticeUndelivered:
        raise                                         # DBOS yeniden dener
    except Exception:  # noqa: BLE001 — hata metni DBOS'a yazılmaz (§2); ayrıntı logda
        log.exception("notify.error", extra={"kind": kind})
        return False


@DBOS.workflow(name=NOTIFY_WORKFLOW)
async def notify(tenant_id: str, kind: str, ref: str, user_id: str) -> str:
    try:
        return "sent" if await _send(tenant_id, kind, ref, user_id) else "skipped"
    except DBOSMaxStepRetriesExceeded:
        log.warning("notify.gave_up", extra={"kind": kind})
        return "failed"
