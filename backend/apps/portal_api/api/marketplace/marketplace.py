"""Ajan pazaryeri uçları (MP adım 3, owner/admin): katalog ve kurumun kurulumları. Bu aşamada kapalı altyapı:
kurumda `marketplace_enabled` kapalıysa katalog boş, kurulum uçları 404. Hiçbir uç mühürlü içerik döndürmez
(yalnızca kart, şema ve kurumun kendi değerleri); portal ekranı açılışta (MP §15)."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import UseAccessIn
from apps.portal_api.dependencies import get_marketplace
from hisar_core.identity import Principal
from modules.marketplace.contract import Installation, InstallStatus, Marketplace, PackageCard, PackageKind

router = APIRouter(prefix="/marketplace")


class PackageOut(BaseModel):
    slug: str
    publisher: str
    kind: PackageKind
    version: int
    name: str
    description: str
    category: str | None
    release_note: str | None
    config_schema: dict
    published_at: datetime


class InstallationOut(BaseModel):
    id: UUID
    slug: str
    assistant_id: str = Field(description="Çağrı kimliği: `agent:<kısa ad>` (sohbet, /v1/runs, Agent Protocol)")
    package: str
    version: int
    config: dict
    status: InstallStatus
    installed_by: str
    created_at: datetime | None
    updated_at: datetime | None
    allowed_groups: list[str] = Field(default_factory=list, description="Kullanabilen gruplar (YT3); boş = herkes")


class InstallIn(BaseModel):
    package: str = Field(max_length=63)
    slug: str = Field(max_length=63, description="Kurumda tekil kısa ad")
    config: dict = Field(default_factory=dict)


class ConfigIn(BaseModel):
    config: dict


class UpgradeIn(BaseModel):
    config: dict | None = None


def _package(c: PackageCard) -> PackageOut:
    return PackageOut(slug=c.slug, publisher=c.publisher, kind=c.kind, version=c.version, name=c.name,
                      description=c.description, category=c.category, release_note=c.release_note,
                      config_schema={"fields": [asdict(f) for f in c.config_schema.fields]},
                      published_at=c.published_at)


def _installation(i: Installation) -> InstallationOut:
    return InstallationOut(id=i.id, slug=i.slug, assistant_id=f"agent:{i.slug}", package=i.package,
                           version=i.version, config=dict(i.config), status=i.status, installed_by=i.installed_by,
                           created_at=i.created_at, updated_at=i.updated_at, allowed_groups=list(i.allowed_groups))


@router.get("/packages", response_model=list[PackageOut])
async def packages(principal: Principal = Depends(current_principal),
                   svc: Marketplace = Depends(get_marketplace)):
    return [_package(c) for c in await svc.list(principal.tenant_id)]


@router.get("/packages/{package}", response_model=PackageOut)
async def package(package: str, principal: Principal = Depends(current_principal),
                  svc: Marketplace = Depends(get_marketplace)):
    return _package(await svc.get(principal.tenant_id, package))


@router.get("/installations", response_model=list[InstallationOut])
async def installations(principal: Principal = Depends(current_principal),
                        svc: Marketplace = Depends(get_marketplace)):
    return [_installation(i) for i in await svc.installations(principal.tenant_id)]


@router.post("/installations", response_model=InstallationOut, status_code=201)
async def install(body: InstallIn, principal: Principal = Depends(current_principal),
                  svc: Marketplace = Depends(get_marketplace)):
    p = principal
    return _installation(await svc.install(p.tenant_id, body.package, body.slug, body.config, p.subject))


@router.get("/installations/{slug}", response_model=InstallationOut)
async def installation(slug: str, principal: Principal = Depends(current_principal),
                       svc: Marketplace = Depends(get_marketplace)):
    return _installation(await svc.installation(principal.tenant_id, slug))


@router.put("/installations/{slug}/config", response_model=InstallationOut)
async def configure(slug: str, body: ConfigIn, principal: Principal = Depends(current_principal),
                    svc: Marketplace = Depends(get_marketplace)):
    return _installation(await svc.configure(principal.tenant_id, slug, body.config))


@router.post("/installations/{slug}/upgrade", response_model=InstallationOut)
async def upgrade(slug: str, body: UpgradeIn, principal: Principal = Depends(current_principal),
                  svc: Marketplace = Depends(get_marketplace)):
    """Son görünür sürüme; değerler yeni şemayla doğrulanır, geçersizse hiçbir şey değişmez (`config_invalid`)."""
    return _installation(await svc.upgrade(principal.tenant_id, slug, body.config))


@router.put("/installations/{slug}/access", response_model=InstallationOut)
async def set_access(slug: str, body: UseAccessIn, principal: Principal = Depends(current_principal),
                     svc: Marketplace = Depends(get_marketplace)):
    """Kullanabilen gruplar (YT3 K9): grubu dışındaki kişi kurulu ajanı çağıramaz (404), gruplu ajan katalogda
    (Agent Protocol) görünmez, API anahtarı kanalında kapalı. Boş = herkes."""
    return _installation(await svc.set_access(principal.tenant_id, slug, body.allowed_groups, principal.subject))


@router.delete("/installations/{slug}", status_code=204)
async def remove(slug: str, principal: Principal = Depends(current_principal),
                 svc: Marketplace = Depends(get_marketplace)):
    await svc.remove(principal.tenant_id, slug)
    return Response(status_code=204)
