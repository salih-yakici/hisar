"""Operatör konsolu uçları (ADR-029). Yalnızca ops ana makinesindeki ops-api süreci yükler (portal_api.ops_main);
müşteri portal-api'sinde bu yollar yoktur. Her değişiklik denetim kaydında `ops:<e-posta>` ile görünür."""
from datetime import date
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from hisar_core.errors import AppError
from hisar_core.models import catalog
from portal_api.api.schemas import (
    AssistantHealthReportOut,
    LogoutOut,
    NamedUsageOut,
    OpsAssistantHealthListOut,
    OpsAssistantHealthOut,
    OpsBillingIn,
    OpsHealthThresholdsOut,
    OpsLimitChangeOut,
    OpsLimitIn,
    OpsLimitOut,
    OpsLimitsOut,
    OpsMcpOut,
    OpsMcpReviewIn,
    OpsMeOut,
    OpsModelPriceOut,
    OpsPriceChangeOut,
    OpsPriceIn,
    OpsPricesOut,
    OpsReasonIn,
    OpsSsoDetailOut,
    OpsSsoNoteIn,
    OpsSsoRowOut,
    OpsSuspendOut,
    OpsTenantDetailOut,
    OpsTenantOut,
    OpsToolOut,
    UsageDayOut,
)
from portal_api.api.security import client_ip
from portal_api.api.sso import config_out
from portal_api.api.usage import health_report_out, metrics_out
from portal_api.config import get_ops_settings
from portal_api.domain.operator import TenantSummary, operator_actor, ops_tools
from portal_api.domain.pricing import ModelPrice, PriceChange
from portal_api.domain.session import SessionData
from portal_api.domain.sso import status_label
from portal_api.domain.tenant import TenantStatus
from portal_api.ops_dependencies import (
    get_ops_auth_service,
    get_ops_console,
    get_ops_health,
    get_ops_limits,
    get_ops_sso,
    get_pricing,
)
from portal_api.services.ops_auth_service import OpsAuthService
from portal_api.services.ops_console_service import OpsConsoleService
from portal_api.services.ops_health_service import PERIODS, OpsHealthService
from portal_api.services.ops_limits_service import OpsLimitsService
from portal_api.services.ops_sso_service import OpsSsoService
from portal_api.services.pricing_service import PricingService

OPS_SESSION_COOKIE = "hisar_ops_session"
OPS_LOGIN_COOKIE = "hisar_ops_login"

auth_router = APIRouter(prefix="/auth")
router = APIRouter(prefix="/ops")


async def current_operator(request: Request, auth: OpsAuthService = Depends(get_ops_auth_service)) -> SessionData:
    return await auth.session(request.cookies.get(OPS_SESSION_COOKIE))


def _actor(op: SessionData) -> str:
    return operator_actor(op.email, op.subject)


# --- giriş ------------------------------------------------------------------------------------------------

@auth_router.get("/login")
async def login(request: Request, next: str | None = None, auth: OpsAuthService = Depends(get_ops_auth_service)):
    s = get_ops_settings()
    start = await auth.begin_login(next or "/yonetim", client_ip(request))
    response = RedirectResponse(start.authorize_url, 302)
    response.set_cookie(OPS_LOGIN_COOKIE, start.browser_binding, max_age=s.login_state_ttl_s, httponly=True,
                        samesite="lax", secure=s.session_cookie_secure, path="/api/auth/callback")
    return response


@auth_router.get("/callback")
async def callback(request: Request, code: str | None = None, state: str | None = None,
                   auth: OpsAuthService = Depends(get_ops_auth_service)):
    s = get_ops_settings()
    try:
        if not code or not state:
            raise AppError("invalid_login_state", 400, "Giriş tamamlanamadı; yeniden dene")
        sid, next_path = await auth.complete_login(code, state, request.cookies.get(OPS_LOGIN_COOKIE),
                                                   client_ip(request))
    except AppError as exc:
        # Tarayıcı Keycloak'tan buraya döner: ham JSON yerine konsolun giriş sayfası, nedeniyle (rol yok, OTP yok)
        response = RedirectResponse(f"{s.ops_url}/yonetim/giris?{urlencode({'hata': exc.code})}", 302)
        response.delete_cookie(OPS_LOGIN_COOKIE, path="/api/auth/callback")
        return response
    response = RedirectResponse(f"{s.ops_url}{next_path}", 302)
    response.set_cookie(OPS_SESSION_COOKIE, sid, max_age=s.ops_session_max_s, httponly=True,
                        samesite="strict", secure=s.session_cookie_secure, path="/")
    response.delete_cookie(OPS_LOGIN_COOKIE, path="/api/auth/callback")
    return response


@auth_router.post("/logout", response_model=LogoutOut)
async def logout(request: Request, auth: OpsAuthService = Depends(get_ops_auth_service)):
    response = JSONResponse(LogoutOut(logout_url=await auth.logout(request.cookies.get(OPS_SESSION_COOKIE)))
                            .model_dump())
    response.delete_cookie(OPS_SESSION_COOKIE, path="/")
    return response


@router.get("/me", response_model=OpsMeOut)
async def me(op: SessionData = Depends(current_operator)):
    s = get_ops_settings()
    return OpsMeOut(email=op.email, currency=catalog(s.models_file, s.model_backend).currency)


@router.get("/tools", response_model=list[OpsToolOut])
async def tools(_: SessionData = Depends(current_operator)):
    """Ayrıntıya gitmek için bileşen bağlantıları (Grafana, LiteLLM, Langfuse…); yapılandırmadan."""
    s = get_ops_settings()
    urls = {k: getattr(s, f"ops_link_{k}") for k in ("grafana", "litellm", "langfuse", "keycloak", "prometheus",
                                                     "alertmanager", "mailpit")}
    return [OpsToolOut(**t.__dict__) for t in ops_tools(urls)]


# --- başvurular ve kurumlar -------------------------------------------------------------------------------

def _tenant(t: TenantSummary) -> OpsTenantOut:
    return OpsTenantOut(**{k: v for k, v in t.__dict__.items() if k != "usage"}, usage=metrics_out(t.usage),
                        customer_spend=round(t.customer_spend, 4))


@router.get("/applications", response_model=list[OpsTenantOut])
async def applications(_: SessionData = Depends(current_operator), svc: OpsConsoleService = Depends(get_ops_console)):
    return [_tenant(t) for t in await svc.applications()]


@router.post("/applications/{slug}/approve", response_model=OpsTenantOut)
async def approve(slug: str, op: SessionData = Depends(current_operator),
                  svc: OpsConsoleService = Depends(get_ops_console)):
    return _tenant(await svc.approve(slug, _actor(op)))


@router.post("/applications/{slug}/reject", status_code=204)
async def reject(slug: str, body: OpsReasonIn, op: SessionData = Depends(current_operator),
                 svc: OpsConsoleService = Depends(get_ops_console)):
    await svc.reject(slug, _actor(op), body.reason)


@router.get("/tenants", response_model=list[OpsTenantOut])
async def tenants(status: Literal["pending_approval", "provisioning", "active", "suspended", "rejected"] | None = None,
                  _: SessionData = Depends(current_operator), svc: OpsConsoleService = Depends(get_ops_console)):
    return [_tenant(t) for t in await svc.tenants(TenantStatus(status) if status else None, date.today())]


@router.get("/tenants/{slug}", response_model=OpsTenantDetailOut)
async def tenant(slug: str, _: SessionData = Depends(current_operator),
                 svc: OpsConsoleService = Depends(get_ops_console)):
    d = await svc.tenant(slug, date.today())
    return OpsTenantDetailOut(
        tenant=_tenant(d.summary),
        daily=[UsageDayOut(day=x.day, metrics=metrics_out(x.metrics),
                           by_model={k: v.requests for k, v in x.by_model.items()}) for x in d.daily],
        by_model=[NamedUsageOut(name=u.name, kind=u.kind, metrics=metrics_out(u.metrics)) for u in d.by_model],
        month_spend=round(d.month_spend, 4),
    )


@router.put("/tenants/{slug}/billing", response_model=OpsTenantOut)
async def set_billing(slug: str, body: OpsBillingIn, op: SessionData = Depends(current_operator),
                      svc: OpsConsoleService = Depends(get_ops_console)):
    """Kurum fiyatı ve aylık bütçe (ADR-030): LiteLLM takım bütçesi liste birimine çevrilerek yazılır."""
    return _tenant(await svc.set_billing(slug, body.price_factor, body.monthly_budget, _actor(op)))


@router.post("/tenants/{slug}/suspend", response_model=OpsSuspendOut)
async def suspend(slug: str, body: OpsReasonIn, op: SessionData = Depends(current_operator),
                  svc: OpsConsoleService = Depends(get_ops_console)):
    return OpsSuspendOut(keys_changed=await svc.suspend(slug, _actor(op), body.reason))


@router.post("/tenants/{slug}/reactivate", response_model=OpsSuspendOut)
async def reactivate(slug: str, op: SessionData = Depends(current_operator),
                     svc: OpsConsoleService = Depends(get_ops_console)):
    return OpsSuspendOut(keys_changed=await svc.reactivate(slug, _actor(op)))


# --- MCP onayı --------------------------------------------------------------------------------------------

@router.get("/mcp", response_model=list[OpsMcpOut])
async def mcp_pending(_: SessionData = Depends(current_operator), svc: OpsConsoleService = Depends(get_ops_console)):
    return [OpsMcpOut(**r) for r in await svc.mcp_pending()]


@router.post("/mcp/{connection_id}/review", status_code=204)
async def mcp_review(connection_id: UUID, body: OpsMcpReviewIn, op: SessionData = Depends(current_operator),
                     svc: OpsConsoleService = Depends(get_ops_console)):
    await svc.mcp_review(connection_id, body.approve, _actor(op), body.reason)


# --- liste fiyatları (ADR-030 eki) ------------------------------------------------------------------------

def _change(c: PriceChange | None) -> OpsPriceChangeOut | None:
    return OpsPriceChangeOut(**c.__dict__) if c else None


def _price(p: ModelPrice) -> OpsModelPriceOut:
    return OpsModelPriceOut(model=p.model, kind=p.kind, aliases=list(p.aliases), price_in=p.price_in,
                            price_out=p.price_out, initial_in=p.initial_in, initial_out=p.initial_out,
                            last_change=_change(p.last_change))


@router.get("/prices", response_model=OpsPricesOut)
async def prices(_: SessionData = Depends(current_operator), svc: PricingService = Depends(get_pricing)):
    return OpsPricesOut(currency=svc.currency, models=[_price(p) for p in await svc.prices()])


@router.get("/prices/{model}/history", response_model=list[OpsPriceChangeOut])
async def price_history(model: str, _: SessionData = Depends(current_operator),
                        svc: PricingService = Depends(get_pricing)):
    return [_change(c) for c in await svc.history(model)]


@router.put("/prices/{model}", response_model=OpsModelPriceOut)
async def set_price(model: str, body: OpsPriceIn, op: SessionData = Depends(current_operator),
                    svc: PricingService = Depends(get_pricing)):
    """Yeni liste fiyatı: geçmişe eklenir ve LiteLLM'e hemen yazılır; geçmiş harcama değişmez."""
    return _price(await svc.set_price(model, body.price_in, body.price_out, body.reason, _actor(op)))


# --- asistan sağlığı (ADR-032) ----------------------------------------------------------------------------

@router.get("/assistant-health", response_model=OpsAssistantHealthListOut)
async def assistant_health(days: int = 1, _: SessionData = Depends(current_operator),
                           svc: OpsHealthService = Depends(get_ops_health)):
    """Tüm kurumların asistanları: eşik aşanlar önce (bizim hatamız, yavaşlık, bulamadım). Yalnızca sayılar."""
    rows = await svc.overview(days)
    return OpsAssistantHealthListOut(days=days, thresholds=OpsHealthThresholdsOut(**svc.thresholds.__dict__),
                                     rows=[OpsAssistantHealthOut(**{**r.__dict__, "flags": list(r.flags)})
                                           for r in rows])


@router.get("/tenants/{slug}/assistant-health", response_model=AssistantHealthReportOut)
async def tenant_assistant_health(slug: str, days: int = 7, _: SessionData = Depends(current_operator),
                                  svc: OpsHealthService = Depends(get_ops_health)):
    """Kurumun asistan sağlığı: kurum yöneticisinin Analitik'te gördüğü raporun aynısı (içerik yok)."""
    if days not in PERIODS:
        raise AppError("validation_error", 422, f"days {PERIODS} olmalı")
    return health_report_out(await svc.tenant_report(slug, days, date.today()))


# --- kurum kısıtları (ADR-032 › 3b, docs/11) --------------------------------------------------------------

@router.get("/tenants/{slug}/limits", response_model=OpsLimitsOut)
async def tenant_limits(slug: str, _: SessionData = Depends(current_operator),
                        svc: OpsLimitsService = Depends(get_ops_limits)):
    """Kurumun kısıtları: varsayılan, kuruma özel değer, etkin değer, tek seferde en çok; son değişiklikler."""
    rows, changes = await svc.view(slug)
    return OpsLimitsOut(model_context=svc.model_context, rows=[OpsLimitOut(**r.__dict__) for r in rows],
                        changes=[OpsLimitChangeOut(**c.__dict__) for c in changes])


@router.put("/tenants/{slug}/limits/{key}", status_code=204)
async def set_tenant_limit(slug: str, key: str, body: OpsLimitIn, op: SessionData = Depends(current_operator),
                           svc: OpsLimitsService = Depends(get_ops_limits)):
    """Kuruma özel değer: tek seferde en çok iki katı, gerekçe zorunlu, denetim kaydı (make limit-set ile aynı)."""
    await svc.change(slug, key, body.value, body.reason, _actor(op))
    return Response(status_code=204)


@router.post("/tenants/{slug}/limits/{key}/reset", status_code=204)
async def reset_tenant_limit(slug: str, key: str, body: OpsReasonIn, op: SessionData = Depends(current_operator),
                             svc: OpsLimitsService = Depends(get_ops_limits)):
    """Kuruma özel değeri kaldır: platform varsayılanını izler."""
    await svc.reset(slug, key, body.reason, _actor(op))
    return Response(status_code=204)


# --- Kurum SSO'su (ADR-034) --------------------------------------------------------------------------------

@router.get("/sso", response_model=list[OpsSsoRowOut])
async def sso_queue(_: SessionData = Depends(current_operator), svc: OpsSsoService = Depends(get_ops_sso)):
    """Onay bekleyen SSO istekleri önce, sonra canlı bağlantılar. Sır dönmez."""
    return [OpsSsoRowOut(**r.__dict__) for r in await svc.queue()]


@router.get("/tenants/{slug}/sso", response_model=OpsSsoDetailOut)
async def tenant_sso(slug: str, _: SessionData = Depends(current_operator),
                     svc: OpsSsoService = Depends(get_ops_sso)):
    cfg, name, value = await svc.detail(slug)
    return OpsSsoDetailOut(status=status_label(cfg), config=config_out(cfg), dns_name=name, dns_value=value)


@router.post("/tenants/{slug}/sso/approve", status_code=204)
async def approve_sso(slug: str, body: OpsSsoNoteIn, op: SessionData = Depends(current_operator),
                      svc: OpsSsoService = Depends(get_ops_sso)):
    """Keycloak'ta kimlik sağlayıcıyı kurar, organizasyona alanıyla bağlar; istemci sırrı veritabanından silinir."""
    await svc.approve(slug, _actor(op), body.note)
    return Response(status_code=204)


@router.post("/tenants/{slug}/sso/reject", status_code=204)
async def reject_sso(slug: str, body: OpsReasonIn, op: SessionData = Depends(current_operator),
                     svc: OpsSsoService = Depends(get_ops_sso)):
    await svc.reject(slug, _actor(op), body.reason)
    return Response(status_code=204)


@router.post("/tenants/{slug}/sso/remove", status_code=204)
async def remove_sso(slug: str, body: OpsReasonIn, op: SessionData = Depends(current_operator),
                     svc: OpsSsoService = Depends(get_ops_sso)):
    """Keycloak'tan kaldırır: kurumun sağlayıcısıyla giriş biter; parola ve davet girişi sürer."""
    await svc.remove(slug, _actor(op), body.reason)
    return Response(status_code=204)
