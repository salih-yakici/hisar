"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
import uuid
from collections.abc import Awaitable, Callable, Sequence
from types import SimpleNamespace
from typing import Any

import httpx
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.datastructures import State

from apps.agent_service.config import AgentSettings, get_agent_settings
from hisar_core.config import INFRA_DIR
from hisar_core.crypto import make_crypto, make_signer
from hisar_core.durable import DbosJobs
from hisar_core.job_token import JobTokens
from hisar_core.jobs import JobEvents
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.org_token import OrgTokenVerifier
from hisar_core.redis_client import redis_from_url
from hisar_core.sealedbox import SealedBoxOpener
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.contract import WORKFLOW_CLASSES as CONNECTIONS_WORKFLOWS
from modules.conversations.adapters.pg_threads import PgThreads
from modules.conversations.contract import Threads
from modules.harness.adapters.catalog_files import load_harness
from modules.harness.adapters.http_browser_mcp import HttpBrowserMcp
from modules.harness.adapters.http_webhook_sender import HttpWebhookSender
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.adapters.litellm_mcp import LiteLLMMcpClient
from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.adapters.pg_run_idempotency import PgRunIdempotency
from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.adapters.pg_runs import PgRunStore
from modules.harness.adapters.pg_task_autonomy import PgTaskAutonomy
from modules.harness.adapters.pg_task_notices import PgTaskNotices
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.adapters.pydantic_context_validator import json_schema as context_json_schema
from modules.harness.adapters.redis_gate import RedisGate
from modules.harness.adapters.s3_file_store import S3FileStore
from modules.harness.adapters.simple_eval_calculator import SimpleEvalCalculator
from modules.harness.contract import WORKFLOW_CLASSES as HARNESS_WORKFLOWS
from modules.harness.domain.assistant import AGENT_PREFIX, ASSISTANT_PREFIX
from modules.harness.domain.caller import CallerKey as CallerKey
from modules.harness.domain.context import input_budget as input_budget  # ölçüm bağlama noktası (AM1)
from modules.harness.ports import (
    THREAD_EVENT_SUBSCRIPTIONS,
    AssistantCatalog,
    Library,
    McpTools,
    ModelGateway,
    PendingActions,
    SearchGateway,
    TenantGuard,
    TenantLimits,
    ToolCatalog,
)
from modules.harness.ports import PendingAction as PendingAction  # ölçüm bağlama noktası (AM3)
from modules.harness.ports import StoredAssistant as StoredAssistant  # ölçüm bağlama noktası (AM3)
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.agent_sources import AgentSources, MarketplaceAgentSource, StudioAgentSource
from modules.harness.services.assistant_directory import AssistantDirectory
from modules.harness.services.caller_service import CallerService
from modules.harness.services.chat_service import ChatService
from modules.harness.services.gateway_model import GatewayChatModel
from modules.harness.services.harness import HisarMiddleware, build_agent, context_budget, hisar_tool
from modules.harness.services.long_memory import assistant_namespace as assistant_namespace  # evals (AM5)
from modules.harness.services.long_memory import user_namespace as user_namespace  # evals (AM5)
from modules.harness.services.run_service import Handler, RunService
from modules.harness.services.thread_runs import ThreadRunService
from modules.harness.services.thread_service import ThreadService
from modules.harness.services.webhook_service import WebhookDeliverer, WebhookNotifier
from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.rag_client import RagServiceClient
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.knowledge.contract import DocumentInfo, DocumentText, Passage, SearchHit
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.services.catalog import InstalledAgentDirectory
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.adapters.pg_users import PgMemberCheck
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.contract import ApiKeys
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.adapters.pg_sandbox_policy import PgSandboxPolicy
from modules.sandbox.contract import JOB_TOKEN_AUDIENCE
from modules.studio.adapters.cached_wait_phrases import CachedWaitPhrases
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog
from modules.studio.adapters.pg_wait_phrases import PgTenantWaitPhrases

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096): agent-service ve runs-worker
# (tests/test_workflow_wiring.py)
WORKFLOW_CLASSES = {**CONNECTIONS_WORKFLOWS, **HARNESS_WORKFLOWS, **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS}
AppState = State | SimpleNamespace     # agent-service `app.state`; runs-worker ve webhook-worker'da SimpleNamespace
type _Ids = tuple[uuid.UUID, ...]


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


def get_model_gateway(client: httpx.AsyncClient = Depends(get_http_client)) -> ModelGateway:
    return LiteLLMGateway(client)


def get_tenant_limits(request: Request) -> TenantLimits:
    return PgTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)


def get_document_search(client: httpx.AsyncClient = Depends(get_http_client)) -> SearchGateway:
    s = get_agent_settings()
    return RagServiceClient(client, s.rag_service_url, s.rag_service_token or "", timeout_s=s.internal_http_timeout_s)


def get_document_library(request: Request) -> Library:
    return PgLibrary(request.app.state.sessions)


def get_assistant_store(request: Request) -> AssistantCatalog:
    return PgAssistantCatalog(request.app.state.sessions)


def assistant_roles(s: AgentSettings) -> frozenset[str]:
    """Taslakta izinli roller (inference `available_models`, H18; bugün kiracıdan bağımsız)."""
    return frozenset(m.role for m in catalog(s.models_file, s.model_backend).available_models(None))


def build_marketplace_source(settings: AgentSettings, state: AppState) -> MarketplaceAgentSource | None:
    """Pazaryerinden kurulu ajan (MP adım 4): mühür anahtarı verilmişse; açılışta bir kez kurulur."""
    if not settings.marketplace_seal_key:
        return None
    installed = InstalledAgentDirectory(PgMarketplaceStore(state.sessions),
                                        PgTenantLimits(state.sessions, state.limit_defaults))
    opener = SealedBoxOpener(settings.marketplace_seal_key)
    return MarketplaceAgentSource(installed, opener.open, state.skills, opener.mark)


def agent_sources(state: AppState, store: AssistantCatalog) -> AgentSources:
    """Ajan kaynakları (HS 4b, docs/planlar/MP.md §6): studio asistanı + kurulu ajan (varsa)."""
    marketplace = getattr(state, "marketplace_source", None)
    return AgentSources((StudioAgentSource(store),) + ((marketplace,) if marketplace else ()))


def build_runner(state: AppState, *, models: ModelGateway | None = None, limits: TenantLimits | None = None,
                 search: SearchGateway | None = None, library: Library | None = None,
                 store: AssistantCatalog | None = None) -> AgentRunner:
    """Ajan çalıştırıcısının TEK kurulumu: sohbet / API isteği (`get_agent_runner`) ve runs-worker (görev, arka plan
    koşusu) aynı bağımlılıklarla kurar — iki ayrı kurulum ayrışmıştı (arka planda bağlam boyu, sohbette bellek deposu
    eksikti). İstek tarafı FastAPI bağımlılıklarını geçer (testler onları değiştirir); verilmeyen durumdan kurulur."""
    s = get_agent_settings()
    models_toml = catalog(s.models_file, s.model_backend)
    store = store or PgAssistantCatalog(state.sessions)
    limits = limits or PgTenantLimits(state.sessions, state.limit_defaults)
    return AgentRunner(models or LiteLLMGateway(state.http), limits,
                       search or RagServiceClient(state.http, s.rag_service_url, s.rag_service_token or "",
                                           timeout_s=s.internal_http_timeout_s),
                       library or PgLibrary(state.sessions), state.agent_gate, store,
                       state.skills, PgToolCatalog(state.sessions, PgAuditLog), LiteLLMMcpClient(s.litellm_base_url),
                       streaming=s.chat_streaming, model_name=models_toml.name, model_fallback=models_toml.fallback,
                       model_context=lambda role: models_toml.model(role).context,
                       calculator=SimpleEvalCalculator(),
                       run_log=(log := PgRunLog(state.sessions)), user_tokens=log,
                       pending=PgPendingActions(state.sessions, PgAuditLog),
                       checkpoints=state.checkpointers,
                       harness=state.harness, mcp_hints=state.mcp_hints, sandbox=getattr(state, "sandbox", None),
                       files=getattr(state, "file_store", None), sandbox_domains=PgSandboxPolicy(state.sessions),
                       sources=agent_sources(state, store),
                       assistant_models=assistant_roles(s),
                       autonomy=PgTaskAutonomy(state.sessions, PgAuditLog, getattr(state, "jobs_client", None)),
                       stores=getattr(state.checkpointers, "store", None),   # görev belleği (OT O4), bellek (AM5)
                       members=PgMemberCheck(state.sessions),                # AM5: silinen üye belleğe yazamaz
                       browser=build_browser(s, getattr(state, "sandbox", None)),
                       wait_phrases=_wait_phrases(state), zones=PgTenantTimezones(state.sessions))


def _wait_phrases(state: AppState) -> CachedWaitPhrases:
    """Bekleme ifadeleri (göç 0096): süreç başına tek önbellek (kurum başına 60 sn)."""
    if getattr(state, "wait_phrases", None) is None:
        state.wait_phrases = CachedWaitPhrases(PgTenantWaitPhrases(state.sessions, PgAuditLog))
    return state.wait_phrases


def build_harness_agent(http: httpx.AsyncClient, key: str, model_name: str, tools: list[dict[str, Any]],
                        run_tool: Callable[[str, dict[str, Any]], Awaitable[str]], system: str, *, max_turns: int,
                        retries: int = 0, fallback: str | None = None, tags: tuple[str, ...] = (),
                        on_event: Callable[[str, dict[str, Any]], None] | None = None, checkpointer: Any = None,
                        room: int | None = None, proposed: Callable[[], bool] | None = None):
    """Çerçeve ölçümü için ajan (evals/harness, H20 adım 9): gerçek model (müşterinin anahtarıyla LiteLLM) + gerçek
    çerçeve (create_agent + HisarMiddleware), verilen araç şemaları ve yürütücü. Ürünün koşucusunun kurduğu katmanın
    aynısı; kiracı, katalog ve onay yok. `run_tool(ad, argümanlar)`; `on_event(tür, veri)` koşu izi olayları.
    `checkpointer`: thread koşusu (geçmiş checkpoint'te birikir); `room`: ürünün bağlam bütçesi ara katmanı (AM1);
    `proposed`: sahte yazma aracı çağrıldı mı (üründe onay kartı, AM6)."""
    caller = CallerKey(key=key, tenant_id=uuid.uuid4(), alias="eval-harness")
    model = GatewayChatModel(gateway=LiteLLMGateway(http), caller=caller, model_name=model_name, temperature=0.2,
                             tags_metadata=list(tags))
    backup = model.model_copy(update={"model_name": fallback}) if fallback else None
    middleware = HisarMiddleware(allowed=[t["function"]["name"] for t in tools], max_turns=max_turns,
                                 on_response=lambda m: None, retries=retries, fallback=backup,
                                 on_event=on_event or (lambda kind, data: None),
                                 proposed=proposed or (lambda: False))
    layers = [middleware] + ([context_budget(room, lambda used: None)] if room is not None else [])
    return build_agent(model, [hisar_tool(t, lambda args, n=t["function"]["name"]: run_tool(n, args)) for t in tools],
                       system, layers, checkpointer=checkpointer)


def build_eval_runner(http: httpx.AsyncClient, model_name: str, context: int, limits: TenantLimits,
                      directory: ToolCatalog, client: McpTools, pending: PendingActions, store: AssistantCatalog,
                      skills: dict[str, Any], saver: Any, stores: Callable[[uuid.UUID], Awaitable[Any]] | None = None,
                      *, search: SearchGateway | None = None, library: Library | None = None) -> AgentRunner:
    """Motor ölçümü (evals/patterns, AM3): gerçek model + gerçek motor (`AgentRunner`) + ürünün platform
    kuralları (`catalog/harness/system.md`), sahte bağlı sistem ve depo; doküman parçaları `search` / `library` (RM)."""
    async def checkpoints(tenant_id: uuid.UUID) -> Any:
        return saver

    class _NoSearch:
        async def search(self, collection_ids: Sequence[uuid.UUID], query: str, top_k: int, caller_key: str,
                         org_token: str | None = None) -> list[SearchHit]:
            return []

    class _NoLibrary:
        async def visible_collections(self, tenant_id: uuid.UUID, groups: tuple[str, ...],
                                      requested: _Ids | None) -> _Ids:
            return ()

        async def collection_grants(self, tenant_id: uuid.UUID, collection_ids: _Ids) -> tuple[_Ids, tuple[str, ...]]:
            return (), ()

        async def list_documents(self, tenant_id: uuid.UUID, collection_ids: _Ids) -> list[DocumentInfo]:
            return []

        async def collection_names(self, tenant_id: uuid.UUID, collection_ids: _Ids) -> tuple[str, ...]:
            return ()

        async def read_document(self, tenant_id: uuid.UUID, collection_ids: _Ids, groups: tuple[str, ...],
                                document_id: uuid.UUID, page_from: int | None,
                                page_to: int | None) -> DocumentText | None:
            return None

        async def sample_passages(self, tenant_id: uuid.UUID, collection_ids: _Ids, min_chars: int, limit: int,
                                  ) -> list[Passage]:
            return []

    return AgentRunner(LiteLLMGateway(http), limits, search or _NoSearch(), library or _NoLibrary(), ConcurrencyGate(),
                       store, skills, directory, client, pending=pending, checkpoints=checkpoints, stores=stores,
                       harness=load_harness(INFRA_DIR.parent / "catalog" / "harness" / "system.md"),
                       model_name=lambda role: model_name, model_context=lambda role: context)


def build_run_service(state: AppState, handle: Handler) -> RunService:
    """Arka plan koşusu ve webhook bildirimi iş kuyruğuyla (DBOS); koşuyu runs-worker, teslimi webhook-worker
    yürütür. Şifre kutusu yoksa arka plan istenemez. İşçi anahtarı LiteLLM'den yeniden doğrular."""
    jobs = getattr(state, "jobs_client", None)
    notify = WebhookNotifier(PgWebhooks(state.sessions, PgAuditLog, jobs)).run_changed if jobs is not None else None
    callers = CallerService(LiteLLMApiKeys(state.http, PgTenantGuard(state.sessions)))
    tasks = PgTaskNotices(state.sessions, jobs).finished if jobs is not None else None    # OT O1
    return RunService(PgRunStore(state.sessions, jobs), handle, PgTenantLimits(state.sessions, state.limit_defaults),
                      getattr(state, "file_store", None), getattr(state, "secret_box", None), notify,
                      callers.authenticate, PgRunIdempotency(state.sessions, PgIdempotency), tasks)


def get_agent_runner(
    request: Request,
    models: ModelGateway = Depends(get_model_gateway),
    limits: TenantLimits = Depends(get_tenant_limits),
    search: SearchGateway = Depends(get_document_search),
    library: Library = Depends(get_document_library),
    store: AssistantCatalog = Depends(get_assistant_store),
) -> AgentRunner:
    return build_runner(request.app.state, models=models, limits=limits, search=search, library=library, store=store)


def get_run_service(request: Request, limits: TenantLimits = Depends(get_tenant_limits),
                    runner: AgentRunner = Depends(get_agent_runner)) -> RunService:
    """Çalıştırma API'si (ADR-046): her çalıştırma kendi AgentRunner'ıyla (istek başına kurulur)."""
    return build_run_service(request.app.state, runner.handle)


def build_scaling(state: AppState, settings: AgentSettings) -> None:
    """Çok kopya (ADR-048): Redis verilmişse kopyalar arası ortak kiracı kapısı, yoksa süreç içi. Şifre anahtarı
    verilmişse arka plan koşusu (anahtar satırda şifreli, H20 adım 7b)."""
    crypto = make_crypto("runs-key", settings.runs_key_secret)        # kasada transit (SG F1.7)
    if crypto is not None:
        state.secret_box = crypto
    if not settings.agent_redis_url:
        state.agent_gate = ConcurrencyGate()
        return
    state.redis = redis_from_url(settings.agent_redis_url)
    state.agent_gate = RedisGate(state.redis)


def build_webhook_deliverer(state: AppState, settings: AgentSettings) -> WebhookDeliverer:
    return WebhookDeliverer(PgWebhooks(state.sessions, PgAuditLog),
                            HttpWebhookSender(settings.webhook_proxy, settings.webhook_timeout_s),
                            PgTenantLimits(state.sessions, state.limit_defaults),
                            make_crypto("webhook", None))                # imza sırrı kasada şifreli (SG F1.7)


def build_sandbox(settings: AgentSettings, client: httpx.AsyncClient,
                  job_key: str = "sandbox-agent") -> HttpSandboxes | None:
    """Kod çalıştırma (ADR-042): açıksa ve adres, belirteç ve kasa (iş belirteci imzası, SG F2 K3; `job_key` sürecin
    kasa anahtarı: agent-service `sandbox-agent`, runs-worker `sandbox-runs`) varsa; yoksa kod araçları verilmez."""
    signer = make_signer(job_key)
    if not (settings.sandbox_enabled and settings.sandbox_service_url and settings.sandbox_service_token and signer):
        return None
    return HttpSandboxes(client, settings.sandbox_service_url, settings.sandbox_service_token,
                         JobTokens(signer.sign_jwt, job_key, JOB_TOKEN_AUDIENCE),
                         timeout_s=settings.internal_http_timeout_s, open_timeout_s=settings.sandbox_open_timeout_s)


def build_browser(settings: AgentSettings, sandbox: object) -> HttpBrowserMcp | None:
    """Web tarayıcısı (TA, ADR-078): platform anahtarı açık ve sandbox bağlıysa; yoksa tarayıcı araçları verilmez."""
    return HttpBrowserMcp() if settings.browser_enabled and sandbox is not None else None


def build_file_store(settings: AgentSettings, sessions: async_sessionmaker[AsyncSession]) -> S3FileStore | None:
    """Sandbox dosyaları: agent-files kullanıcısıyla (ham eki oku, üretileni yaz)."""
    if not settings.sandbox_files_secret:
        return None
    config = S3Config(settings.objectstore_endpoint, settings.sandbox_files_user, settings.sandbox_files_secret,
                      settings.objectstore_secure)
    return S3FileStore(S3Bucket(config, settings.sandbox_bucket), sessions, PgAuditLog)


def get_assistant_directory(
    request: Request,
    limits: TenantLimits = Depends(get_tenant_limits),
    store: AssistantCatalog = Depends(get_assistant_store),
) -> AssistantDirectory:
    return AssistantDirectory(agent_sources(request.app.state, store), limits, context_json_schema)


def get_threads(request: Request) -> Threads:
    """Thread silinince olay aynı transaction'da (harness temizler, H20 adım 8c)."""
    jobs = request.app.state.jobs_client
    return PgThreads(request.app.state.sessions, lambda s: JobEvents(DbosJobs(s, jobs), THREAD_EVENT_SUBSCRIPTIONS))


def get_thread_service(
    request: Request,
    threads: Threads = Depends(get_threads),
    limits: TenantLimits = Depends(get_tenant_limits),
) -> ThreadService:
    """Thread kimliği ve sahibi conversations'ta; durumu checkpointer'da, durumu koşulardan (H20 adım 8a)."""
    return ThreadService(threads, limits, PgRunStore(request.app.state.sessions), request.app.state.checkpointers)


def get_chat_service(
    models: ModelGateway = Depends(get_model_gateway),
    limits: TenantLimits = Depends(get_tenant_limits),
    runner: AgentRunner = Depends(get_agent_runner),
) -> ChatService:
    s = get_agent_settings()
    service = ChatService(models, limits, catalog(s.models_file, s.model_backend).context_of)
    service.register_prefix(ASSISTANT_PREFIX, runner.handle)
    service.register_prefix(AGENT_PREFIX, runner.handle)              # kurulu ajan (MP adım 4)
    return service


def get_tenant_guard(request: Request) -> TenantGuard:
    return PgTenantGuard(request.app.state.sessions)


def get_api_keys(client: httpx.AsyncClient = Depends(get_http_client),
                 guard: TenantGuard = Depends(get_tenant_guard)) -> ApiKeys:
    """Müşteri anahtarının doğrulanması (platform sözleşmesi, M2: rag-service ile ortak)."""
    return LiteLLMApiKeys(client, guard)


def get_thread_run_service(
    request: Request,
    threads: ThreadService = Depends(get_thread_service),
    limits: TenantLimits = Depends(get_tenant_limits),
    runner: AgentRunner = Depends(get_agent_runner),
) -> ThreadRunService:
    """Thread'de koşu (H20 adım 8a): yürütme çalıştırma API'siyle aynı (RunService), koşucu istek başına."""
    state = request.app.state
    jobs = getattr(state, "jobs_client", None)
    return ThreadRunService(threads, PgRunStore(state.sessions, jobs), build_run_service(state, runner.handle),
                            runner.handle, limits, PgWebhooks(state.sessions, PgAuditLog, jobs))


def get_org_token_verifier(request: Request) -> OrgTokenVerifier:
    """Süreç ömrü boyunca tek doğrulayıcı (realm başına JWKS önbelleği; SG F2)."""
    if getattr(request.app.state, "org_tokens", None) is None:
        s = get_agent_settings()
        request.app.state.org_tokens = OrgTokenVerifier(
            request.app.state.http, public_url=s.keycloak_public_url,
            internal_url=s.keycloak_internal_url or s.keycloak_public_url)
    return request.app.state.org_tokens


def get_caller_service(
    keys: ApiKeys = Depends(get_api_keys),
) -> CallerService:
    return CallerService(keys)
