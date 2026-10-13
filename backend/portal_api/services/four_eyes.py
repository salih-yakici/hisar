"""Dört göz (ADR-052) ortak adımı: istek kaydı ve diğer yöneticilere bildirim işi (istekle aynı transaction'da, H17).
Servisler bayrak açıksa işlemi uygulamak yerine bunu çağırır, birimden (uow) çıktıktan sonra dönen
`PendingApproval`'ı fırlatır (kayıt önce işlenir)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from hisar_core.identity import Principal, Role
from portal_api.domain.change_requests import TTL_DAYS, PendingApproval, Proposal
from portal_api.ports import Notice, notify_job


async def propose(uow, actor: Principal, proposal: Proposal) -> PendingApproval:
    users = await uow.users.list()
    email = next((u.email for u in users if u.subject == actor.subject), None)
    request = await uow.change_requests.create(proposal, actor.subject, email,
                                               datetime.now(UTC) + timedelta(days=TTL_DAYS))
    await uow.audit.append("change.requested", resource=str(request.id), actor_type="user",
                           detail={"by": actor.subject, "kind": proposal.kind, "target": proposal.target})
    for u in users:                                  # diğer yöneticilere içeriksiz e-posta
        if u.role in (Role.OWNER, Role.ADMIN) and u.subject != actor.subject:
            await uow.jobs.enqueue(notify_job(actor.tenant_id, Notice.CHANGE_REQUESTED, str(request.id), u.id))
    return PendingApproval(request)


def decided_audit(actor: Principal, request) -> dict:
    """Uygulanan işlemin denetim kaydında isteyen ve onaylayan birlikte."""
    return {"by": actor.subject, "requested_by": request.requested_by, "change_request": str(request.id)}
