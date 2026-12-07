"""Operatör konsolu uçları (ADR-029). Yalnızca ops ana makinesindeki ops-api süreci yükler (apps.ops_api.main);
müşteri portal-api'sinde bu yollar yoktur. Her değişiklik denetim kaydında `ops:<e-posta>` ile görünür."""
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from apps.ops_api.api.schemas import (
    OpsAssistantHealthListOut,
    OpsAssistantHealthOut,
    OpsBillingIn,
    OpsCapacityOut,
    OpsHealthThresholdsOut,
    OpsLimitChangeOut,
    OpsLimitIn,
    OpsLimitOut,
    OpsLimitsOut,
    OpsMcpOut,
    OpsMcpReviewIn,
    OpsMeOut,
    OpsModelPriceOut,
    OpsModelsOut,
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
)
from apps.ops_api.config import get_ops_settings
from apps.ops_api.dependencies import (
    get_ops_auth_service,
    get_ops_capacity,
    get_ops_console,
    get_ops_health,
    get_ops_limits,
    get_ops_sso,
    get_pricing,
)
from apps.ops_api.views.capacity import OpsCapacityService
from apps.ops_api.views.health import PERIODS, OpsHealthService
from apps.shared.api.schemas import AssistantHealthReportOut, LogoutOut, NamedUsageOut, UsageDayOut
from apps.shared.api.sso import config_out
from apps.shared.api.usage import health_report_out, metrics_out
from apps.shared.http import client_ip, cookie_name
from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.errors import AppError
from modules.inference.contract import ModelCatalog, ModelPrice, PriceChange, Pricing
from modules.platform.contract import TenantStatus
from modules.platform.domain.operator import (
    CATALOG_EDITOR_ROLE,
    OPERATOR_ROLE,
    TenantSummary,
    operator_actor,
    ops_tools,
    require_console_role,
)
from modules.platform.domain.session import SessionData
from modules.platform.domain.sso import status_label
from modules.platform.services.login import LoginService
from modules.platform.services.ops_console import OpsConsoleService
from modules.platform.services.ops_limits import OpsLimitsService
from modules.platform.services.ops_sso import OpsSsoService


def _session_cookie() -> str:
    return cookie_name("hisar_ops_session", secure=get_ops_settings().session_cookie_secure)


def _login_cookie() -> str:
    return cookie_name("hisar_ops_login", secure=get_ops_settings().session_cookie_secure)

auth_router = APIRouter(prefix="/auth")
router = APIRouter(prefix="/ops")


async def current_operator(request: Request, auth: LoginService = Depends(get_ops_auth_service)) -> SessionData:
    return await auth.session(request.cookies.get(_session_cookie()))


async def platform_operator(op: SessionData = Depends(current_operator)) -> SessionData:
    """Kurum, kısıt, fiyat, bileşen araçları: yalnızca platform-operator (katalog editörü giremez, SK)."""
    require_console_role(op.roles, OPERATOR_ROLE)
    return op


async def catalog_operator(op: SessionData = Depends(current_operator)) -> SessionData:
    """Şablon kataloğu (SK): platform-operator ya da catalog-editor."""
    require_console_role(op.roles, OPERATOR_ROLE, CATALOG_EDITOR_ROLE)
    return op


def operator_of(op: SessionData) -> str:
    return operator_actor(op.email, op.subject)


# --- giriş ------------------------------------------------------------------------------------------------

@auth_router.get("/login")
async def login(request: Request, next: str | None = None, auth: LoginService = Depends(get_ops_auth_service)):
    s = get_ops_settings()
    start = await auth.begin_login(next or "/ops", client_ip(request))
    response = RedirectResponse(start.authorize_url, 302)
    response.set_cookie(_login_cookie(), start.browser_binding, max_age=s.login_state_ttl_s, httponly=True,
                        samesite="lax", secure=s.session_cookie_secure, path="/")      # __Host- Path=/ ister (Y7)
    return response


@auth_router.get("/callback")
async def callback(request: Request, code: str | None = None, state: str | None = None,
                   auth: LoginService = Depends(get_ops_auth_service)):
    s = get_ops_settings()
    try:
        if not code or not state:
            raise AppError("invalid_login_state", 400, "Giriş tamamlanamadı; yeniden dene")
        sid, next_path = await auth.complete_login(code, state, request.cookies.get(_login_cookie()),
                                                   client_ip(request))
    except AppError as exc:
        # Tarayıcı Keycloak'tan buraya döner: ham JSON yerine konsolun giriş sayfası, nedeniyle (rol yok, OTP yok)
        response = RedirectResponse(f"{s.ops_url}/ops/login?{urlencode({'error': exc.code})}", 302)
        response.delete_cookie(_login_cookie(), path="/", secure=s.session_cookie_secure, httponly=True)
        return response
    response = RedirectResponse(f"{s.ops_url}{next_path}", 302)
    response.set_cookie(_session_cookie(), sid, max_age=s.ops_session_max_s, httponly=True,
                        samesite="strict", secure=s.session_cookie_secure, path="/")
    response.delete_cookie(_login_cookie(), path="/", secure=s.session_cookie_secure, httponly=True)
    return response


@auth_router.post("/logout", response_model=LogoutOut)
async def logout(request: Request, auth: LoginService = Depends(get_ops_auth_service)):
    response = JSONResponse(LogoutOut(logout_url=await auth.logout(request.cookies.get(_session_cookie())))
                            .model_dump())
    response.delete_cookie(_session_cookie(), path="/", secure=get_ops_settings().session_cookie_secure,
                           httponly=True)
    return response


@router.get("/me", response_model=OpsMeOut)
async def me(op: SessionData = Depends(current_operator), pricing: Pricing = Depends(get_pricing)):
    return OpsMeOut(email=op.email, currency=pricing.currency, roles=list(op.roles))


@router.get("/tools", response_model=list[OpsToolOut])
async def tools(_: SessionData = Depends(platform_operator)):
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
async def applications(_: SessionData = Depends(platform_operator), svc: OpsConsoleService = Depends(get_ops_console)):
    return [_tenant(t) for t in await svc.applications()]


@router.post("/applications/{slug}/approve", response_model=OpsTenantOut)
async def approve(slug: str, op: SessionData = Depends(platform_operator),
                  svc: OpsConsoleService = Depends(get_ops_console)):
    return _tenant(await svc.approve(slug, operator_of(op)))


@router.post("/applications/{slug}/reject", status_code=204)
async def reject(slug: str, body: OpsReasonIn, op: SessionData = Depends(platform_operator),
                 svc: OpsConsoleService = Depends(get_ops_console)):
    await svc.reject(slug, operator_of(op), body.reason)


@router.get("/tenants", response_model=list[OpsTenantOut])
async def tenants(status: Literal["pending_approval", "provisioning", "active", "suspended", "rejected"] | None = None,
                  _: SessionData = Depends(platform_operator), svc: OpsConsoleService = Depends(get_ops_console)):
    today = datetime.now(UTC).date()          # LiteLLM takım günleri UTC (BK K2); süreç saatine bağlı değil
    return [_tenant(t) for t in await svc.tenants(TenantStatus(status) if status else None, today)]


@router.get("/tenants/{slug}", response_model=OpsTenantDetailOut)
async def tenant(slug: str, _: SessionData = Depends(platform_operator),
                 svc: OpsConsoleService = Depends(get_ops_console)):
    d = await svc.tenant(slug, datetime.now(UTC).date())     # LiteLLM takım günleri UTC (BK K2)
    return OpsTenantDetailOut(
        tenant=_tenant(d.summary),
        daily=[UsageDayOut(day=x.day, metrics=metrics_out(x.metrics),
                           by_model={k: v.requests for k, v in x.by_model.items()}) for x in d.daily],
        by_model=[NamedUsageOut(name=u.name, kind=u.kind, metrics=metrics_out(u.metrics)) for u in d.by_model],
        month_spend=round(d.month_spend, 4),
    )


@router.put("/tenants/{slug}/billing", response_model=OpsTenantOut)
async def set_billing(slug: str, body: OpsBillingIn, op: SessionData = Depends(platform_operator),
                      svc: OpsConsoleService = Depends(get_ops_console)):
    """Kurum fiyatı ve aylık bütçe (ADR-030): LiteLLM takım bütçesi liste birimine çevrilerek yazılır."""
    return _tenant(await svc.set_billing(slug, body.price_factor, body.monthly_budget, operator_of(op)))


@router.post("/tenants/{slug}/suspend", response_model=OpsSuspendOut)
async def suspend(slug: str, body: OpsReasonIn, op: SessionData = Depends(platform_operator),
                  svc: OpsConsoleService = Depends(get_ops_console)):
    return OpsSuspendOut(keys_changed=await svc.suspend(slug, operator_of(op), body.reason))


@router.post("/tenants/{slug}/reactivate", response_model=OpsSuspendOut)
async def reactivate(slug: str, op: SessionData = Depends(platform_operator),
                     svc: OpsConsoleService = Depends(get_ops_console)):
    return OpsSuspendOut(keys_changed=await svc.reactivate(slug, operator_of(op)))


# --- MCP onayı --------------------------------------------------------------------------------------------

@router.get("/mcp", response_model=list[OpsMcpOut])
async def mcp_pending(_: SessionData = Depends(platform_operator), svc: OpsConsoleService = Depends(get_ops_console)):
    return [OpsMcpOut(**r) for r in await svc.mcp_pending()]


@router.post("/mcp/{connection_id}/review", status_code=204)
async def mcp_review(connection_id: UUID, body: OpsMcpReviewIn, op: SessionData = Depends(platform_operator),
                     svc: OpsConsoleService = Depends(get_ops_console)):
    await svc.mcp_review(connection_id, approve=body.approve, actor=operator_of(op), note=body.reason)


# --- liste fiyatları (ADR-030 eki) ------------------------------------------------------------------------

def _change(c: PriceChange | None) -> OpsPriceChangeOut | None:
    return OpsPriceChangeOut(**c.__dict__) if c else None


def _price(p: ModelPrice) -> OpsModelPriceOut:
    return OpsModelPriceOut(model=p.model, kind=p.kind, aliases=list(p.aliases), price_in=p.price_in,
                            price_out=p.price_out, initial_in=p.initial_in, initial_out=p.initial_out,
                            last_change=_change(p.last_change))


@router.get("/prices", response_model=OpsPricesOut)
async def prices(_: SessionData = Depends(platform_operator), svc: Pricing = Depends(get_pricing)):
    return OpsPricesOut(currency=svc.currency, models=[_price(p) for p in await svc.prices()])


@router.get("/prices/{model}/history", response_model=list[OpsPriceChangeOut])
async def price_history(model: str, _: SessionData = Depends(platform_operator),
                        svc: Pricing = Depends(get_pricing)):
    return [_change(c) for c in await svc.history(model)]


@router.put("/prices/{model}", response_model=OpsModelPriceOut)
async def set_price(model: str, body: OpsPriceIn, op: SessionData = Depends(platform_operator),
                    svc: Pricing = Depends(get_pricing)):
    """Yeni liste fiyatı: geçmişe eklenir ve LiteLLM'e hemen yazılır; geçmiş harcama değişmez."""
    return _price(await svc.set_price(model, body.price_in, body.price_out, body.reason, operator_of(op)))


@router.get("/models", response_model=OpsModelsOut)
async def models(_: SessionData = Depends(platform_operator), catalog: ModelCatalog = Depends(get_model_catalog)):
    """Model kataloğu (ADR-026 eki, salt okunur): durum, rol, takma ad, GPU payı; değişiklik models.toml'dan."""
    return OpsModelsOut.of(catalog)


# --- canlı kapasite (ADR-087) -----------------------------------------------------------------------------

@router.get("/capacity", response_model=list[OpsCapacityOut])
async def capacity(_: SessionData = Depends(platform_operator), svc: OpsCapacityService = Depends(get_ops_capacity)):
    """Etkin kurumların kapısı: çalışan ve sırada bekleyen kök koşu, eşzamanlı sınır. Yalnızca sayılar."""
    return [OpsCapacityOut(**r.__dict__) for r in await svc.tenants()]


# --- asistan sağlığı (ADR-032) ----------------------------------------------------------------------------

@router.get("/assistant-health", response_model=OpsAssistantHealthListOut)
async def assistant_health(days: int = 1, _: SessionData = Depends(platform_operator),
                           svc: OpsHealthService = Depends(get_ops_health)):
    """Tüm kurumların asistanları: eşik aşanlar önce (bizim hatamız, yavaşlık, bulamadım). Yalnızca sayılar."""
    rows = await svc.overview(days)
    return OpsAssistantHealthListOut(days=days, thresholds=OpsHealthThresholdsOut(**svc.thresholds.__dict__),
                                     rows=[OpsAssistantHealthOut.model_validate({**r.__dict__, "flags": list(r.flags)})
                                           for r in rows])


@router.get("/tenants/{slug}/assistant-health", response_model=AssistantHealthReportOut)
async def tenant_assistant_health(slug: str, days: int = 7, _: SessionData = Depends(platform_operator),
                                  svc: OpsHealthService = Depends(get_ops_health)):
    """Kurumun asistan sağlığı: kurum yöneticisinin Analitik'te gördüğü raporun aynısı (içerik yok)."""
    if days not in PERIODS:
        raise AppError("validation_error", 422, f"days {PERIODS} olmalı")
    return health_report_out(await svc.tenant_report(slug, days))


# --- kurum kısıtları (ADR-032 › 3b, docs/11) --------------------------------------------------------------

@router.get("/tenants/{slug}/limits", response_model=OpsLimitsOut)
async def tenant_limits(slug: str, _: SessionData = Depends(platform_operator),
                        svc: OpsLimitsService = Depends(get_ops_limits)):
    """Kurumun kısıtları: varsayılan, kuruma özel değer, etkin değer, tek seferde en çok; son değişiklikler."""
    rows, changes = await svc.view(slug)
    return OpsLimitsOut(model_context=svc.model_context, rows=[OpsLimitOut(**r.__dict__) for r in rows],
                        changes=[OpsLimitChangeOut(**c.__dict__) for c in changes])


@router.put("/tenants/{slug}/limits/{key}", status_code=204)
async def set_tenant_limit(slug: str, key: str, body: OpsLimitIn, op: SessionData = Depends(platform_operator),
                           svc: OpsLimitsService = Depends(get_ops_limits)):
    """Kuruma özel değer: tek seferde en çok iki katı, gerekçe zorunlu, denetim kaydı (make limit-set ile aynı)."""
    await svc.change(slug, key, body.value, body.reason, operator_of(op))
    return Response(status_code=204)


@router.post("/tenants/{slug}/limits/{key}/reset", status_code=204)
async def reset_tenant_limit(slug: str, key: str, body: OpsReasonIn, op: SessionData = Depends(platform_operator),
                             svc: OpsLimitsService = Depends(get_ops_limits)):
    """Kuruma özel değeri kaldır: platform varsayılanını izler."""
    await svc.reset(slug, key, body.reason, operator_of(op))
    return Response(status_code=204)


# --- Kurum SSO'su (ADR-034) --------------------------------------------------------------------------------

@router.get("/sso", response_model=list[OpsSsoRowOut])
async def sso_queue(_: SessionData = Depends(platform_operator), svc: OpsSsoService = Depends(get_ops_sso)):
    """Onay bekleyen SSO istekleri önce, sonra canlı bağlantılar. Sır dönmez."""
    return [OpsSsoRowOut(**r.__dict__) for r in await svc.queue()]


@router.get("/tenants/{slug}/sso", response_model=OpsSsoDetailOut)
async def tenant_sso(slug: str, _: SessionData = Depends(platform_operator),
                     svc: OpsSsoService = Depends(get_ops_sso)):
    cfg, name, value = await svc.detail(slug)
    return OpsSsoDetailOut(status=status_label(cfg), config=config_out(cfg), dns_name=name, dns_value=value)


@router.post("/tenants/{slug}/sso/approve", status_code=204)
async def approve_sso(slug: str, body: OpsSsoNoteIn, op: SessionData = Depends(platform_operator),
                      svc: OpsSsoService = Depends(get_ops_sso)):
    """Kimlik sağlayıcıyı kurumun Keycloak realm'ine kurar; istemci sırrı veritabanından silinir."""
    await svc.approve(slug, operator_of(op), body.note)
    return Response(status_code=204)


@router.post("/tenants/{slug}/sso/reject", status_code=204)
async def reject_sso(slug: str, body: OpsReasonIn, op: SessionData = Depends(platform_operator),
                     svc: OpsSsoService = Depends(get_ops_sso)):
    await svc.reject(slug, operator_of(op), body.reason)
    return Response(status_code=204)


@router.post("/tenants/{slug}/sso/remove", status_code=204)
async def remove_sso(slug: str, body: OpsReasonIn, op: SessionData = Depends(platform_operator),
                     svc: OpsSsoService = Depends(get_ops_sso)):
    """Keycloak'tan kaldırır: kurumun sağlayıcısıyla giriş biter; parola ve davet girişi sürer."""
    await svc.remove(slug, operator_of(op), body.reason)
    return Response(status_code=204)
