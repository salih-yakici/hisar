"""Koşu izi (ADR-050, owner/admin): asistan koşularının listesi ve tek koşunun zaman çizelgesi — içeriksiz.
Maskeli araç ayrıntısı (KAY, ADR-112) ayrı yöntemde, ayrı izinle ve denetim satırıyla: `detail`.

Soru, cevap, araç girdisi ve çıktısı listede ve çizelgede YOK (ANAYASA §7.7, ADR-031): model turları (süre, token), araç
adımları (ad, süre, sonuç, kayıt sayısı), yeniden deneme / yedek model olayları, hata kategorisi ve istek kimliği.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from apps.shared.views.assistant_health import assistant_names, name_of
from apps.shared.views.days import Clock, tenant_today
from apps.shared.views.ports import ViewScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.json_values import as_object
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.contract import Channel, RunDetail
from modules.platform.contract import clean_range

PAGE = 50
END_USERS_MAX = 200                 # kırılımda en çok son kullanıcı (en çok kullananlar)
MEMBER_CHANNELS = frozenset({Channel.PORTAL, Channel.PREVIEW, Channel.EVAL, Channel.TASK})     # başlatan kurum üyesi
FINISHES = ("answered", "not_found", "empty", "turn_limit", "approval", "error", "cancelled")
RUN_NOT_FOUND = "Koşu bulunamadı (saklama süresi dolmuş olabilir)"


class RunTraceService:
    def __init__(self, scope: ViewScope, retention_days: int, now: Clock) -> None:
        self._scope, self._retention, self._now = scope, retention_days, now

    async def list(self, actor: Principal, start: date | None, end: date | None,
                   slug: str | None = None, channel: str | None = None, finish: str | None = None,
                   before: datetime | None = None) -> list[dict[str, Any]]:
        actor.require(Perm.ANALYTICS_VIEW)
        if channel is not None and channel not in tuple(Channel) or finish is not None and finish not in FINISHES:
            raise AppError("validation_error", 422, "Kanal ya da sonuç süzgeci geçersiz")
        async with self._scope(actor.tenant_id) as uow:
            tz = await uow.tenants.timezone()
            today = tenant_today(tz, self._now())
            start, end = clean_range(start, end, today)
            start = max(start, today - timedelta(days=self._retention - 1))
            end = max(end, start)
            names = assistant_names(await uow.assistants.list(), await uow.general_assistant.get())
            rows = await uow.runs.list_runs(start, end, slug, channel, finish, PAGE, before, timezone=tz)
        return [{**r, "assistant_name": name_of(r["assistant_slug"], names)} for r in rows]

    async def end_users(self, actor: Principal, start: date | None, end: date | None) -> list[dict[str, Any]]:
        """Son kullanıcı kırılımı (H20 adım 8d): `metadata.user_id` / `user` ile gelen API koşuları."""
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            tz = await uow.tenants.timezone()
            start, end = clean_range(start, end, tenant_today(tz, self._now()))
            return await uow.runs.end_users(start, end, END_USERS_MAX, timezone=tz)

    async def get(self, actor: Principal, run_id: UUID) -> dict[str, Any]:
        """Kişiler okurken üyelerden bulunur (KAY K3): başlatan `user_subject`, onaylayan `approvers` (işlem → kişi)."""
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            row = await uow.runs.get_run(run_id)
            if row is None:
                raise AppError("not_found", 404, RUN_NOT_FOUND)
            names = assistant_names(await uow.assistants.list(), await uow.general_assistant.get())
            people = {u.subject: {"id": u.id, "email": u.email} for u in await uow.users.list()}
        approvers = as_object(row.get("approvers"))
        events: list[dict[str, Any]] = row["timeline"] or []
        timeline = [{**e, "approver": people.get(str(approvers.get(str(e.get("action_id")))))}
                    if e["k"] == "approval" else e for e in events]
        started_by = people.get(str(row.get("user_subject"))) if row["channel"] in MEMBER_CHANNELS else None
        return {**row, "timeline": timeline, "started_by": started_by,
                "assistant_name": name_of(row["assistant_slug"], names)}

    async def detail(self, actor: Principal, run_id: UUID) -> RunDetail:
        """Koşunun maskeli ayrıntısı (KAY). Her okuma denetimde, aynı işlemde: satır yazılamazsa içerik dönmez."""
        actor.require(Perm.RUN_DETAIL_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            retention = (await uow.effective_limits())[Limit.RUN_DETAIL_RETENTION_DAYS]
            found = await uow.runs.get_run_detail(run_id, retention)
            if found is None:
                raise AppError("not_found", 404, RUN_NOT_FOUND)
            await uow.audit.append("run.detail_viewed", resource=str(run_id), actor_type="user",
                                   detail={"by": actor.subject})
        return found
