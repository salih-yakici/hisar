"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
import uuid
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import httpx
from fastapi import Depends, Request

from apps.agent_service.config import get_agent_settings
from apps.agent_service.wiring.infra import (
    AppState,
    assistant_roles,
    build_browser,
    build_run_service,
    model_reasoning,
    model_sampling,
    model_vision,
    vision_by_name,
    wait_phrases,
)
from hisar_core.config import INFRA_DIR
from hisar_core.durable import DbosJobs
from hisar_core.images import BoundedImageCleaner
from hisar_core.jobs import JobEvents
from hisar_core.org_token import OrgTokenVerifier
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.contract import WORKFLOW_CLASSES as CONNECTIONS_WORKFLOWS
from modules.conversations.adapters.pg_threads import PgThreads
from modules.conversations.contract import Threads
from modules.harness.adapters.catalog_files import load_harness
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.adapters.litellm_mcp import LiteLLMMcpClient
from modules.harness.adapters.pg_memory import PgSavedReasoning
from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.adapters.pg_runs import PgRunStore
from modules.harness.adapters.pg_task_autonomy import PgTaskAutonomy
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.adapters.pydantic_context_validator import json_schema as context_json_schema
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
    SavedReasoning,
    SearchGateway,
    TenantGuard,
    TenantLimits,
    ToolCatalog,
)
from modules.harness.ports import PendingAction as PendingAction  # ölçüm bağlama noktası (AM3)
from modules.harness.ports import StoredAssistant as StoredAssistant  # ölçüm bağlama noktası (AM3)
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.agent_sources import AgentSources, StudioAgentSource
from modules.harness.services.assistant_directory import AssistantDirectory
from modules.harness.services.caller_service import CallerService
from modules.harness.services.chat_service import ChatService
from modules.harness.services.gateway_model import GatewayChatModel
from modules.harness.services.harness import HisarMiddleware, build_agent, context_budget, hisar_tool
from modules.harness.services.harness_tools import READ_TOOL_RESULT_SCHEMA, read_tool
from modules.harness.services.image_input import ImageInput
from modules.harness.services.long_memory import assistant_namespace as assistant_namespace  # evals (AM5)
from modules.harness.services.long_memory import user_namespace as user_namespace  # evals (AM5)
from modules.harness.services.run_service import RunService
from modules.harness.services.thread_runs import ThreadRunService
from modules.harness.services.thread_service import ThreadService
from modules.harness.services.tool_results import ToolResultStore
from modules.harness.services.web_search_tool import WebSearchPorts
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelCatalog, ReasoningSpec, VisionSpec
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.rag_client import RagServiceClient
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.knowledge.contract import DocumentInfo, DocumentText, Passage, SearchHit
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.adapters.pg_users import PgMemberCheck
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.contract import ApiKeys
from modules.sandbox.adapters.pg_sandbox_policy import PgSandboxPolicy
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096): agent-service ve runs-worker
# (tests/test_workflow_wiring.py)
WORKFLOW_CLASSES = {**CONNECTIONS_WORKFLOWS, **HARNESS_WORKFLOWS, **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS}
type _Ids = tuple[uuid.UUID, ...]


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


def model_gateway(state: AppState) -> LiteLLMGateway:
    """Model geçidi: asistan çağrısı sürecin koruma belirteciyle (KS; `state.guard_tokens`, kasa yoksa belirteçsiz)."""
    tokens = getattr(state, "guard_tokens", None)
    return LiteLLMGateway(state.http, tokens.for_tenant if tokens is not None else None)


def get_model_gateway(request: Request) -> ModelGateway:
    return model_gateway(request.app.state)


def get_tenant_limits(request: Request) -> TenantLimits:
    return PgTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)


def get_document_search(client: httpx.AsyncClient = Depends(get_http_client)) -> SearchGateway:
    s = get_agent_settings()
    return RagServiceClient(client, s.rag_service_url, s.rag_service_token or "", timeout_s=s.internal_http_timeout_s)


def get_document_library(request: Request) -> Library:
    return PgLibrary(request.app.state.sessions)


def get_assistant_store(request: Request) -> AssistantCatalog:
    return PgAssistantCatalog(request.app.state.sessions)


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
    return AgentRunner(models or model_gateway(state), limits,
                       search or RagServiceClient(state.http, s.rag_service_url, s.rag_service_token or "",
                                           timeout_s=s.internal_http_timeout_s),
                       library or PgLibrary(state.sessions), state.agent_gate, store,
                       state.skills, PgToolCatalog(state.sessions, PgAuditLog), LiteLLMMcpClient(s.litellm_base_url),
                       streaming=s.chat_streaming, model_name=models_toml.name, model_fallback=models_toml.fallback,
                       model_sampling=model_sampling(s), model_reasoning=model_reasoning(s),
                       model_vision=model_vision(s), images=ImageInput(limits, getattr(state, "image_cleaner", None),
                                                                       getattr(state, "image_reader", None)),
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
                       wait_phrases=wait_phrases(state), zones=PgTenantTimezones(state.sessions),
                       web_search=getattr(state, "web_search", None),               # WA: kurulumda açıksa
                       presentation=getattr(state, "presentation", None),           # SM: docgen bağlıysa
                       saved_reasoning=PgSavedReasoning(state.sessions))            # GDS: kişinin düşünme seviyesi


def build_harness_agent(http: httpx.AsyncClient, key: str, model_name: str, tools: list[dict[str, Any]],
                        run_tool: Callable[[str, dict[str, Any]], Awaitable[str]], system: str, *, max_turns: int,
                        retries: int = 0, fallback: str | None = None, tags: tuple[str, ...] = (),
                        on_event: Callable[[str, dict[str, Any]], None] | None = None, checkpointer: Any = None,
                        room: int | None = None, proposed: Callable[[], bool] | None = None,
                        write_tools: Sequence[str] = ()):
    """Çerçeve ölçümü için ajan (evals/harness, H20 adım 9): gerçek model (müşterinin anahtarıyla LiteLLM) + gerçek
    çerçeve (create_agent + HisarMiddleware), verilen araç şemaları ve yürütücü. Ürünün koşucusunun kurduğu katmanın
    aynısı; kiracı, katalog ve onay yok. `run_tool(ad, argümanlar)`; `on_event(tür, veri)` koşu izi olayları.
    `checkpointer`: thread koşusu (geçmiş checkpoint'te birikir); `room`: ürünün bağlam bütçesi ara katmanı (AM1) —
    araç listesi boş değilse okuma aracı ve kopya katmanıyla (ürünle aynı kural, BG); `proposed`: sahte yazma aracı
    çağrıldı mı (üründe onay kartı, AM6); `write_tools`: yazma araçlarının adları — boşsa yazma yolu yok, onay ve
    yazma iddiası denetlenmez (ürünle aynı, YI)."""
    caller = CallerKey(key=key, tenant_id=uuid.uuid4(), alias="eval-harness")
    model = GatewayChatModel(gateway=LiteLLMGateway(http), caller=caller, model_name=model_name, temperature=0.2,
                             tags_metadata=list(tags))
    backup = model.model_copy(update={"model_name": fallback}) if fallback else None
    lossless = room is not None and bool(tools)
    agent_tools = [hisar_tool(t, lambda args, n=t["function"]["name"]: run_tool(n, args)) for t in tools] + (
        [read_tool()] if lossless else [])
    middleware = HisarMiddleware(allowed=[t["function"]["name"] for t in tools + (
                                     [READ_TOOL_RESULT_SCHEMA] if lossless else [])], max_turns=max_turns,
                                 on_response=lambda m: None, retries=retries, fallback=backup,
                                 on_event=on_event or (lambda kind, data: None),
                                 proposed=proposed or (lambda: False), write_tools=write_tools)
    layers = [middleware, *([ToolResultStore()] if lossless else [])] + (
        [context_budget(room, lambda used: None)] if room is not None else [])
    return build_agent(model, agent_tools, system, layers, checkpointer=checkpointer)


def build_eval_runner(http: httpx.AsyncClient, model_name: str, context: int, limits: TenantLimits,
                      directory: ToolCatalog, client: McpTools, pending: PendingActions, store: AssistantCatalog,
                      skills: dict[str, Any], saver: Any, stores: Callable[[uuid.UUID], Awaitable[Any]] | None = None,
                      *, search: SearchGateway | None = None, library: Library | None = None,
                      web_search: WebSearchPorts | None = None, reasoning: ReasoningSpec | None = None,
                      vision: VisionSpec | None = None, saved_reasoning: SavedReasoning | None = None) -> AgentRunner:
    """Motor ölçümü (evals/patterns, AM3): gerçek model + gerçek motor (`AgentRunner`) + ürünün platform
    kuralları (`catalog/harness/system.md`), sahte bağlı sistem ve depo; doküman parçaları `search` / `library` (RM);
    `web_search`: sahte, deterministik web sonucu (WA; Brave çağrılmaz, kurum bayrağı `limits`'ten). `reasoning`:
    ölçülen modelin düşünme yeteneği (RE; katalogdaki tablo) — her rol aynı modele gider; verilmezse asistanın
    seviyesi gönderilmez (bugünkü davranış). `vision`: ölçülen modelin resim girdisi (GR; katalogdaki tablo) — API
    resmi (`data:`) ürünün temizleyicisiyle ana model çağrısına gider; verilmezse resimli istek 422 (bugünkü).
    `saved_reasoning`: kişinin genel sohbet seviyesi (GDS); verilmezse kurumun değeri (bugünkü)."""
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

    s = get_agent_settings()
    cleaner = BoundedImageCleaner(concurrency=s.image_clean_concurrency, timeout_s=s.image_clean_timeout_s)
    return AgentRunner(LiteLLMGateway(http), limits, search or _NoSearch(), library or _NoLibrary(), ConcurrencyGate(),
                       store, skills, directory, client, pending=pending, checkpoints=checkpoints, stores=stores,
                       harness=load_harness(INFRA_DIR.parent / "catalog" / "harness" / "system.md"),
                       model_name=lambda role: model_name, model_context=lambda role: context, web_search=web_search,
                       model_reasoning=lambda role: reasoning, model_vision=lambda role: vision,
                       images=ImageInput(limits, cleaner), saved_reasoning=saved_reasoning)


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


def get_model_catalog() -> ModelCatalog:
    """models.toml, ortamın arka ucu (ADR-026); süreç başına bir kez okunur (`catalog` önbelleği)."""
    s = get_agent_settings()
    return catalog(s.models_file, s.model_backend)


def get_chat_service(
    request: Request,
    models: ModelGateway = Depends(get_model_gateway),
    limits: TenantLimits = Depends(get_tenant_limits),
    runner: AgentRunner = Depends(get_agent_runner),
    models_toml: ModelCatalog = Depends(get_model_catalog),
) -> ChatService:
    """Resim kuralı (GR) süreç başına temizleyiciyle; düz model yolunda görme adla (`vision_by_name`)."""
    service = ChatService(models, limits, models_toml.context_of, models_toml.inactive_model,
                          vision_by_name(models_toml), ImageInput(limits, request.app.state.image_cleaner))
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
