from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from prometheus_client import REGISTRY
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from apps.portal_api.api.connections import mcp
from apps.portal_api.api.conversations import (
    conversations,
    general_chat,
    image_input,
    playground,
    project_prompts,
    project_shares,
    projects,
    question_insights,
)
from apps.portal_api.api.docgen import presentations
from apps.portal_api.api.docgen import templates as presentation_templates
from apps.portal_api.api.evaluation import evaluations
from apps.portal_api.api.guard import activity as guard_activity
from apps.portal_api.api.guard import check as guard_check
from apps.portal_api.api.guard import floor as guard_floor
from apps.portal_api.api.guard import profiles as guard_profiles
from apps.portal_api.api.guard import status as guard_status
from apps.portal_api.api.harness import actions, files, memory, run_detail, tasks, tool_limits, web_search, webhooks
from apps.portal_api.api.inference import models
from apps.portal_api.api.knowledge import collections, documents
from apps.portal_api.api.marketplace import marketplace
from apps.portal_api.api.platform import api_keys, auth, change_requests, signup, sso, tenants, users
from apps.portal_api.api.platform import groups as tenant_groups
from apps.portal_api.api.platform import roles as tenant_roles
from apps.portal_api.api.platform.security import require_csrf
from apps.portal_api.api.sandbox import sandbox_domains
from apps.portal_api.api.studio import (
    assistant_dependencies,
    assistants,
    lifecycle,
    skills,
    template_export,
    template_updates,
    tenant_settings,
)
from apps.portal_api.api.views import embed, overview, usage
from apps.portal_api.api.voice import agent as voice_agent
from apps.portal_api.api.voice import batches as voice_batches
from apps.portal_api.api.voice import calls as voice_calls
from apps.portal_api.api.voice import consent as voice_consent
from apps.portal_api.api.voice import design as voice_design
from apps.portal_api.api.voice import detect as voice_detect
from apps.portal_api.api.voice import lexicon as voice_lexicon
from apps.portal_api.api.voice import library as voice_library
from apps.portal_api.api.voice import studio as voice_studio
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import image_store, sandbox_files
from apps.portal_api.wiring.connections import build_provisioning, build_team_sync
from apps.portal_api.wiring.evaluation import build_eval_runner
from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES, build_schedules
from apps.portal_api.wiring.platform import build_notifications
from apps.portal_api.wiring.tasks import build_task_fire
from apps.shared.api import health
from apps.shared.config import PortalSettings
from apps.shared.wiring.events import EVENTS_QUEUE
from hisar_core import durable, errors, metrics
from hisar_core.body_limit import BodyLimitMiddleware
from hisar_core.config import docs_urls, required
from hisar_core.db import make_engine, vault_credentials
from hisar_core.images import BoundedImageCleaner
from hisar_core.jobs import Queue
from hisar_core.limits import Limit, load_defaults
from hisar_core.log import configure_logging
from hisar_core.processes import PORTAL_APP
from hisar_core.redis_client import redis_from_url
from modules.connections.adapters.mcp_catalog import load_mcp_catalog, load_tool_labels
from modules.connections.contract import TEAM_SYNC_QUEUE
from modules.connections.workflows.events import ConnectionEvents
from modules.connections.workflows.provision import ProvisionWorkflows
from modules.connections.workflows.team import TeamSyncWorkflows
from modules.conversations.workflows.events import ConversationEvents
from modules.evaluation.contract import EVAL_QUEUE
from modules.evaluation.workflows.eval import EvalWorkflows
from modules.evaluation.workflows.events import EvaluationEvents
from modules.guard.adapters.pack import load_pack
from modules.harness.adapters.dbos_task_scheduler import DbosTaskScheduler
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.harness.contract import TASK_QUEUE, WEBHOOK_QUEUE
from modules.harness.workflows.tasks import TaskWorkflows
from modules.inference.adapters.omni_speakers import has_speaker_registry
from modules.inference.adapters.toml_catalog import catalog as model_catalog
from modules.knowledge.contract import INGEST_QUEUE
from modules.platform.contract import NOTIFY_QUEUE, PendingApprovalError
from modules.platform.workflows.notify import NotifyWorkflows
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.workflows.events import StudioEvents
from modules.voice.adapters.engines import tts_family
from modules.voice.adapters.yaml_voices import load_presets
from modules.voice.domain.voices import PresetVoices

# Göstergesi izlenen kuyruklar (bütün süreçlerinki; ad sözleşmedir)
JOB_QUEUES = (INGEST_QUEUE, EVAL_QUEUE, NOTIFY_QUEUE, EVENTS_QUEUE, WEBHOOK_QUEUE, TEAM_SYNC_QUEUE, TASK_QUEUE)


# Sıra önemli: aynı yol kalıbında önce gelen kazanır
ROUTERS = (
    health.router, memory.router, auth.router, signup.router, tenants.router, question_insights.router,
    tenant_settings.router, sso.router, users.router, tenant_roles.router, tenant_groups.router, api_keys.router,
    collections.router, voice_lexicon.router, voice_library.router, voice_consent.router, voice_studio.router,
    voice_detect.router, voice_batches.router, voice_design.router, voice_agent.router, voice_calls.router,
    documents.router, skills.router, files.router,
    assistant_dependencies.router,                # /assistants/{id} kalıbından önce
    assistants.router, lifecycle.router, template_export.router, template_updates.router, conversations.router,
    general_chat.router,
    project_shares.router,                        # /projects/{id} kalıbından önce
    projects.router, project_prompts.router, evaluations.router, usage.router,
    overview.router, playground.router, models.router,
    guard_profiles.router, guard_floor.router, guard_check.router, guard_activity.router,
    guard_status.router, presentation_templates.router, presentations.router, embed.router, mcp.router,
    webhooks.router, web_search.router, tool_limits.router, run_detail.router, image_input.router,
    tasks.router,                                 # otonom görevler (OT O1)
    actions.router,                               # asistan işlemine dört göz (KK-B)
    tasks.public,                                 # görev olay tetiği (OT O2; API ana makinesi)
    sandbox_domains.router, sandbox_domains.internet_router, change_requests.router, marketplace.router,
)


def create_app(http_transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`http_transport` yalnızca testlerde sahte Keycloak vermek için."""
    settings = get_portal_settings()
    _check_settings(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        _load_catalogs(app, settings)
        engine = _open_state(app, settings)
        try:
            async with httpx.AsyncClient(timeout=settings.http_timeout_s, transport=http_transport) as client, \
                    httpx.AsyncClient(base_url=settings.agent_service_url, timeout=settings.agent_timeout_s,
                                      transport=http_transport) as agent_http:
                _open_clients(app, settings, client, agent_http)
                with metrics.serve(settings.metrics_port):
                    if settings.eval_worker_enabled:
                        async with _workers(app, engine, settings):
                            yield
                    else:
                        yield
        finally:
            await _close_state(app, engine)

    app = FastAPI(title="Hisar portal-api", lifespan=lifespan, dependencies=[Depends(require_csrf)],
                  **docs_urls(expose=settings.expose_api_docs))
    _install_middleware(app, settings)
    for router in ROUTERS:
        app.include_router(router)
    return app


def _check_settings(settings: PortalSettings) -> None:
    if settings.portal_url.startswith("https://") and not settings.session_cookie_secure:
        # TLS arkasında Secure olmayan oturum çerezi düz HTTP'ye sızabilir (security Ö5)
        raise RuntimeError("PORTAL_URL https iken SESSION_COOKIE_SECURE=true olmalı")


def _load_catalogs(app: FastAPI, settings: PortalSettings) -> None:
    app.state.limit_defaults = load_defaults(settings.limits_file)   # bozuksa başlamaz (docs/11)
    # Hatalı şablon servisi başlatmaz; platform araç tavanıyla doğrulanır (catalog/README.md)
    app.state.catalog = load_catalog(settings.catalog_dir, app.state.limit_defaults[Limit.TOOLS_PER_ASSISTANT])
    app.state.skills = load_skills(settings.catalog_dir / "skills")
    app.state.guardrail_pack = load_pack(settings.catalog_dir / "guardrails" / "kvkk.yaml")
    app.state.mcp_catalog = load_mcp_catalog(settings.catalog_dir / "mcp" / "catalog.yaml")
    app.state.tool_labels = load_tool_labels(settings.catalog_dir / "mcp" / "catalog.yaml")
    unknown = {k for c in app.state.mcp_catalog.values() for k in c.skills} - set(app.state.skills)
    if unknown:                                   # kart olmayan skill önermesin (ADR-045)
        raise RuntimeError(f"mcp kataloğu: bilinmeyen skill {sorted(unknown)}")
    app.state.voice_presets = voice_presets(settings)     # ses tablolarına bağlanır (transaction.tenant_scope)


def voice_presets(settings: PortalSettings) -> PresetVoices:
    """Hazır ses bilgisi (GSS Y9): seslendirme rolünün ailesi ve kayıt defteri kurulumun yapılandırmasından, açılışta
    bir kez. Ses kataloğu bozuksa (görüşme sesi yok ya da örneksiz, ikinci örneksiz hazır ses) süreç açılmaz."""
    models = model_catalog(settings.models_file, settings.model_backend)
    return load_presets(settings.catalog_dir / "voices", tts_family(models), registry=has_speaker_registry(models))


def _open_state(app: FastAPI, settings: PortalSettings) -> AsyncEngine:
    engine = make_engine()
    app.state.engine = engine
    app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    app.state.redis = redis_from_url(settings.redis_url, decode_responses=True)
    # görev koşusu dökümü (GK)
    app.state.checkpointers = TenantCheckpointers(conninfo(required(settings.database_url, "DATABASE_URL")),
                                                  settings.checkpoint_pool_max,
                                                  vault_credentials(settings.database_url))
    # İş kuyruğu (DBOS, H17): üretici istemci; bağlantıyı ilk kullanımda açar
    app.state.jobs_client = durable.make_client(instances=WORKFLOW_CLASSES)
    app.state.documents_bucket = None     # nesne deposu: ilk kullanımda kurulur (dependencies.get_object_store)
    app.state.sandbox_bucket = None
    app.state.images_bucket = None        # sohbet resmi (GR): ilk kullanımda (dependencies.image_store)
    # Resim temizleme (GR): süreç başına tek sınır (eşzamanlı çözme, süre)
    app.state.image_cleaner = BoundedImageCleaner(concurrency=settings.image_clean_concurrency,
                                                  timeout_s=settings.image_clean_timeout_s)
    return engine


def _open_clients(app: FastAPI, settings: PortalSettings, client: httpx.AsyncClient,
                  agent_http: httpx.AsyncClient) -> None:
    app.state.http = client
    app.state.agent_http = agent_http      # asistan koşusu: Agent Protocol istemcisi (HS 4c)
    # Kullanıcı başına OAuth (ADR-072): dış istekler yalnızca çıkış vekilinden; ortama güvenilmez
    app.state.egress_http = httpx.AsyncClient(proxy=settings.egress_proxy, trust_env=False,
                                              timeout=settings.egress_timeout_s) if settings.egress_proxy else None
    app.state.oidc = None          # ilk istekte kurulur (wiring.platform.get_identity_provider)


@asynccontextmanager
async def _workers(app: FastAPI, engine: AsyncEngine, settings: PortalSettings) -> AsyncGenerator[None]:
    """Süreç içi DBOS işçisi (H17): değerlendirme kuyruğu ve zamanlanmış işler. Master key yalnızca portal-api'de
    kalır (security Z4); işler G/Ç beklemesi, web isteklerini bekletmez. İş akışı örnekleri launch'tan önce,
    bağımlılıkları kurucuda (ADR-096)."""
    team_sync = build_team_sync(app.state)
    workflows = [EvalWorkflows(build_eval_runner(app.state)),
                 NotifyWorkflows(build_notifications(app.state)),
                 TeamSyncWorkflows(team_sync), ConnectionEvents(team_sync),
                 ProvisionWorkflows(build_provisioning(app.state)),
                 TaskWorkflows(build_task_fire(app.state)),      # otonom görevler (OT O1)
                 ConversationEvents(image_store(app.state), sandbox_files(app.state)),
                 EvaluationEvents(), StudioEvents()]
    # Bütün kuyrukların göstergeleri tek yerden (portal-api kazınıyor)
    collector = durable.JobsCollector(app.state.jobs_client, JOB_QUEUES)
    REGISTRY.register(collector)
    await durable.launch(PORTAL_APP, engine,
                         [Queue(EVAL_QUEUE, worker_concurrency=settings.eval_worker_jobs, partition_concurrency=1),
                          Queue(NOTIFY_QUEUE, worker_concurrency=settings.notify_worker_jobs),
                          Queue(EVENTS_QUEUE, worker_concurrency=settings.event_worker_jobs),
                          # takım izni: kurum başına sıralı (M3 adım 5)
                          Queue(TEAM_SYNC_QUEUE, worker_concurrency=settings.event_worker_jobs,
                                partition_concurrency=1),
                          # otonom görev tetikleri (OT O1): kısa adım, koşu agent-service'te
                          Queue(TASK_QUEUE, worker_concurrency=settings.event_worker_jobs)],
                         build_schedules(app.state), workflows)
    # Görev zamanlamaları güncel kuyrukta (K6 ad değişikliği; durum korunur)
    await DbosTaskScheduler(app.state.jobs_client).repoint_queue()
    try:
        yield
    finally:
        await durable.shutdown()
        REGISTRY.unregister(collector)


async def _close_state(app: FastAPI, engine: AsyncEngine) -> None:
    if getattr(app.state, "egress_http", None) is not None:
        await app.state.egress_http.aclose()
    for bucket in (app.state.documents_bucket, app.state.sandbox_bucket, app.state.images_bucket):
        if bucket is not None:
            await bucket.aclose()
    await app.state.redis.aclose()
    await app.state.checkpointers.close()
    app.state.jobs_client.destroy()
    await engine.dispose()


def _install_middleware(app: FastAPI, settings: PortalSettings) -> None:
    errors.install(app, "portal-api", settings.metrics_port)
    app.add_exception_handler(PendingApprovalError, change_requests.pending_approval_handler)   # dört göz: 202
    # Akışlı uçlar Traefik'te tamponsuz (buffering yanıtı da tutar): gövde sınırı burada
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.stream_max_body_bytes,
                       applies=lambda path: path.endswith("/stream") or path.startswith(("/embed/v1/", "/v1/embed/")))


configure_logging("portal-api")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
