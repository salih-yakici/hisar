"""Sandbox ağ izin listesi (ADR-053; M1 adım 2): `SandboxDomains` uygulaması.

Liste boşsa sandbox ağsızdır; asistanda "internete çıkabilir" ayrıca açık olmalı. Açık oturumun izni kendi
belirtecindedir (en çok oturum süresi kadar); değişiklik bir sonraki çalıştırmadan geçerlidir.
"""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits
from modules.sandbox.contract import DomainError, SandboxDomain, clean_domain
from modules.sandbox.ports import DomainStore

NOTE_MAX = 200


class SandboxDomainsService:
    def __init__(self, store: DomainStore, limits: TenantLimits) -> None:
        self._store, self._limits = store, limits

    async def list(self, tenant_id: UUID) -> list[SandboxDomain]:
        return await self._store.list(tenant_id)

    async def add(self, tenant_id: UUID, domain: str, note: str | None, actor: str) -> SandboxDomain:
        try:
            clean = clean_domain(domain)
        except DomainError as exc:
            raise AppError("sandbox_domain_invalid", 422, str(exc)) from None
        note = " ".join((note or "").split())[:NOTE_MAX] or None
        if len(await self._store.list(tenant_id)) >= await self._limits.get(tenant_id,
                                                                            Limit.SANDBOX_DOMAINS_PER_TENANT):
            raise AppError("sandbox_domain_limit_reached", 409, "İzin listesi sınırı doldu")
        return await self._store.add(tenant_id, clean, note, actor)

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> None:
        if await self._store.delete(tenant_id, domain_id, actor) is None:
            raise AppError("not_found", 404, "Alan adı bulunamadı")
