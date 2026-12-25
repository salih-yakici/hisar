"""portal-api bağlaması — connections (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
import logging
from collections.abc import Awaitable, Callable

from fastapi import Depends, Request

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    api_bridge,
    get_api_bridge,
    get_api_secret_box,
    get_host_resolver,
    get_job_results,
    get_mcp_gateway,
    get_mcp_oauth_flows,
    get_mcp_oauth_server,
    get_oauth_secret_box,
    get_rate_limiter,
    get_scope,
)
from apps.shared.wiring.transaction import AppState, PgTenantScope, tenant_scope
from hisar_core.crypto import Crypto
from hisar_core.errors import AppError
from hisar_core.jobs import JobResults
from modules.connections.adapters.litellm_mcp import LiteLLMMcp
from modules.connections.adapters.openapi_reader import OpenApiSpecReader
from modules.connections.ports import ApiBridge, McpGateway, OAuthFlows, OAuthServer, RateLimiter
from modules.connections.services.api_connections_service import ApiConnectionsService
from modules.connections.services.api_operations_service import ApiOperationsService
from modules.connections.services.connection_access import ConnectionAccessService
from modules.connections.services.connection_health import ConnectionHealthService, HealthPoller
from modules.connections.services.mcp_service import McpService
from modules.connections.services.oauth_flow import McpOAuthFlow
from modules.connections.services.provisioning import ConnectionProvisioning
from modules.connections.services.tool_rules_service import ToolRulesService
from modules.connections.services.user_links import McpLinks
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.adapters.system_resolver import SystemResolver
from modules.platform.ports import (
    HostResolver,
)

log = logging.getLogger("hisar.portal")


def build_team_sync(state: AppState) -> McpService:
    """LiteLLM takım izni iş akışının servisi (M3 adım 5): yalnızca `sync_team` kullanılır."""
    s = get_portal_settings()
    return McpService(tenant_scope(state), LiteLLMMcp(state.http, **s.litellm_admin_kwargs()),
                      SystemResolver(), state.mcp_catalog, s.mcp_dev_host_set)


def build_provisioning(state: AppState) -> ConnectionProvisioning:
    """Bağlantı açma saga'sının adımları (DZ3 A3): LiteLLM sunucusu, deneme, telafi; sırlar `api-secrets` ile."""
    s = get_portal_settings()
    return ConnectionProvisioning(tenant_scope(state), LiteLLMMcp(state.http, **s.litellm_admin_kwargs()),
                                  state.mcp_catalog, get_oauth_secret_box(), api_bridge(state))


def get_tool_rules_service(scope: PgTenantScope = Depends(get_scope)) -> ToolRulesService:
    return ToolRulesService(scope)


def catalog_refresher(state: AppState) -> Callable[[], Awaitable[int]]:
    """Araç kataloğu yenileyici (ADR-048): saatte bir, bütün kiracılarda süresi dolan bağlantılar bağlı sistemden
    yeniden listelenir; master key yalnızca burada."""
    s = get_portal_settings()
    service = McpService(tenant_scope(state),
                         LiteLLMMcp(state.http, **s.litellm_admin_kwargs()),
                         SystemResolver(), state.mcp_catalog, s.mcp_dev_host_set)
    directory = PgTenantDirectory(state.sessions)

    async def refresh() -> int:
        ok = failed = 0
        for tenant_id in await directory.tenant_ids():
            a, b = await service.refresh_catalog(tenant_id)
            ok, failed = ok + a, failed + b
        if ok or failed:
            log.info("mcp.catalog_refreshed", extra={"connections": ok, "failed": failed})
        return ok
    return refresh


def health_poller(state: AppState) -> Callable[[], Awaitable[int]]:
    """MCP bağlantılarının zamanlanmış sağlık yoklaması (ARC)."""
    return HealthPoller(PgTenantDirectory(state.sessions), tenant_scope(state),
                        LiteLLMMcp(state.http, **get_portal_settings().litellm_admin_kwargs())).run


def get_api_connections_service(scope: PgTenantScope = Depends(get_scope),
                                bridge: ApiBridge = Depends(get_api_bridge),
                                resolver: HostResolver = Depends(get_host_resolver),
                                box: Crypto = Depends(get_api_secret_box),
                                results: JobResults = Depends(get_job_results)) -> ApiConnectionsService:
    return ApiConnectionsService(scope, bridge, resolver, box, results, OpenApiSpecReader(),
                                 get_portal_settings().mcp_dev_host_set)


def get_api_operations_service(scope: PgTenantScope = Depends(get_scope)) -> ApiOperationsService:
    return ApiOperationsService(scope)


def get_mcp_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                    gateway: McpGateway = Depends(get_mcp_gateway),
                    resolver: HostResolver = Depends(get_host_resolver),
                    oauth: OAuthServer | None = Depends(get_mcp_oauth_server),
                    box: Crypto | None = Depends(get_oauth_secret_box),
                    results: JobResults = Depends(get_job_results)) -> McpService:
    s = get_portal_settings()
    return McpService(scope, gateway, resolver, request.app.state.mcp_catalog, s.mcp_dev_host_set,
                      oauth, box, s.mcp_oauth_redirect_uri, results)


def get_check_bridge(request: Request) -> ApiBridge | None:
    """Köprüsüz kurulumda None: MCP bağlantılarının denetimi yine çalışır."""
    return api_bridge(request.app.state)


def get_connection_health(scope: PgTenantScope = Depends(get_scope), gateway: McpGateway = Depends(get_mcp_gateway),
                          limiter: RateLimiter = Depends(get_rate_limiter),
                          bridge: ApiBridge | None = Depends(get_check_bridge)) -> ConnectionHealthService:
    return ConnectionHealthService(scope, gateway, limiter, bridge)


def get_connection_access(scope: PgTenantScope = Depends(get_scope)) -> ConnectionAccessService:
    return ConnectionAccessService(scope)


def get_mcp_links(scope: PgTenantScope = Depends(get_scope),
                  gateway: McpGateway = Depends(get_mcp_gateway)) -> McpLinks:
    return McpLinks(scope, gateway)


def get_mcp_oauth(service: McpService = Depends(get_mcp_service), scope: PgTenantScope = Depends(get_scope),
                  gateway: McpGateway = Depends(get_mcp_gateway),
                  oauth: OAuthServer | None = Depends(get_mcp_oauth_server),
                  flows: OAuthFlows = Depends(get_mcp_oauth_flows),
                  box: Crypto | None = Depends(get_oauth_secret_box)) -> McpOAuthFlow:
    """Kullanıcı başına OAuth akışı (ADR-072); vekil ya da sır anahtarı yoksa kapalı."""
    if oauth is None or box is None:
        raise AppError("mcp_oauth_unsupported", 422, "Kullanıcı başına giriş bu kurulumda kapalı")
    return McpOAuthFlow(scope, gateway, oauth, flows, box, get_portal_settings().mcp_oauth_redirect_uri,
                        service.after_link)
