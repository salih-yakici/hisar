"""Sandbox ağ izin listesi (ADR-053, owner/admin): kod çalıştırmada HTTPS ile çıkılabilecek alan adları.

Liste boşsa sandbox ağsızdır; asistanda "internete çıkabilir" ayrıca açık olmalı. Değişiklik denetime yazılır;
bir sonraki çalıştırmadan geçerlidir (açık oturumun izni kendi belirtecindedir, en çok oturum süresi kadar).
"""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.sandbox_net import DomainError, clean_domain
from portal_api.domain.sandbox_domains import SandboxDomain
from portal_api.ports import TenantScope


class SandboxDomainsService:
    def __init__(self, scope: TenantScope) -> None:
        self._scope = scope

    async def list(self, actor: Principal) -> list[SandboxDomain]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.sandbox_domains.list()

    async def add(self, actor: Principal, domain: str, note: str | None) -> SandboxDomain:
        actor.require_role(Role.OWNER, Role.ADMIN)
        try:
            clean = clean_domain(domain)
        except DomainError as exc:
            raise AppError("sandbox_domain_invalid", 422, str(exc)) from None
        note = " ".join((note or "").split())[:200] or None
        async with self._scope(actor.tenant_id) as uow:
            if len(await uow.sandbox_domains.list()) >= (await uow.effective_limits())[
                    Limit.SANDBOX_DOMAINS_PER_TENANT]:
                raise AppError("sandbox_domain_limit_reached", 409, "İzin listesi sınırı doldu")
            added = await uow.sandbox_domains.add(clean, note, actor.subject)
            await uow.audit.append("sandbox_domain.added", resource=str(added.id), actor_type="user",
                                   detail={"by": actor.subject, "domain": clean})
            return added

    async def delete(self, actor: Principal, domain_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            removed = await uow.sandbox_domains.delete(domain_id)
            if removed is None:
                raise AppError("not_found", 404, "Alan adı bulunamadı")
            await uow.audit.append("sandbox_domain.removed", resource=str(domain_id), actor_type="user",
                                   detail={"by": actor.subject, "domain": removed})
