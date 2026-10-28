"""Sandbox ağ izin listesi (ADR-053; M1 adım 2): `SandboxDomains` uygulaması.

Liste boşsa sandbox ağsızdır; asistanda "internete çıkabilir" ayrıca açık olmalı. Açık oturumun izni kendi
belirtecindedir (en çok oturum süresi kadar); değişiklik bir sonraki çalıştırmadan geçerlidir.
"""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits
from modules.sandbox.contract import BulkAdded, DomainError, SandboxDomain, SkippedDomain, clean_domain
from modules.sandbox.domain.egress import HEADER_BUDGET, header_size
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
        current = [d.domain for d in await self._store.list(tenant_id)]
        if len(current) >= await self._limits.get(tenant_id, Limit.SANDBOX_DOMAINS_PER_TENANT):
            raise AppError("sandbox_domain_limit_reached", 409, "İzin listesi sınırı doldu")
        _fits(current + [clean])
        return await self._store.add(tenant_id, clean, note, actor)

    async def add_many(self, tenant_id: UUID, domains: list[str], note: str | None, actor: str) -> BulkAdded:
        note = " ".join((note or "").split())[:NOTE_MAX] or None
        current = {d.domain for d in await self._store.list(tenant_id)}
        fresh: list[str] = []
        skipped: list[SkippedDomain] = []
        for raw in domains:
            if not raw.strip():
                continue
            try:
                clean = clean_domain(raw)
            except DomainError:
                skipped.append(SkippedDomain(raw.strip(), "invalid"))
                continue
            if clean in current:
                skipped.append(SkippedDomain(clean, "exists"))
            elif clean in fresh:
                skipped.append(SkippedDomain(clean, "duplicate"))
            else:
                fresh.append(clean)
        limit = await self._limits.get(tenant_id, Limit.SANDBOX_DOMAINS_PER_TENANT)
        if len(current) + len(fresh) > limit:
            raise AppError("sandbox_domain_limit_reached", 409,
                           f"İzin listesi sınırı: {limit}; listede {len(current)}, eklenecek {len(fresh)}",
                           details=[{"field": "limit", "issue": str(limit)},
                                    {"field": "current", "issue": str(len(current))},
                                    {"field": "adding", "issue": str(len(fresh))}])
        _fits([*current, *fresh])
        added = await self._store.add_many(tenant_id, fresh, note, actor) if fresh else []
        got = {d.domain for d in added}
        skipped += [SkippedDomain(d, "exists") for d in fresh if d not in got]   # arada başkası ekledi
        return BulkAdded(added, skipped)

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> None:
        if await self._store.delete(tenant_id, domain_id, actor) is None:
            raise AppError("not_found", 404, "Alan adı bulunamadı")


def _fits(domains: list[str]) -> None:
    """Liste oturum belirtecine sığmalı (IE): sayı sınırının yanında toplam uzunluk (uzun adlar yerine joker)."""
    if header_size(domains) > HEADER_BUDGET:
        raise AppError("sandbox_domain_limit_reached", 409, "İzin listesi belirtece sığmıyor (toplam uzunluk)",
                       details=[{"field": "reason", "issue": "size"}])
