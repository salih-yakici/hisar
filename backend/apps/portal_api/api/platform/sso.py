"""Kurum SSO sihirbazı (ADR-034): sahibi kurar ve gönderir, yöneticisi görür ve grup eşler. Keycloak'a operatör
onayıyla ops-api uygular; bu süreçte Keycloak yönetim sırrı yoktur."""
from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.platform.schemas import SsoEnabledIn, SsoGroupsIn, SsoIn, SsoOut, SsoServiceProviderOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import SsoConfigOut
from apps.portal_api.wiring.platform import get_sso_service
from hisar_core.identity import Principal
from modules.platform.domain.sso import CLAIM_DEFAULTS, SsoConfig, status_label
from modules.platform.services.sso import SsoService, SsoView

router = APIRouter(prefix="/tenants/me/sso")


def config_out(cfg: SsoConfig | None) -> SsoConfigOut | None:
    if cfg is None:
        return None
    return SsoConfigOut(protocol=cfg.protocol.value, provider=cfg.provider.value, metadata_url=cfg.metadata_url,
                        client_id=cfg.client_id, has_secret=cfg.has_secret, domain=cfg.domain,
                        domain_verified=cfg.domain_verified, email_claim=cfg.email_claim,
                        group_claim=cfg.group_claim, group_map=cfg.group_map, submitted_by=cfg.submitted_by,
                        submitted_at=cfg.submitted_at, reviewed_at=cfg.reviewed_at, review_note=cfg.review_note)


def _out(view: SsoView) -> SsoOut:
    return SsoOut(status=status_label(view.config), config=config_out(view.config),
                  service_provider=SsoServiceProviderOut(**view.sp.__dict__),
                  dns_name=view.dns_name, dns_value=view.dns_value,
                  claim_defaults={f"{p.value}/{v.value}": {"email": e, "group": g}
                                  for (p, v), (e, g) in CLAIM_DEFAULTS.items()})


@router.get("", response_model=SsoOut)
async def get_sso(principal: Principal = Depends(current_principal), svc: SsoService = Depends(get_sso_service)):
    """Owner/admin: durum, bizim tarafın bilgileri (yönlendirme adresi, SAML meta verisi), DNS kaydı."""
    return _out(await svc.view(principal))


@router.put("", response_model=SsoOut)
async def save_sso(body: SsoIn, principal: Principal = Depends(current_principal),
                   svc: SsoService = Depends(get_sso_service)):
    """Owner: taslağı kaydet. Alan adı değişirse doğrulama sıfırlanır; onaydaki istek taslağa döner."""
    return _out(await svc.save(principal, **body.model_dump()))


@router.post("/verify-domain", response_model=SsoOut)
async def verify_domain(principal: Principal = Depends(current_principal),
                        svc: SsoService = Depends(get_sso_service)):
    """Owner: `_hisar-sso.<alan>` TXT kaydını denetle."""
    return _out(await svc.verify_domain(principal))


@router.post("/submit", response_model=SsoOut)
async def submit(principal: Principal = Depends(current_principal), svc: SsoService = Depends(get_sso_service)):
    """Owner: operatör onayına gönder (alan adı doğrulanmış olmalı)."""
    return _out(await svc.submit(principal))


@router.put("/groups", response_model=SsoOut)
async def set_groups(body: SsoGroupsIn, principal: Principal = Depends(current_principal),
                     svc: SsoService = Depends(get_sso_service)):
    """Owner/admin: sağlayıcı grubu → Hisar grubu. Onay gerekmez; bir sonraki girişte uygulanır."""
    return _out(await svc.set_groups(principal, body.group_map))


@router.put("/enabled", response_model=SsoOut)
async def set_enabled(body: SsoEnabledIn, principal: Principal = Depends(current_principal),
                      svc: SsoService = Depends(get_sso_service)):
    """Owner: etkin SSO'yu kapat / aç (kapalıyken sağlayıcıdan gelen girişler kuruma bağlanmaz)."""
    return _out(await svc.set_enabled(principal, body.enabled))


@router.delete("", status_code=204)
async def withdraw(principal: Principal = Depends(current_principal), svc: SsoService = Depends(get_sso_service)):
    """Owner: canlı olmayan isteği sil."""
    await svc.withdraw(principal)
    return Response(status_code=204)
