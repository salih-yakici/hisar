"""portal-api bağlaması — platform (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
from collections.abc import Awaitable
from uuid import UUID

import httpx
from fastapi import Depends, Request

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    get_api_key_gateway,
    get_guardrail_gateway,
    get_host_resolver,
    get_rate_limiter,
    get_scope,
    get_session_store,
)
from apps.portal_api.wiring.connections import get_mcp_service, get_tool_rules_service
from apps.portal_api.wiring.knowledge import get_collection_archive
from apps.portal_api.wiring.studio import get_archive_service, get_publishing_service, get_skills_service
from apps.portal_api.wiring.tasks import get_action_approvals, get_task_autonomy
from apps.shared.config import PortalSettings
from apps.shared.http import cookie_name
from apps.shared.wiring.transaction import AppState, PgTenantScope, tenant_scope
from hisar_core.crypto import make_signer
from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.org_token import REQUESTER
from modules.connections.services.mcp_service import McpService
from modules.connections.services.tool_rules_service import ToolRulesService
from modules.guard.adapters.storage_masker import StorageUnitMasker
from modules.guard.contract import Pack
from modules.harness.services.action_approvals import ActionApprovalsService
from modules.harness.services.task_autonomy import TaskAutonomyService
from modules.knowledge.services.collection_archive import CollectionArchive
from modules.platform.adapters.keycloak_oidc import KeycloakIdentityProviders, KeycloakOIDC
from modules.platform.adapters.keycloak_realm_admin import KeycloakRealmUsers
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.adapters.redis_sessions import RedisLoginStateStore
from modules.platform.adapters.smtp_notifier import SmtpNotifier, SmtpSecurity
from modules.platform.adapters.system_txt_resolver import SystemTxtResolver
from modules.platform.contract import ChangeRequest
from modules.platform.domain.session import SessionData
from modules.platform.ports import (
    ApiKeyGateway,
    GuardrailGateway,
    HostResolver,
    IdentityProviders,
    LoginStateStore,
    Notifier,
    RateLimiter,
    RealmAdmin,
    SessionStore,
    TenantDirectory,
    TxtResolver,
)
from modules.platform.services.access import AccessService
from modules.platform.services.access_history import AccessHistoryService
from modules.platform.services.api_keys import ApiKeysService
from modules.platform.services.change_requests import Applier, ChangeRequestsService
from modules.platform.services.groups import GroupsService
from modules.platform.services.guardrails import GuardrailsService
from modules.platform.services.login import LoginService
from modules.platform.services.login_policies import TenantMembership
from modules.platform.services.me import MeService
from modules.platform.services.notification import NotificationService
from modules.platform.services.org_tokens import OrgTokens
from modules.platform.services.roles import RolesService
from modules.platform.services.signup import SignupService
from modules.platform.services.sso import SsoService
from modules.platform.services.tenant import TenantService
from modules.platform.services.users import UsersService
from modules.studio.services.archive import AssistantArchive
from modules.studio.services.publishing import AssistantPublishingService
from modules.studio.services.skills import SkillsService

_SESSION = "hisar_session"


def session_cookie() -> str:
    return cookie_name(_SESSION, secure=get_portal_settings().session_cookie_secure)


def session_id(request: Request) -> str | None:
    return request.cookies.get(session_cookie())


async def current_session(request: Request, store: SessionStore = Depends(get_session_store)) -> SessionData:
    sid = session_id(request)
    data = await store.get(sid) if sid else None
    if data is None:
        raise AppError("not_authenticated", 401, "Giriş yapman gerekiyor")
    return data


# --- kimlik, oturum ve bildirim sağlayıcıları ------------------------------------------------------------------------
def get_identity_provider(request: Request) -> KeycloakIdentityProviders:
    """Uygulama ömrü boyunca tek nesne: realm başına sağlayıcı ve JWKS önbelleği korunur (Ö7, YT1)."""
    if getattr(request.app.state, "oidc", None) is None:
        request.app.state.oidc = build_identity_providers(request.app.state.http)
    return request.app.state.oidc


def build_identity_providers(http: httpx.AsyncClient) -> KeycloakIdentityProviders:
    """Başvuru realm'i (istemci sırrı) + kurum realm'leri (kasada imzalı istemci kimliği; YT1, ADR-092)."""
    s = get_portal_settings()
    signer = make_signer("portal-client")

    def tenant_realm(realm: str) -> KeycloakOIDC:
        if signer is None:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE,
                                  "Kurum realm'i girişi kasa ister (portal-client anahtarı)")
        return KeycloakOIDC(http, public_url=s.keycloak_public_url, internal_url=s.keycloak_backchannel_url,
                            realm=realm, client_id=REQUESTER, client_secret="",
                            redirect_uri=f"{s.portal_api_url}/auth/callback", post_logout_uri=f"{s.portal_url}/",
                            scope="openid email profile", client_assertion=signer.sign_jwt)
    return KeycloakIdentityProviders(build_identity_provider(http), tenant_realm)


def build_identity_provider(http: httpx.AsyncClient) -> KeycloakOIDC:
    s = get_portal_settings()
    return KeycloakOIDC(
        http,
        public_url=s.keycloak_public_url,
        internal_url=s.keycloak_backchannel_url,
        realm=s.keycloak_realm,
        client_id=s.kc_portal_client_id,
        client_secret=s.kc_portal_client_secret or "",
        redirect_uri=f"{s.portal_api_url}/auth/callback",
        post_logout_uri=f"{s.portal_url}/",
    )


def get_org_tokens(request: Request) -> OrgTokens:
    """Oturumdan kurum belirteci (SG F2, ADR-092): iç servislere giden kullanıcı trafiği taşır."""
    return OrgTokens(get_session_store(request), get_identity_provider(request),
                     request.app.state.limit_defaults[Limit.IDENTITY_OUTAGE_GRACE_S])


def get_login_state_store(request: Request) -> LoginStateStore:
    return RedisLoginStateStore(request.app.state.redis, get_portal_settings().login_state_ttl_s)


def get_directory(request: Request) -> TenantDirectory:
    return PgTenantDirectory(request.app.state.sessions)


def smtp_security(s: PortalSettings) -> SmtpSecurity:
    return SmtpSecurity(s.smtp_starttls, s.smtp_ssl, s.smtp_user, s.smtp_password)


def get_notifier() -> Notifier:
    """SMTP: yalnızca bildirim iş akışı kullanır (workflows/platform/notify); servisler işi kuyruğa koyar."""
    s = get_portal_settings()
    return SmtpNotifier(s.smtp_host, s.smtp_port, s.smtp_from, s.portal_url, s.ops_console_url, smtp_security(s))


def get_identity_users(request: Request) -> RealmAdmin:
    """Kurum realm'inin kullanıcıları (YT1): uygulama ömrü boyunca tek nesne, realm başına belirteç önbelleği."""
    if getattr(request.app.state, "realm_users", None) is None:
        s = get_portal_settings()
        signer = make_signer("portal-client")
        request.app.state.realm_users = KeycloakRealmUsers(
            request.app.state.http, internal_url=s.keycloak_backchannel_url, public_url=s.keycloak_public_url,
            portal_url=s.portal_url, sign_assertion=signer.sign_jwt if signer else None)
    return request.app.state.realm_users


def get_txt_resolver() -> TxtResolver:
    return SystemTxtResolver()


def get_auth_service(
    request: Request,
    idp: IdentityProviders = Depends(get_identity_provider),
    sessions: SessionStore = Depends(get_session_store),
    login_states: LoginStateStore = Depends(get_login_state_store),
    directory: TenantDirectory = Depends(get_directory),
    scope: PgTenantScope = Depends(get_scope),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> LoginService:
    """Portal girişi (M6: tek giriş servisi, kurum üyeliği politikası)."""
    per_minute = request.app.state.limit_defaults[Limit.LOGIN_PER_MINUTE_PER_IP]
    return LoginService(idp, sessions, login_states, limiter, per_minute, TenantMembership(directory, scope),
                        resolve_realm=directory.realm_slug_for_email, resolve_sso=directory.sso_slug_for_email)


def get_me_service(
    directory: TenantDirectory = Depends(get_directory), scope: PgTenantScope = Depends(get_scope)
) -> MeService:
    return MeService(directory, scope)


def get_access_service(scope: PgTenantScope = Depends(get_scope)) -> AccessService:
    return AccessService(scope)


def get_tenant_service(scope: PgTenantScope = Depends(get_scope)) -> TenantService:
    return TenantService(scope)


def build_notifications(state: AppState) -> NotificationService:
    return NotificationService(tenant_scope(state), get_notifier(), get_portal_settings().ops_notify_email,
                               storage_masker(getattr(state, "guardrail_pack", None)))


def get_signup_service(
    request: Request,
    directory: TenantDirectory = Depends(get_directory),
    scope: PgTenantScope = Depends(get_scope),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> SignupService:
    return SignupService(directory, scope, limiter, request.app.state.limit_defaults,
                         get_portal_settings().ops_notify_email)


def get_users_service(
    scope: PgTenantScope = Depends(get_scope),
    identities: RealmAdmin = Depends(get_identity_users),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> UsersService:
    return UsersService(scope, identities, limiter)


def get_roles_service(scope: PgTenantScope = Depends(get_scope),
                      identities: RealmAdmin = Depends(get_identity_users)) -> RolesService:
    """Kurum rolleri (YT2): portalın kurum realm'i yönetim kimliği."""
    return RolesService(scope, identities, identities)


def get_access_history_service(scope: PgTenantScope = Depends(get_scope)) -> AccessHistoryService:
    """Erişim geçmişi (EG): merkezi denetim kaydından rol ve yetki olayları."""
    return AccessHistoryService(scope)


def get_groups_service(scope: PgTenantScope = Depends(get_scope),
                       identities: RealmAdmin = Depends(get_identity_users)) -> GroupsService:
    """Kurum grupları (YT2 K1): kaynak kurum realm'i."""
    return GroupsService(scope, identities, identities)


def get_api_keys_service(
    scope: PgTenantScope = Depends(get_scope),
    gateway: ApiKeyGateway = Depends(get_api_key_gateway),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> ApiKeysService:
    return ApiKeysService(scope, gateway, limiter)


def get_guardrails_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                           gateway: GuardrailGateway = Depends(get_guardrail_gateway)) -> GuardrailsService:
    return GuardrailsService(scope, gateway, request.app.state.guardrail_pack)


def storage_masker(pack: Pack | None) -> StorageUnitMasker | None:
    """conversations'ın `StorageMasker`'ı ve platformun `TextMasker`'ı (M5 K1 a; KS adım 17: kurallar guard'ın
    varsayılan profili ∪ tabanı, çağıranın işleminde): desen paketi yoksa yok (soru saklanmaz, paylaşım kapanır)."""
    return StorageUnitMasker(pack) if pack is not None else None


def get_sso_service(scope: PgTenantScope = Depends(get_scope), txt: TxtResolver = Depends(get_txt_resolver),
                    hosts: HostResolver = Depends(get_host_resolver)) -> SsoService:
    s = get_portal_settings()
    return SsoService(scope, txt, hosts, keycloak_public_url=s.keycloak_public_url,
                      realm=s.keycloak_realm, dev_hosts=s.sso_dev_host_set, dev_verified_domains=s.sso_dev_domain_set)


def get_change_requests_service(scope: PgTenantScope = Depends(get_scope),
                                assistants: AssistantPublishingService = Depends(get_publishing_service),
                                skills: SkillsService = Depends(get_skills_service),
                                mcp: McpService = Depends(get_mcp_service),
                                rules: ToolRulesService = Depends(get_tool_rules_service),
                                autonomy: TaskAutonomyService = Depends(get_task_autonomy),
                                actions: ActionApprovalsService = Depends(get_action_approvals),
                                collections: CollectionArchive = Depends(get_collection_archive),
                                archive: AssistantArchive = Depends(get_archive_service),
                                ) -> ChangeRequestsService:
    """Dört göz (ADR-052): onaylanan istek, işlemin sahibi servise döner."""
    def payload_id(cr: ChangeRequest, key: str) -> UUID:
        return UUID(cr.payload[key])
    def resource_delete(a: Principal, cr: ChangeRequest) -> Awaitable[object]:
        """YT3 K13: kaynak düzeyinde istenen kalıcı silme; aynı servis çağrısı, onaylayanın adıyla."""
        delete = collections.delete if cr.payload["resource"] == "collection" else archive.delete
        return delete(a, payload_id(cr, "id"), approved=cr)
    appliers: dict[str, Applier] = {
        "assistant_publish": lambda a, cr: assistants.publish(a, payload_id(cr, "assistant_id"), cr.payload.get("note"),
                                                              cr.payload.get("target", "all"), approved=cr),
        "assistant_promote": lambda a, cr: assistants.promote(a, payload_id(cr, "assistant_id"), approved=cr),
        "skill_publish": lambda a, cr: skills.publish(a, cr.payload["slug"], cr.payload.get("note"), approved=cr),
        "mcp_write_tools": lambda a, cr: mcp.set_tools(a, payload_id(cr, "connection_id"), cr.payload["tools"],
                                                       cr.payload["write_tools"], approved=cr),
        "tool_rules": rules.apply_change,
        "task_autonomy": autonomy.apply,                    # OT O3: görev kademe 3
        "agent_action": actions.apply,                      # KK-B: asistan işlemine ikinci onay
        "resource_delete": resource_delete,                 # YT3 K13: kaynak düzeyinde kalıcı silme
        "publish_rules": lambda a, cr: assistants.save_publish_rules(
            a, cr.payload["min_eval_score"], require_eval=cr.payload["require_eval"],
            flags={k: v for k, v in cr.payload.items() if k in ("publish", "write", "skills", "rules")}, approved=cr),
    }
    return ChangeRequestsService(scope, appliers)
