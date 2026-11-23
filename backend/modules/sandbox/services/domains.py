"""Sandbox ağ izin listesi (ADR-053; M1 adım 2) ve kurumun internet kipi (IE, ADR-081): `SandboxDomains` uygulaması.

İzin listesi kipinde liste boşsa sandbox ağsızdır; açık kipte engel listesi dışında bütün genel internet. Asistanda
"internete çıkabilir" / "Web tarayıcısı" ayrıca açık olmalı. Açık oturumun izni kendi belirtecindedir (en çok oturum
süresi kadar); değişiklik bir sonraki çalıştırmadan geçerlidir.
"""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits
from modules.sandbox.contract import (
    KINDS,
    BulkAdded,
    DomainError,
    DomainKind,
    InternetMode,
    SandboxDomain,
    SkippedDomain,
    clean_domain,
)
from modules.sandbox.domain.egress import HEADER_BUDGET, header_size
from modules.sandbox.ports import DomainStore

DOMAIN_NOTE_MAX = 200


class SandboxDomainsService:
    def __init__(self, store: DomainStore, limits: TenantLimits) -> None:
        self._store, self._limits = store, limits

    async def list(self, tenant_id: UUID) -> list[SandboxDomain]:
        return await self._store.list(tenant_id)

    async def add(self, tenant_id: UUID, domain: str, note: str | None, actor: str,
                  kind: str = "allow") -> SandboxDomain:
        _kind(kind)
        try:
            clean = clean_domain(domain)
        except DomainError as exc:
            raise AppError("sandbox_domain_invalid", 422, str(exc)) from None
        note = " ".join((note or "").split())[:DOMAIN_NOTE_MAX] or None
        current = await self._domains(tenant_id, kind)
        if len(current) >= await self._limits.get(tenant_id, Limit.SANDBOX_DOMAINS_PER_TENANT):
            raise AppError("sandbox_domain_limit_reached", 409, "İzin listesi sınırı doldu")
        _fits(current + [clean], kind)
        return await self._store.add(tenant_id, clean, note, actor, kind)

    async def add_many(self, tenant_id: UUID, domains: list[str], note: str | None, actor: str,
                       kind: str = "allow") -> BulkAdded:
        _kind(kind)
        note = " ".join((note or "").split())[:DOMAIN_NOTE_MAX] or None
        current = set(await self._domains(tenant_id, kind))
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
        _fits([*current, *fresh], kind)
        added = await self._store.add_many(tenant_id, fresh, note, actor, kind) if fresh else []
        got = {d.domain for d in added}
        skipped += [SkippedDomain(d, "exists") for d in fresh if d not in got]   # arada başkası ekledi
        return BulkAdded(added, skipped)

    async def mode(self, tenant_id: UUID) -> InternetMode:
        return await self._store.mode(tenant_id)

    async def set_mode(self, tenant_id: UUID, mode: str, actor: str) -> InternetMode:
        if mode not in tuple(InternetMode):
            raise AppError("validation_error", 422, "Kip geçersiz (allowlist | open)")
        await self._store.set_mode(tenant_id, InternetMode(mode), actor)
        return InternetMode(mode)

    async def _domains(self, tenant_id: UUID, kind: str) -> list[str]:
        return [d.domain for d in await self._store.list(tenant_id) if d.kind == kind]

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> None:
        if await self._store.delete(tenant_id, domain_id, actor) is None:
            raise AppError("not_found", 404, "Alan adı bulunamadı")


def _kind(kind: str) -> None:
    if kind not in KINDS:
        raise AppError("validation_error", 422, "Liste türü geçersiz (allow | block)")


def _fits(domains: list[str], kind: str) -> None:
    """Liste oturum belirtecine sığmalı (IE): sayı sınırının yanında toplam uzunluk (uzun adlar yerine joker). Engel
    listesi belirtece `*` ve `!` önekiyle gider."""
    patterns = domains if kind == DomainKind.ALLOW else ["*", *("!" + d for d in domains)]
    if header_size(patterns) > HEADER_BUDGET:
        raise AppError("sandbox_domain_limit_reached", 409, "İzin listesi belirtece sığmıyor (toplam uzunluk)",
                       details=[{"field": "reason", "issue": "size"}])
