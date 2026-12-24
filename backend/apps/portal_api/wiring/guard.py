"""Koruma sayfasının bağlaması (KS adım 11): profil, taban ve etkinlik bileşimin kiracı işleminde (`PgTenantScope`,
guard tabloları + studio dar okuması + denetim kaydı); Dene, proje talimatı denetimi (KPT) ve durum guard-service'e
B3 HTTP (yargıç anahtarını yalnızca guard-service üretir, yönetim geçidi kuralı 9a). Kurum her zaman oturumdan
(kanıt), gövdeden değil."""
from __future__ import annotations

from uuid import UUID

from fastapi import Depends, Request

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_scope
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.identity import Principal
from modules.guard.adapters.http_checks import HttpGuardChecks
from modules.guard.adapters.http_status import HttpGuardStatus
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.contract import GuardChecks
from modules.guard.services.activity import ActivityService
from modules.guard.services.floor import FloorService
from modules.guard.services.profiles import ProfilesService
from modules.guard.services.status import GuardStatusService
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.services.users import actor_user_id


def _transport(request: Request) -> HttpGuardTransport:
    s = get_portal_settings()
    return HttpGuardTransport(request.app.state.http, s.guard_service_url, s.guard_service_token or "",
                              timeout_s=s.guard_timeout_s)


def get_profiles_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> ProfilesService:
    return ProfilesService(scope, request.app.state.guardrail_pack)


def get_floor_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> FloorService:
    return FloorService(scope, request.app.state.guardrail_pack)


def get_activity_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> ActivityService:
    return ActivityService(scope, PgTenantTimezones(request.app.state.sessions))


def get_guard_checks(request: Request) -> GuardChecks:
    return HttpGuardChecks(_transport(request))


def get_status_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> GuardStatusService:
    return GuardStatusService(scope, request.app.state.guardrail_pack, HttpGuardStatus(_transport(request)))


async def guard_actor_user(principal: Principal = Depends(current_principal),
                           scope: PgTenantScope = Depends(get_scope)) -> UUID | None:
    """Denetim kaydının ve `updated_by`'ın kullanıcısı (security Y11): oturumdaki kişinin kurumdaki kaydı."""
    async with scope(principal.tenant_id) as uow:
        return await actor_user_id(uow, principal)
