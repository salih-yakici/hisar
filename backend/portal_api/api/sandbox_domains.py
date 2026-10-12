"""Sandbox ağ izin listesi (ADR-053, owner/admin): /tenants/me/sandbox-domains."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from hisar_core.identity import Principal
from portal_api.api.schemas import SandboxDomainIn, SandboxDomainOut
from portal_api.api.security import current_principal
from portal_api.dependencies import get_sandbox_domains_service
from portal_api.domain.sandbox_domains import SandboxDomain
from portal_api.services.sandbox_domains_service import SandboxDomainsService

router = APIRouter(prefix="/tenants/me/sandbox-domains")


def _out(d: SandboxDomain) -> SandboxDomainOut:
    return SandboxDomainOut(id=d.id, domain=d.domain, note=d.note, created_by=d.created_by, created_at=d.created_at)


@router.get("", response_model=list[SandboxDomainOut])
async def list_domains(principal: Principal = Depends(current_principal),
                       svc: SandboxDomainsService = Depends(get_sandbox_domains_service)):
    return [_out(d) for d in await svc.list(principal)]


@router.post("", response_model=SandboxDomainOut, status_code=201)
async def add(body: SandboxDomainIn, principal: Principal = Depends(current_principal),
              svc: SandboxDomainsService = Depends(get_sandbox_domains_service)):
    return _out(await svc.add(principal, body.domain, body.note))


@router.delete("/{domain_id}", status_code=204)
async def delete(domain_id: UUID, principal: Principal = Depends(current_principal),
                 svc: SandboxDomainsService = Depends(get_sandbox_domains_service)):
    await svc.delete(principal, domain_id)
    return Response(status_code=204)
