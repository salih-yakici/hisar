"""Sandbox ağ izin listesi (ADR-053, owner/admin): /tenants/me/sandbox-domains. Kural ve kayıt sandbox modülünde
(sözleşme `SandboxDomains`, M1 adım 2); burada yalnızca yetki ve biçim."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.sandbox.schemas import (
    SandboxDomainIn,
    SandboxDomainOut,
    SandboxDomainsBulkIn,
    SandboxDomainsBulkOut,
    SkippedDomainOut,
)
from apps.portal_api.dependencies import get_sandbox_domains
from hisar_core.identity import Principal, Role
from modules.sandbox.contract import SandboxDomain, SandboxDomains

router = APIRouter(prefix="/tenants/me/sandbox-domains")


def _out(d: SandboxDomain) -> SandboxDomainOut:
    return SandboxDomainOut(id=d.id, domain=d.domain, note=d.note, created_by=d.created_by, created_at=d.created_at)


def _admin(principal: Principal) -> Principal:
    principal.require_role(Role.OWNER, Role.ADMIN)
    return principal


@router.get("", response_model=list[SandboxDomainOut])
async def list_domains(principal: Principal = Depends(current_principal),
                       domains: SandboxDomains = Depends(get_sandbox_domains)):
    return [_out(d) for d in await domains.list(_admin(principal).tenant_id)]


@router.post("", response_model=SandboxDomainOut, status_code=201)
async def add(body: SandboxDomainIn, principal: Principal = Depends(current_principal),
              domains: SandboxDomains = Depends(get_sandbox_domains)):
    return _out(await domains.add(_admin(principal).tenant_id, body.domain, body.note, principal.subject))


@router.post("/bulk", response_model=SandboxDomainsBulkOut)
async def add_many(body: SandboxDomainsBulkIn, principal: Principal = Depends(current_principal),
                   domains: SandboxDomains = Depends(get_sandbox_domains)):
    """Toplu ekleme (IE): eklenenler ve atlananlar (nedeniyle); sınır aşılırsa hiçbiri eklenmez."""
    done = await domains.add_many(_admin(principal).tenant_id, [d[:260] for d in body.domains], body.note,
                                  principal.subject)
    return SandboxDomainsBulkOut(added=[_out(d) for d in done.added],
                                 skipped=[SkippedDomainOut(domain=s.domain[:260], reason=s.reason)
                                          for s in done.skipped])


@router.delete("/{domain_id}", status_code=204)
async def delete(domain_id: UUID, principal: Principal = Depends(current_principal),
                 domains: SandboxDomains = Depends(get_sandbox_domains)):
    await domains.delete(_admin(principal).tenant_id, domain_id, principal.subject)
    return Response(status_code=204)
