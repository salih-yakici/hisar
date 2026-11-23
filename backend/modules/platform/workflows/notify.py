"""E-posta bildirimi iş akışı (H17, K2): portal-api süreç içi işçisinde, `platform.notify` kuyruğu.

Tek adım: alıcıyı ve metni çözer, gönderir. SMTP yanıt vermezse adım üstel geri çekilmeyle yeniden denenir; denemeler
tükenirse iş `failed` biter (logda). İş yalnızca kimlik taşır; hata metni DBOS'a yazılmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RETRY_SMTP
from modules.platform.contract import NOTIFY_CLASS, NOTIFY_WORKFLOW
from modules.platform.services.notification import NoticeUndeliveredError, NotificationService

log = logging.getLogger("hisar.notify")


@DBOS.dbos_class(class_name=NOTIFY_CLASS)
class NotifyWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur; bildirim servisi kurucuda."""

    def __init__(self, service: NotificationService) -> None:
        self._service = service
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_send", **RETRY_SMTP, should_retry=lambda exc: isinstance(exc, NoticeUndeliveredError))
    async def _send(self, tenant_id: str, kind: str, ref: str, user_id: str) -> bool:
        try:
            return await self._service.send(UUID(tenant_id), kind, ref, UUID(user_id) if user_id else None)
        except NoticeUndeliveredError:
            raise                                         # DBOS yeniden dener
        except Exception:
            log.exception("notify.error", extra={"kind": kind})
            return False

    @DBOS.workflow(name=NOTIFY_WORKFLOW)
    async def notify(self, tenant_id: str, kind: str, ref: str, user_id: str) -> str:
        try:
            return "sent" if await self._send(tenant_id, kind, ref, user_id) else "skipped"
        except DBOSMaxStepRetriesExceeded:
            log.warning("notify.gave_up", extra={"kind": kind})
            return "failed"
