"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
import logging
from collections.abc import Callable
from types import SimpleNamespace
from uuid import UUID

import httpx
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import State

from apps.portal_api.adapters.http_service_probe import HttpServiceProbe
from apps.portal_api.adapters.redis_embed import RedisEmbedSessionStore
from apps.portal_api.config import PortalSettings, get_portal_settings
from apps.portal_api.views.ports import EmbedSessionStore, ServiceProbe
from apps.portal_api.wiring.events import EVENT_SUBSCRIPTIONS
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.crypto import Crypto, make_crypto, make_signer
from hisar_core.durable import DbosJobResults, DbosJobs
from hisar_core.errors import AppError, Shared
from hisar_core.jobs import JobEvents, JobResults
from hisar_core.limits.catalog import Limit
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.org_token import REQUESTER
from hisar_core.ratelimit import RedisRateLimiter
from modules.connections.adapters.http_api_bridge import HttpApiBridge
from modules.connections.adapters.http_oauth_server import HttpOAuthServer
from modules.connections.adapters.litellm_mcp import LiteLLMMcp
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.adapters.redis_oauth_flows import RedisOAuthFlows
from modules.connections.ports import ApiBridge, McpGateway, OAuthFlows, OAuthServer
from modules.conversations.adapters.agent_client import AgentModelChatClient, AgentServiceClient
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.conversations.contract import AssistantGateway, ModelGateway
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.harness.adapters.dbos_task_scheduler import DbosTaskScheduler
from modules.harness.adapters.http_runs import HttpRuns
from modules.harness.adapters.http_task_runs import HttpTaskRuns
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.harness.adapters.pydantic_context_validator import PydanticContextValidator
from modules.harness.ports import TaskRunStarter, TaskScheduler
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelCatalog
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.adapters.rag_client import RagServiceClient
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.contract import Library, SearchGateway
from modules.knowledge.ports import IngestQueue, RawDocuments
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.adapters.pg_tables import PgMarketplaceTables
from modules.marketplace.contract import Marketplace
from modules.marketplace.services.catalog import MarketplaceService
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.keycloak_oidc import KeycloakIdentityProviders, KeycloakOIDC
from modules.platform.adapters.keycloak_realm_admin import KeycloakRealmUsers
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_guardrails import LiteLLMGuardrails
from modules.platform.adapters.litellm_usage import LiteLLMUsage
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.adapters.redis_sessions import RedisLoginStateStore, RedisSessionStore
from modules.platform.adapters.smtp_notifier import SmtpNotifier, SmtpSecurity
from modules.platform.adapters.system_resolver import SystemResolver
from modules.platform.adapters.system_txt_resolver import SystemTxtResolver
from modules.platform.contract import CallKeys, model_labeler
from modules.platform.ports import (
    ApiKeyGateway,
    ChatKeyStore,
    GuardrailGateway,
    HostResolver,
    LoginStateStore,
    Notifier,
    RateLimiter,
    RealmAdmin,
    SessionStore,
    TenantDirectory,
    TxtResolver,
    UsageSource,
)
from modules.platform.services.org_tokens import OrgTokens
from modules.sandbox.adapters.pg_domains import PgDomainStore
from modules.sandbox.adapters.s3_files import S3SandboxFiles
from modules.sandbox.contract import SandboxDomains, SandboxFiles
from modules.sandbox.services.domains import SandboxDomainsService
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.voice.adapters.pg_tables import PgVoiceTables

log = logging.getLogger("hisar.portal")
# Süreç durumu: portal `app.state`; ops CLI ve betiklerde aynı adlı öznitelikler (SimpleNamespace)
AppState = State | SimpleNamespace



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


def get_session_store(request: Request) -> SessionStore:
    """Yenileme belirteci ve kurum belirteci önbelleği kasanın şifrelemesiyle (SG F2; call-keys anahtarı)."""
    s = get_portal_settings()
    return RedisSessionStore(request.app.state.redis, s.session_idle_s, s.session_max_s,
                             crypto=make_crypto("call-keys", None))


def get_org_tokens(request: Request) -> OrgTokens:
    """Oturumdan kurum belirteci (SG F2, ADR-092): iç servislere giden kullanıcı trafiği taşır."""
    return OrgTokens(get_session_store(request), get_identity_provider(request),
                     request.app.state.limit_defaults[Limit.IDENTITY_OUTAGE_GRACE_S])


def get_login_state_store(request: Request) -> LoginStateStore:
    return RedisLoginStateStore(request.app.state.redis, get_portal_settings().login_state_ttl_s)


def get_rate_limiter(request: Request) -> RateLimiter:
    return RedisRateLimiter(request.app.state.redis)


def get_directory(request: Request) -> TenantDirectory:
    return PgTenantDirectory(request.app.state.sessions)


def assistant_roles(cat: ModelCatalog) -> Callable[[UUID], frozenset[str]]:
    """Kiracı → asistanda / playground'da seçebileceği roller (inference `available_models`, H18)."""
    return lambda tenant_id: frozenset(m.role for m in cat.available_models(tenant_id))


def get_model_catalog() -> ModelCatalog:
    """Rol → model adı (models.toml, ortamın arka ucu; ADR-026). Süreç başına bir kez okunur."""
    s = get_portal_settings()
    return catalog(s.models_file, s.model_backend)


def tenant_scope(state: AppState) -> PgTenantScope:
    """Portal'ın kiracı kapsamı: iş kuyruğu, denetim kaydı ve onay platform sözleşmesinden (HS) enjekte edilir."""
    return PgTenantScope(state.sessions, state.limit_defaults, state.jobs_client, audit=PgAuditLog,
                         approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables,
                         knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables,
                         conversations=PgConversationsTables, evals=PgEvalStore, marketplace=PgMarketplaceTables,
                         voice=PgVoiceTables)


def get_scope(request: Request) -> PgTenantScope:
    return tenant_scope(request.app.state)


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


def get_api_key_gateway(request: Request) -> ApiKeyGateway:
    s = get_portal_settings()
    return LiteLLMAdmin(request.app.state.http, **s.litellm_admin_kwargs(),
                        models=get_model_catalog())


def get_object_store(request: Request) -> RawDocuments:
    s = get_portal_settings()
    if getattr(request.app.state, "documents_bucket", None) is None:
        if not s.documents_store_secret:
            raise RuntimeError("DOCUMENTS_STORE_SECRET tanımlı değil (portal-docs kullanıcısı, infra/.env)")
        request.app.state.documents_bucket = S3Bucket(
            S3Config(s.objectstore_endpoint, s.documents_store_user, s.documents_store_secret, s.objectstore_secure),
            s.documents_bucket)
    return S3ObjectStore(request.app.state.documents_bucket)


def get_ingest_queue(request: Request) -> IngestQueue:
    return DbosIngestQueue(request.app.state.jobs_client)


def get_search_gateway(request: Request) -> SearchGateway:
    s = get_portal_settings()
    return RagServiceClient(request.app.state.http, s.rag_service_url, s.rag_service_token or "",
                            timeout_s=s.internal_http_timeout_s)


def get_assistant_gateway(request: Request) -> AssistantGateway:
    return AgentServiceClient(HttpRuns(request.app.state.agent_http))


def get_model_gateway(request: Request) -> ModelGateway:
    s = get_portal_settings()
    return AgentModelChatClient(request.app.state.http, s.agent_service_url, s.agent_timeout_s)


def get_chat_key_store(request: Request) -> ChatKeyStore:
    return RedisChatKeyStore(request.app.state.redis, make_crypto("call-keys", None))


def get_call_keys(keys: ApiKeyGateway = Depends(get_api_key_gateway),
                  key_store: ChatKeyStore = Depends(get_chat_key_store),
                  limiter: RateLimiter = Depends(get_rate_limiter)) -> CallKeys:
    """Kurumun kısa ömürlü çağrı anahtarı ve dakikalık sınır (platform sözleşmesi, H20 adım 9)."""
    return CallKeysAdapter(keys, key_store, limiter)


def get_task_runs(request: Request) -> TaskRunStarter:
    """Görev koşusu ve onay kararı: agent-service'in /v1/runs ucu (OT O1–O2)."""
    return HttpTaskRuns(request.app.state.agent_http)


def get_task_scheduler(request: Request) -> TaskScheduler:
    """Otonom görev zamanlaması (OT O1): DBOS'un kendi zamanlayıcısı, portalın DBOS istemcisiyle."""
    return DbosTaskScheduler(request.app.state.jobs_client)


def get_marketplace(request: Request) -> Marketplace:
    """Ajan pazaryeri (MP adım 3): katalog + kurulum; değerler harness'in doğrulayıcısıyla."""
    state = request.app.state

    def events(session: AsyncSession) -> JobEvents:   # kaldırma olayı kurulumla aynı transaction'da (MP adım 4b)
        return JobEvents(DbosJobs(session, state.jobs_client), EVENT_SUBSCRIPTIONS)

    return MarketplaceService(PgMarketplaceStore(state.sessions, events, PgAuditLog),
                              PgTenantLimits(state.sessions, state.limit_defaults),
                              PydanticContextValidator(PgLibrary(state.sessions), PgToolCatalog(state.sessions,
                                                                                                   PgAuditLog)))


def get_library(request: Request) -> Library:
    return PgLibrary(request.app.state.sessions)


def get_features() -> dict[str, bool]:
    """Arayüzün bilmesi gereken platform anahtarları (/auth/me)."""
    s = get_portal_settings()
    # Anlamsal koruyucu (AK) geçitte `guard` rolü olan kurulumda (sunucu) çalışır; Koruma ekranı bilgi kutusu
    semantic_guard = catalog(s.models_file, s.model_backend).has("guard")
    return {"chat_streaming": s.chat_streaming, "code_exec": s.sandbox_enabled, "semantic_guard": semantic_guard,
            "browser": s.sandbox_enabled and s.browser_enabled}


def get_embed_session_store(request: Request) -> EmbedSessionStore:
    return RedisEmbedSessionStore(request.app.state.redis)


def get_sandbox_files(request: Request) -> SandboxFiles | None:
    """Sandbox dosyaları (ADR-042); sır tanımsızsa None (kod çalıştırması için ham ek saklanmaz)."""
    s = get_portal_settings()
    if not s.sandbox_files_secret:
        return None
    if getattr(request.app.state, "sandbox_bucket", None) is None:
        request.app.state.sandbox_bucket = S3Bucket(
            S3Config(s.objectstore_endpoint, s.sandbox_files_user, s.sandbox_files_secret, s.objectstore_secure),
            s.sandbox_bucket)
    return S3SandboxFiles(request.app.state.sandbox_bucket)


def get_mcp_gateway(request: Request) -> McpGateway:
    s = get_portal_settings()
    return LiteLLMMcp(request.app.state.http, **s.litellm_admin_kwargs())


def get_host_resolver() -> HostResolver:
    return SystemResolver()


def api_bridge(state: AppState) -> ApiBridge | None:

    """api-bridge istemcisi; köprü sırları yoksa None (REST API bağlantısı kapalı)."""
    s = get_portal_settings()
    if not (s.api_bridge_secret and s.api_bridge_token):
        return None
    return HttpApiBridge(state.http, s.api_bridge_url, s.api_bridge_secret, s.api_bridge_token,
                         timeout_s=s.internal_http_timeout_s)


def get_api_bridge(request: Request) -> ApiBridge:
    bridge = api_bridge(request.app.state)
    if bridge is None:
        raise AppError("api_bridge_disabled", 503,
                       "REST API bağlantısı bu kurulumda kapalı (API_BRIDGE_SECRET, API_BRIDGE_TOKEN)")
    return bridge


def get_job_results(request: Request) -> JobResults:
    """Kuyruktaki işin sonucunu bekleyen (bağlantı açma saga'sı, DZ3 A3)."""
    return DbosJobResults(request.app.state.jobs_client)


def get_api_secret_box() -> Crypto:
    crypto = make_crypto("api-secrets", get_portal_settings().api_secrets_key)     # kasada transit (SG F1.7)
    if crypto is None:
        raise AppError("api_bridge_disabled", 503, "REST API bağlantısı bu kurulumda kapalı (API_SECRETS_KEY)")
    return crypto


def get_mcp_oauth_server(request: Request) -> OAuthServer | None:
    """Kullanıcı başına OAuth (ADR-072): çıkış vekili yoksa kapalı (None). Geliştirme ana makineleri doğrudan."""
    egress = getattr(request.app.state, "egress_http", None)
    if egress is None:
        return None
    return HttpOAuthServer(egress, request.app.state.http, get_portal_settings().mcp_dev_host_set)


def get_mcp_oauth_flows(request: Request) -> OAuthFlows:
    return RedisOAuthFlows(request.app.state.redis)


def get_oauth_secret_box() -> Crypto | None:
    """OAuth istemci sırrı aynı anahtarla (`api-secrets`) şifrelenir; yoksa kullanıcı / karma kip kapalı."""
    return make_crypto("api-secrets", get_portal_settings().api_secrets_key)


def get_guardrail_gateway(request: Request) -> GuardrailGateway:
    s = get_portal_settings()
    return LiteLLMGuardrails(request.app.state.http, **s.litellm_admin_kwargs())


def get_usage_source(request: Request) -> UsageSource:
    s = get_portal_settings()
    return LiteLLMUsage(request.app.state.http, *s.litellm_admin())


def get_txt_resolver() -> TxtResolver:
    return SystemTxtResolver()


def usage_model_label(catalog: ModelCatalog):
    """Bugünkü adlar (modeller + takma adlar) aynen; eski rol adı → rolün güncel adı (ADR-026 öncesi kayıtlar);
    eski önekli ad → güncel ad (H18: bp → hisar)."""
    current = {m.name for m in catalog.models.values()} | set(catalog.aliases.values())
    roles = {role: catalog.name(role) for role in catalog.roles}
    return model_labeler(current, roles, catalog.legacy_names())


def get_service_probe(request: Request) -> ServiceProbe:
    s = get_portal_settings()
    return HttpServiceProbe(request.app.state.http, {
        "gateway": f"{s.litellm_base_url.rstrip('/')}/health/liveliness",
        "search": f"{s.rag_service_url.rstrip('/')}/health",
        "agent": f"{s.agent_service_url.rstrip('/')}/health",
    }, request.app.state.jobs_client)


def get_sandbox_domains(request: Request) -> SandboxDomains:
    """Sandbox ağ izin listesi (M1 adım 2): sandbox modülünün servisi; denetim kaydı aynı transaction'da."""
    state = request.app.state
    return SandboxDomainsService(PgDomainStore(state.sessions, PgAuditLog),
                                 PgTenantLimits(state.sessions, state.limit_defaults))
