"""E-posta bildirimi gönderimi (H17, K2): `platform.notify` iş akışının adımı.

İş yalnızca kimlik taşır (tür, kiracı, kayıt, alıcı kullanıcı); alıcının adresi ve metin burada, kiracının RLS
bağlamında çözülür (ANAYASA §2: DBOS'ta içerik yok). İş, olayın kaydıyla aynı transaction'da kuyruğa girdiği için
SMTP düşükken bildirim kaybolmaz; gönderilemezse `NoticeUndeliveredError` yükselir ve iş akışı yeniden dener.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.platform.contract import ChangeStatus, Notice, Tenant, User
from modules.platform.ports import Notifier, PlatformScope, PlatformUnit, TextMasker
from modules.platform.services.change_requests import KIND_LABELS

log = logging.getLogger("hisar.notify")
RESULT_CHARS = 8000     # görev sonucu e-postasında en çok karakter (TB3); fazlası portalda
Send = Callable[[], Awaitable[None]]     # gönderim (işlem kapandıktan sonra çağrılır)
Emailed = tuple[str, str, int]          # TB3 sonuç e-postası: görev, koşu, karakter


class NoticeUndeliveredError(Exception):
    def __init__(self) -> None:
        super().__init__("bildirim gönderilemedi")


class NotificationService:
    def __init__(self, scope: PlatformScope, notifier: Notifier, ops_email: str | None,
                 masker: TextMasker | None = None) -> None:
        """`masker` yoksa (desen paketi yüklenmedi) görev sonucu metni gönderilmez, yalnızca bağlantı (TB3)."""
        self._scope, self._notifier, self._ops_email, self._masker = scope, notifier, ops_email, masker

    async def send(self, tenant_id: UUID, kind: str, ref: str, user_id: UUID | None) -> bool:
        """Gönderir; gönderilecek bir şey kalmadıysa (kayıt silinmiş, alıcı yok) False."""
        emailed: Emailed | None = None
        send: Send | None
        async with self._scope(tenant_id) as uow:
            tenant = await uow.tenants.get()
            user = await uow.users.get(user_id) if user_id else None
            name = tenant.name if tenant else ""
            if kind in (Notice.CHANGE_REQUESTED, Notice.CHANGE_DECIDED):
                send = await self._change(uow, kind, UUID(ref), user, name)
            elif kind == Notice.TASK_RESULT:
                send, emailed = await self._task_result(uow, ref, name)
            elif kind in (Notice.TASK_PAUSED, Notice.TASK_RUN, Notice.TASK_DIGEST):
                send = await self._task_notice(uow, kind, ref, user, name)
            else:
                send = await self._tenant_notice(uow, kind, ref, user, tenant, name)
        if send is None:
            log.info("notify.skipped", extra={"kind": kind})
            return False
        try:
            await send()
        except Exception:
            log.warning("notify.failed", extra={"kind": kind}, exc_info=True)
            raise NoticeUndeliveredError() from None
        await self._record(tenant_id, kind, tenant, emailed)
        return True

    async def _tenant_notice(self, uow: PlatformUnit, kind: str, ref: str, user: User | None, tenant: Tenant | None,
                             name: str) -> Send | None:
        if kind == Notice.TENANT_APPROVED:
            return (lambda: self._notifier.tenant_approved(user.email, name)) if user else None
        if kind == Notice.SIGNUP_RECEIVED:
            owner, ops_email = next(iter(await uow.users.with_role(Role.OWNER)), None), self._ops_email
            return (lambda: self._notifier.signup_received(
                ops_email, name, tenant.slug, owner.email.rsplit("@", 1)[-1])) \
                if ops_email and tenant and owner else None
        if kind == Notice.RESTORE_NOTICE:
            assistant_id, version = ref.split(":")
            assistant = await uow.assistants.get(UUID(assistant_id))
            return (lambda: self._notifier.restore_notice(user.email, name, assistant.name, int(version))) \
                if user and assistant else None
        raise ValueError(f"bilinmeyen bildirim türü: {kind}")

    async def _task_notice(self, uow: PlatformUnit, kind: str, ref: str, user: User | None,
                           name: str) -> Send | None:
        if kind == Notice.TASK_DIGEST:
            _, writes, failed, lowered = ref.split(":")       # hafta:yazma:başarısız:iniş (yalnızca sayılar)
            return (lambda: self._notifier.task_digest(user.email, name, int(writes), int(failed), int(lowered))) \
                if user else None
        parts = ref.split(":")                # görev | görev:koşu:completed|failed:sahibi
        what = "paused" if kind == Notice.TASK_PAUSED else parts[2]
        if user is None and kind == Notice.TASK_RUN:
            user = await uow.users.get_by_subject(parts[3])
        return (lambda: self._notifier.task_notice(user.email, name, parts[0], what)) if user else None

    async def _record(self, tenant_id: UUID, kind: str, tenant: Tenant | None, emailed: Emailed | None) -> None:
        if kind == Notice.SIGNUP_RECEIVED and tenant is not None:     # gönderim kurumla kuruldu
            async with self._scope(tenant_id) as uow:
                await uow.audit.append("tenant.signup_notified", resource=tenant.slug, detail={"channel": "email"})
        if emailed:     # TB3: kullanıcının kendi sonucu gitti — kayıtta metin yok, yalnızca koşu ve uzunluk
            async with self._scope(tenant_id) as uow:
                await uow.audit.append("task.result_emailed", resource=emailed[0],
                                       detail={"run_id": emailed[1], "chars": emailed[2]})

    async def _task_result(self, uow: Any, ref: str, tenant_name: str) -> tuple[Send | None, Emailed | None]:
        """TB3 (K-E): tamamlanan koşunun cevabı, kurumun koruma kurallarıyla maskeli. Kurum ya da görev seçeneği
        sonradan kapandıysa ya da desen paketi yoksa metin gitmez: görev "her zaman bildir"deyse yalnızca bağlantı."""
        task_id, run_id, owner = ref.split(":")
        user = await uow.users.get_by_subject(owner)
        task = await uow.tasks.get(UUID(task_id))
        if user is None or task is None:
            return None, None
        allowed = task.email_result and (await uow.effective_limits())[Limit.TASK_RESULT_EMAIL]
        masker = self._masker
        answer = await uow.tasks.run_answer(task.id, UUID(run_id)) if allowed and masker else None
        if not answer:
            link = allowed or task.notify == "always"
            return ((lambda: self._notifier.task_notice(user.email, tenant_name, task_id, "completed"))
                    if link else None), None
        if masker is None:
            return None, None
        text = (await masker.for_tenant(uow))(answer, RESULT_CHARS)
        return (lambda: self._notifier.task_result(user.email, tenant_name, task_id, task.name, text,
                                                   truncated=len(answer) > RESULT_CHARS)), (task_id, run_id, len(text))

    async def _change(self, uow: PlatformUnit, kind: str, request_id: UUID, user: User | None,
                      tenant_name: str) -> Send | None:
        request = await uow.approvals.get(request_id)
        if request is None:
            return None
        label = KIND_LABELS[request.kind]
        if kind == Notice.CHANGE_REQUESTED:
            if user is None:
                return None
            requester = request.requester_email or "Bir yönetici"
            return lambda: self._notifier.change_requested(user.email, tenant_name, label, request.target_label,
                                                           requester)
        if not (to := request.requester_email):
            return None
        return lambda: self._notifier.change_decided(to, tenant_name, label,
                                                     request.target_label,
                                                     approved=request.status == ChangeStatus.APPROVED,
                                                     note=request.decision_note)
