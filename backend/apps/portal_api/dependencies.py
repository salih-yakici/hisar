"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
import logging
from uuid import UUID

from fastapi import Depends, Request

from apps.portal_api.adapters.evaluation import eval_scope
from apps.portal_api.adapters.redis_embed import RedisEmbedSessionStore
from apps.portal_api.adapters.search_key import PortalSearchKeys
from apps.portal_api.adapters.status_probe import HttpServiceProbe
from apps.portal_api.config import get_portal_settings
from apps.portal_api.views.assistant_health_service import AssistantHealthService
from apps.portal_api.views.assistant_insights_service import AssistantInsightsService
from apps.portal_api.views.embed_service import EmbedService
from apps.portal_api.views.integrity_service import DanglingReferences
from apps.portal_api.views.ports import EmbedSessionStore, ServiceProbe
from apps.portal_api.views.run_trace_service import RunTraceService
from apps.portal_api.views.usage_service import UsageService
from apps.portal_api.wiring.events import EVENT_SUBSCRIPTIONS, PORTAL_APP
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core import metrics
from hisar_core.archive import bounds_from
from hisar_core.durable import DbosJobs, DbosRetention
from hisar_core.errors import AppError
from hisar_core.jobs import JobEvents, Schedule
from hisar_core.limits import Limit
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.secretbox import SecretBox
from modules.connections.adapters.bridge_client import HttpApiBridge
from modules.connections.adapters.litellm_mcp import LiteLLMMcp
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.ports import ApiBridge, McpGateway
from modules.connections.services.api_connections_service import ApiConnectionsService
from modules.connections.services.mcp_service import McpService
from modules.connections.services.tool_rules_service import ToolRulesService
from modules.conversations.adapters.agent_client import AgentServiceClient, ModelChatClient
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.conversations.contract import AssistantGateway, ModelGateway
from modules.conversations.services.attachments import AttachmentService
from modules.conversations.services.chat import ChatService
from modules.conversations.services.chat_calls import CallSender, ChatCalls
from modules.conversations.services.conversations import ConversationService
from modules.conversations.services.feedback import FeedbackService
from modules.conversations.services.question_insights import QuestionInsightsService
from modules.evaluation.adapters.case_import import SpreadsheetCaseImporter
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.evaluation.adapters.probe import RunsAssistantProbe
from modules.evaluation.contract import Evaluations
from modules.evaluation.services.evaluation_service import EvaluationService
from modules.evaluation.services.runner import EvalRunner
from modules.harness.adapters.context_config import PydanticContextValidator
from modules.harness.adapters.http_runs import HttpRuns
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.harness.services.files import FilesService
from modules.harness.services.webhooks import WebhooksService
from modules.inference.adapters.litellm_models import LiteLLMModels
from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.adapters.pg_reconcile_log import PgReconcileLog
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelCatalog
from modules.inference.services.reconciler import ModelReconciler
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.document_reader import ParsingDocumentReader
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.adapters.rag_client import RagServiceClient
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.contract import Library
from modules.knowledge.ports import IngestQueue, RawDocuments, SearchGateway
from modules.knowledge.services.collection_search import CollectionSearchService
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.contract import Marketplace
from modules.marketplace.services.catalog import MarketplaceService
from modules.platform.adapters.call_keys import PlatformCallKeys
from modules.platform.adapters.dns_resolver import SystemResolver
from modules.platform.adapters.dns_txt import SystemTxtResolver
from modules.platform.adapters.keycloak_admin import KeycloakUserAdmin
from modules.platform.adapters.keycloak_oidc import KeycloakOIDC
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
from modules.platform.adapters.storage_masker import GuardrailStorageMasker
from modules.platform.contract import CallKeys, model_labeler
from modules.platform.ports import (
    ApiKeyGateway,
    ChatKeyStore,
    GuardrailGateway,
    HostResolver,
    IdentityProvider,
    IdentityUsers,
    LoginStateStore,
    Notifier,
    RateLimiter,
    SessionStore,
    TenantDirectory,
    TxtResolver,
    UsageSource,
)
from modules.platform.services.access import AccessService
from modules.platform.services.api_keys import ApiKeysService
from modules.platform.services.change_requests import ChangeRequestsService
from modules.platform.services.guardrails import GuardrailsService
from modules.platform.services.login import LoginService
from modules.platform.services.login_policies import TenantMembership
from modules.platform.services.me import MeService
from modules.platform.services.notification import NotificationService
from modules.platform.services.signup import SignupService
from modules.platform.services.sso import SsoService
from modules.platform.services.tenant import TenantService
from modules.platform.services.users import UsersService
from modules.platform.workflows.retention import IdempotencyRetention
from modules.sandbox.adapters.pg_domains import PgDomainStore
from modules.sandbox.adapters.s3_files import S3SandboxFiles
from modules.sandbox.contract import SandboxDomains, SandboxFiles
from modules.sandbox.services.domains import SandboxDomainsService
from modules.studio.adapters.assistant_facts import StudioAssistantFacts
from modules.studio.adapters.avatar_image import normalize_avatar
from modules.studio.adapters.avatar_svg import preset_svg
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.studio.contract import Template
from modules.studio.services.appearance import AssistantAppearanceService
from modules.studio.services.definitions import AssistantDefinitionsService
from modules.studio.services.dependencies import DependenciesService
from modules.studio.services.publishing import AssistantPublishingService
from modules.studio.services.settings import AgentSettingsService, GeneralAssistantService
from modules.studio.services.skills import SkillsService

log = logging.getLogger("hisar.portal")


def get_identity_provider(request: Request) -> IdentityProvider:
    """Uygulama ömrü boyunca tek nesne: JWKS önbelleği istekler arasında korunur (Ö7)."""
    if getattr(request.app.state, "oidc", None) is None:
        request.app.state.oidc = build_identity_provider(request.app.state.http)
    return request.app.state.oidc


def build_identity_provider(http) -> KeycloakOIDC:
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
    s = get_portal_settings()
    return RedisSessionStore(request.app.state.redis, s.session_idle_s, s.session_max_s)


def get_login_state_store(request: Request) -> LoginStateStore:
    return RedisLoginStateStore(request.app.state.redis, get_portal_settings().login_state_ttl_s)


def get_rate_limiter(request: Request) -> RateLimiter:
    return RedisRateLimiter(request.app.state.redis)


def get_directory(request: Request) -> TenantDirectory:
    return PgTenantDirectory(request.app.state.sessions)


def assistant_roles(cat: ModelCatalog):
    """Kiracı → asistanda / playground'da seçebileceği roller (inference `available_models`, H18)."""
    return lambda tenant_id: frozenset(m.role for m in cat.available_models(tenant_id))


def get_model_catalog() -> ModelCatalog:
    """Rol → model adı (models.toml, ortamın arka ucu; ADR-026). Süreç başına bir kez okunur."""
    s = get_portal_settings()
    return catalog(s.models_file, s.model_backend)


def tenant_scope(state) -> PgTenantScope:
    """Portal'ın kiracı kapsamı: iş kuyruğu, denetim kaydı ve onay platform sözleşmesinden (HS) enjekte edilir."""
    return PgTenantScope(state.sessions, state.limit_defaults, state.jobs_client, audit=PgAuditLog,
                         approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables,
                         knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables,
                         conversations=PgConversationsTables, evals=PgEvalStore)


def get_scope(request: Request) -> PgTenantScope:
    return tenant_scope(request.app.state)


def get_auth_service(
    request: Request,
    idp: IdentityProvider = Depends(get_identity_provider),
    sessions: SessionStore = Depends(get_session_store),
    login_states: LoginStateStore = Depends(get_login_state_store),
    directory: TenantDirectory = Depends(get_directory),
    scope: PgTenantScope = Depends(get_scope),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> LoginService:
    """Portal girişi (M6: tek giriş servisi, kurum üyeliği politikası)."""
    per_minute = request.app.state.limit_defaults[Limit.LOGIN_PER_MINUTE_PER_IP]
    return LoginService(idp, sessions, login_states, limiter, per_minute, TenantMembership(directory, scope))


def get_me_service(
    directory: TenantDirectory = Depends(get_directory), scope: PgTenantScope = Depends(get_scope)
) -> MeService:
    return MeService(directory, scope)


def get_access_service(scope: PgTenantScope = Depends(get_scope)) -> AccessService:
    return AccessService(scope)


def get_tenant_service(scope: PgTenantScope = Depends(get_scope)) -> TenantService:
    return TenantService(scope)


def smtp_security(s) -> SmtpSecurity:
    return SmtpSecurity(s.smtp_starttls, s.smtp_ssl, s.smtp_user, s.smtp_password)


def get_notifier() -> Notifier:
    """SMTP: yalnızca bildirim iş akışı kullanır (workflows/platform/notify); servisler işi kuyruğa koyar."""
    s = get_portal_settings()
    return SmtpNotifier(s.smtp_host, s.smtp_port, s.smtp_from, s.portal_url, s.ops_console_url, smtp_security(s))


def build_team_sync(state) -> McpService:
    """LiteLLM takım izni iş akışının servisi (M3 adım 5): yalnızca `sync_team` kullanılır."""
    s = get_portal_settings()
    return McpService(tenant_scope(state), LiteLLMMcp(state.http, base_url=s.litellm_base_url,
                                                      master_key=s.litellm_master_key or ""),
                      SystemResolver(), state.mcp_catalog, s.mcp_dev_host_set)


def build_notifications(state) -> NotificationService:
    return NotificationService(tenant_scope(state), get_notifier(),
                               get_portal_settings().ops_notify_email)


def get_signup_service(
    request: Request,
    directory: TenantDirectory = Depends(get_directory),
    scope: PgTenantScope = Depends(get_scope),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> SignupService:
    return SignupService(directory, scope, limiter, request.app.state.limit_defaults,
                         get_portal_settings().ops_notify_email)


def get_identity_users(request: Request) -> IdentityUsers:
    s = get_portal_settings()
    return KeycloakUserAdmin(
        request.app.state.http,
        internal_url=s.keycloak_backchannel_url, realm=s.keycloak_realm,
        client_id=s.kc_users_client_id, client_secret=s.kc_users_client_secret or "",
        portal_client_id=s.kc_portal_client_id, redirect_uri=f"{s.portal_api_url}/auth/login",
    )


def get_users_service(
    scope: PgTenantScope = Depends(get_scope),
    identities: IdentityUsers = Depends(get_identity_users),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> UsersService:
    return UsersService(scope, identities, limiter)


def get_api_key_gateway(request: Request) -> ApiKeyGateway:
    s = get_portal_settings()
    return LiteLLMAdmin(request.app.state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "",
                        models=get_model_catalog())


def get_api_keys_service(
    scope: PgTenantScope = Depends(get_scope),
    gateway: ApiKeyGateway = Depends(get_api_key_gateway),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> ApiKeysService:
    return ApiKeysService(scope, gateway, limiter)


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


def get_collections_service(
    scope: PgTenantScope = Depends(get_scope), store: RawDocuments = Depends(get_object_store)
) -> CollectionsService:
    return CollectionsService(scope, store)


def get_documents_service(
    scope: PgTenantScope = Depends(get_scope),
    store: RawDocuments = Depends(get_object_store),
    queue: IngestQueue = Depends(get_ingest_queue),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> DocumentsService:
    return DocumentsService(scope, store, queue, limiter, get_portal_settings().document_view_max_sections)


def get_search_gateway(request: Request) -> SearchGateway:
    s = get_portal_settings()
    return RagServiceClient(request.app.state.http, s.rag_service_url, s.rag_service_token or "")


def get_assistant_gateway(request: Request) -> AssistantGateway:
    return AgentServiceClient(HttpRuns(request.app.state.agent_http))


def get_model_gateway(request: Request) -> ModelGateway:
    s = get_portal_settings()
    return ModelChatClient(request.app.state.http, s.agent_service_url, s.agent_timeout_s)


def get_chat_key_store(request: Request) -> ChatKeyStore:
    return RedisChatKeyStore(request.app.state.redis)


def get_call_keys(keys: ApiKeyGateway = Depends(get_api_key_gateway),
                  key_store: ChatKeyStore = Depends(get_chat_key_store),
                  limiter: RateLimiter = Depends(get_rate_limiter)) -> CallKeys:
    """Kurumun kısa ömürlü çağrı anahtarı ve dakikalık sınır (platform sözleşmesi, H20 adım 9)."""
    return PlatformCallKeys(keys, key_store, limiter)


def get_search_service(
    scope: PgTenantScope = Depends(get_scope),
    gateway: SearchGateway = Depends(get_search_gateway),
    limiter: RateLimiter = Depends(get_rate_limiter),
    call_keys: CallKeys = Depends(get_call_keys),
) -> CollectionSearchService:
    return CollectionSearchService(scope, gateway, limiter, PortalSearchKeys(scope, call_keys))


def chat_calls(skills, scope: PgTenantScope) -> ChatCalls:
    return ChatCalls(scope, frozenset(skills), get_model_catalog().name, assistant_roles(get_model_catalog()))


def get_chat_service(
    request: Request,
    scope: PgTenantScope = Depends(get_scope),
    call_keys: CallKeys = Depends(get_call_keys),
    assistants: AssistantGateway = Depends(get_assistant_gateway),
    models: ModelGateway = Depends(get_model_gateway),
) -> ChatService:
    s = get_portal_settings()
    return ChatService(scope, call_keys, assistants, models, frozenset(request.app.state.skills),
                       streaming=s.chat_streaming, model_name=get_model_catalog().name,
                       assistant_models=assistant_roles(get_model_catalog()))


def get_dependencies_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> DependenciesService:
    return DependenciesService(scope, request.app.state.skills)


def get_tool_rules_service(scope: PgTenantScope = Depends(get_scope)) -> ToolRulesService:
    return ToolRulesService(scope)


def get_marketplace(request: Request) -> Marketplace:
    """Ajan pazaryeri (MP adım 3): katalog + kurulum; değerler harness'in doğrulayıcısıyla."""
    state = request.app.state

    def events(session):                       # kaldırma olayı kurulumla aynı transaction'da (MP adım 4b)
        return JobEvents(DbosJobs(session, state.jobs_client), EVENT_SUBSCRIPTIONS)

    return MarketplaceService(PgMarketplaceStore(state.sessions, events),
                              PgTenantLimits(state.sessions, state.limit_defaults),
                              PydanticContextValidator(PgLibrary(state.sessions), PgToolCatalog(state.sessions,
                                                                                                   PgAuditLog)))


def get_webhooks_service(scope: PgTenantScope = Depends(get_scope)) -> WebhooksService:
    return WebhooksService(scope, get_portal_settings().mcp_dev_host_set)


def get_library(request: Request) -> Library:
    return PgLibrary(request.app.state.sessions)


def get_evaluation_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                           call_keys: CallKeys = Depends(get_call_keys),
                           assistants: AssistantGateway = Depends(get_assistant_gateway),
                           models: ModelGateway = Depends(get_model_gateway),
                           library: Library = Depends(get_library)) -> Evaluations:
    """evaluation modülü (H19): portalın kiracı işlemi; asistan çağrısı harness `Runs` + platform `CallKeys`
    (H20 adım 9, §15.23 kapandı), portal sohbetinden bağımsız."""
    importer = SpreadsheetCaseImporter(bounds_from(request.app.state.limit_defaults))
    probe = RunsAssistantProbe(chat_calls(request.app.state.skills, scope),
                               CallSender(call_keys, assistants, models, streaming=False))
    return EvaluationService(eval_scope(scope, StudioAssistantFacts), importer, probe, library, PORTAL_APP,
                             get_portal_settings().eval_suggest_batch)


def build_eval_runner(state) -> EvalRunner:
    """İşçi için (istek yok): web ile aynı bağlama, uygulama durumundan."""
    s = get_portal_settings()
    scope = tenant_scope(state)
    issuer = LiteLLMAdmin(state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "",
                          models=get_model_catalog())
    sender = CallSender(PlatformCallKeys(issuer, RedisChatKeyStore(state.redis), RedisRateLimiter(state.redis)),
                        AgentServiceClient(HttpRuns(state.agent_http)),
                        ModelChatClient(state.http, s.agent_service_url, s.agent_timeout_s), streaming=False)
    return EvalRunner(eval_scope(scope, StudioAssistantFacts),
                      RunsAssistantProbe(chat_calls(state.skills, scope), sender))


def build_schedules(state) -> list[Schedule]:
    """portal-api'nin zamanlanmış işleri (DBOS, H17): idempotency saklama, araç kataloğu yenileme."""
    directory = PgTenantDirectory(state.sessions)
    scope = tenant_scope(state)
    retention = DbosRetention(state.jobs_client, state.limit_defaults[Limit.DBOS_RETENTION_DAYS])
    return [Schedule("platform.idempotency_retention", "*/5 * * * *", IdempotencyRetention(directory, scope).run),
            Schedule("platform.dbos_retention", "17 3 * * *", retention.run),
            Schedule("platform.dangling_references", "*/15 * * * *", DanglingReferences(directory, scope).run),
            Schedule("connections.refresh_tools", "23 * * * *", _catalog_refresher(state)),
            Schedule("inference.reconcile_models", "*/5 * * * *", build_model_reconciler(state.http, state.engine).run)]


def build_model_reconciler(http, engine) -> ModelReconciler:
    """Model uzlaştırıcısı (H18): LiteLLM = katalog + güncel fiyat; katalog dışı model silinir. Zamanlanmış iş ve
    `make models-sync`; ana anahtar yalnızca portal-api'de (security Z4)."""
    s = get_portal_settings()
    cat = get_model_catalog()
    master = s.litellm_master_key or ""
    return ModelReconciler(cat, PgModelPriceLog(engine),
                           LiteLLMModels(http, base_url=s.litellm_base_url, master_key=master),
                           LiteLLMAdmin(http, base_url=s.litellm_base_url, master_key=master, models=cat),
                           PgReconcileLog(engine), metrics.observe_reconciled)


def _catalog_refresher(state):
    """Araç kataloğu yenileyici (ADR-048): saatte bir, bütün kiracılarda süresi dolan bağlantılar bağlı sistemden
    yeniden listelenir; master key yalnızca burada."""
    s = get_portal_settings()
    service = McpService(tenant_scope(state),
                         LiteLLMMcp(state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or ""),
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


def get_features() -> dict[str, bool]:
    """Arayüzün bilmesi gereken platform anahtarları (/auth/me)."""
    return {"chat_streaming": get_portal_settings().chat_streaming}


def get_skills_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> SkillsService:
    return SkillsService(scope, request.app.state.skills)


def get_assistant_templates(request: Request) -> dict[str, Template]:
    return request.app.state.catalog


def get_assistants_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> AssistantDefinitionsService:
    """studio (M4): asistan tanımı; yayın ve görünüm ayrı servisler."""
    return AssistantDefinitionsService(scope, request.app.state.catalog, request.app.state.skills,
                                       assistant_models=assistant_roles(get_model_catalog()))


def get_publishing_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> AssistantPublishingService:
    return AssistantPublishingService(scope, request.app.state.skills)


def get_appearance_service(scope: PgTenantScope = Depends(get_scope)) -> AssistantAppearanceService:
    return AssistantAppearanceService(scope, normalize_avatar)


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


def get_embed_service(
    scope: PgTenantScope = Depends(get_scope),
    keys: ApiKeyGateway = Depends(get_api_key_gateway),
    assistants: AssistantGateway = Depends(get_assistant_gateway),
    key_store: ChatKeyStore = Depends(get_chat_key_store),
    sessions: EmbedSessionStore = Depends(get_embed_session_store),
    limiter: RateLimiter = Depends(get_rate_limiter),
    files: SandboxFiles | None = Depends(get_sandbox_files),
) -> EmbedService:
    s = get_portal_settings()
    return EmbedService(scope, keys, assistants, key_store, sessions, limiter, max_ttl_s=s.embed_session_max_ttl_s,
                        messages_per_minute=s.embed_messages_per_minute,
                        sessions_per_minute=s.embed_sessions_per_minute, public_url=s.public_api_url,
                        streaming=s.chat_streaming, render_avatar=preset_svg, files=files)


def get_mcp_gateway(request: Request) -> McpGateway:
    s = get_portal_settings()
    return LiteLLMMcp(request.app.state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "")


def get_host_resolver() -> HostResolver:
    return SystemResolver()


def get_api_bridge(request: Request) -> ApiBridge:
    s = get_portal_settings()
    if not s.api_bridge_secret:
        raise AppError("api_bridge_unavailable", 503, "REST API bağlantısı bu kurulumda kapalı (API_BRIDGE_SECRET)")
    return HttpApiBridge(request.app.state.http, s.api_bridge_url, s.api_bridge_secret)


def get_api_secret_box() -> SecretBox:
    key = get_portal_settings().api_secrets_key
    if not key:
        raise AppError("api_bridge_unavailable", 503, "REST API bağlantısı bu kurulumda kapalı (API_SECRETS_KEY)")
    return SecretBox(key)


def get_api_connections_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                                gateway: McpGateway = Depends(get_mcp_gateway),
                                bridge: ApiBridge = Depends(get_api_bridge),
                                resolver: HostResolver = Depends(get_host_resolver),
                                box: SecretBox = Depends(get_api_secret_box)) -> ApiConnectionsService:
    s = get_portal_settings()
    service = McpService(scope, gateway, resolver, request.app.state.mcp_catalog, s.mcp_dev_host_set)
    return ApiConnectionsService(scope, gateway, bridge, resolver, box, service.probe, s.mcp_dev_host_set)


def get_mcp_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                    gateway: McpGateway = Depends(get_mcp_gateway),
                    resolver: HostResolver = Depends(get_host_resolver)) -> McpService:
    return McpService(scope, gateway, resolver, request.app.state.mcp_catalog,
                      get_portal_settings().mcp_dev_host_set)


def get_guardrail_gateway(request: Request) -> GuardrailGateway:
    s = get_portal_settings()
    return LiteLLMGuardrails(request.app.state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "")


def get_guardrails_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                           gateway: GuardrailGateway = Depends(get_guardrail_gateway)) -> GuardrailsService:
    return GuardrailsService(scope, gateway, request.app.state.guardrail_pack)


def get_usage_source(request: Request) -> UsageSource:
    s = get_portal_settings()
    return LiteLLMUsage(request.app.state.http, s.litellm_base_url, s.litellm_master_key or "")


def get_usage_service(
    scope: PgTenantScope = Depends(get_scope),
    usage: UsageSource = Depends(get_usage_source),
    keys: ApiKeyGateway = Depends(get_api_key_gateway),
) -> UsageService:
    return UsageService(scope, usage, keys, usage_model_label(get_model_catalog()))


def get_conversation_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                             chat: ChatService = Depends(get_chat_service)) -> ConversationService:
    return ConversationService(scope, chat, storage_masker(request.app.state.guardrail_pack))


def storage_masker(pack) -> GuardrailStorageMasker | None:
    """conversations'ın `StorageMasker`'ı (M5 K1 a): desen paketi yoksa yok (soru saklanmaz, paylaşım kapanır)."""
    return GuardrailStorageMasker(pack) if pack is not None else None


def get_feedback_service(request: Request, scope: PgTenantScope = Depends(get_scope)) -> FeedbackService:
    return FeedbackService(scope, storage_masker(request.app.state.guardrail_pack))


def get_attachment_service(scope: PgTenantScope = Depends(get_scope),
                           limiter: RateLimiter = Depends(get_rate_limiter),
                           files: SandboxFiles | None = Depends(get_sandbox_files)) -> AttachmentService:
    return AttachmentService(scope, limiter, ParsingDocumentReader(), files)


def get_files_service(scope: PgTenantScope = Depends(get_scope),
                      files: SandboxFiles | None = Depends(get_sandbox_files)) -> FilesService:
    return FilesService(scope, files)


def get_agent_settings_service(scope: PgTenantScope = Depends(get_scope)) -> AgentSettingsService:
    return AgentSettingsService(scope)


def get_general_assistant_service(scope: PgTenantScope = Depends(get_scope)) -> GeneralAssistantService:
    return GeneralAssistantService(scope)


def get_question_insights_service(scope: PgTenantScope = Depends(get_scope)) -> QuestionInsightsService:
    s = get_portal_settings()
    return QuestionInsightsService(scope, s.question_retention_days, s.question_topic_min_people)


def get_txt_resolver() -> TxtResolver:
    return SystemTxtResolver()


def get_sso_service(scope: PgTenantScope = Depends(get_scope), txt: TxtResolver = Depends(get_txt_resolver),
                    hosts: HostResolver = Depends(get_host_resolver)) -> SsoService:
    s = get_portal_settings()
    return SsoService(scope, txt, hosts, keycloak_public_url=s.keycloak_public_url,
                      realm=s.keycloak_realm, dev_hosts=s.sso_dev_host_set, dev_verified_domains=s.sso_dev_domain_set)


def get_assistant_insights_service(scope: PgTenantScope = Depends(get_scope),
                                   usage: UsageSource = Depends(get_usage_source)) -> AssistantInsightsService:
    return AssistantInsightsService(scope, usage,
                                    AssistantHealthService(scope, get_portal_settings().assistant_run_retention_days))


def get_assistant_health_service(scope: PgTenantScope = Depends(get_scope)) -> AssistantHealthService:
    return AssistantHealthService(scope, get_portal_settings().assistant_run_retention_days)


def get_run_trace_service(scope: PgTenantScope = Depends(get_scope)) -> RunTraceService:
    return RunTraceService(scope, get_portal_settings().assistant_run_retention_days)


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


def get_change_requests_service(scope: PgTenantScope = Depends(get_scope),
                                assistants: AssistantPublishingService = Depends(get_publishing_service),
                                skills: SkillsService = Depends(get_skills_service),
                                mcp: McpService = Depends(get_mcp_service),
                                rules: ToolRulesService = Depends(get_tool_rules_service)) -> ChangeRequestsService:
    """Dört göz (ADR-052): onaylanan istek, işlemin sahibi servise döner."""
    def payload_id(cr, key):
        return UUID(cr.payload[key])
    appliers = {
        "assistant_publish": lambda a, cr: assistants.publish(a, payload_id(cr, "assistant_id"), cr.payload.get("note"),
                                                              cr.payload.get("target", "all"), approved=cr),
        "assistant_promote": lambda a, cr: assistants.promote(a, payload_id(cr, "assistant_id"), approved=cr),
        "skill_publish": lambda a, cr: skills.publish(a, cr.payload["slug"], cr.payload.get("note"), approved=cr),
        "mcp_write_tools": lambda a, cr: mcp.set_tools(a, payload_id(cr, "connection_id"), cr.payload["tools"],
                                                       cr.payload["write_tools"], approved=cr),
        "tool_rules": rules.apply_change,
        "publish_rules": lambda a, cr: assistants.save_publish_rules(
            a, cr.payload["min_eval_score"], cr.payload["require_eval"],
            {k: v for k, v in cr.payload.items() if k in ("publish", "write", "skills", "rules")}, approved=cr),
    }
    return ChangeRequestsService(scope, appliers)


def get_sandbox_domains(request: Request) -> SandboxDomains:
    """Sandbox ağ izin listesi (M1 adım 2): sandbox modülünün servisi; denetim kaydı aynı transaction'da."""
    state = request.app.state
    return SandboxDomainsService(PgDomainStore(state.sessions, PgAuditLog),
                                 PgTenantLimits(state.sessions, state.limit_defaults))
