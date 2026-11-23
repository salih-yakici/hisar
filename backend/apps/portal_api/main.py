from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from prometheus_client import REGISTRY
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.api import health
from apps.portal_api.api.connections import mcp
from apps.portal_api.api.conversations import conversations, general_chat, playground, question_insights
from apps.portal_api.api.evaluation import evaluations
from apps.portal_api.api.harness import actions, files, memory, tasks, webhooks
from apps.portal_api.api.inference import models
from apps.portal_api.api.knowledge import collections, documents
from apps.portal_api.api.marketplace import marketplace
from apps.portal_api.api.platform import api_keys, auth, change_requests, guardrails, signup, sso, tenants, users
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
from apps.portal_api.wiring.connections import build_provisioning, build_team_sync
from apps.portal_api.wiring.evaluation import build_eval_runner
from apps.portal_api.wiring.events import EVENTS_QUEUE
from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES, build_schedules
from apps.portal_api.wiring.platform import build_notifications
from apps.portal_api.wiring.tasks import build_task_fire
from hisar_core import durable, errors, metrics
from hisar_core.body_limit import BodyLimitMiddleware
from hisar_core.config import docs_urls
from hisar_core.db import make_engine, vault_credentials
from hisar_core.jobs import Queue
from hisar_core.limits import Limit, load_defaults
from hisar_core.log import configure_logging
from hisar_core.processes import PORTAL_APP
from modules.connections.adapters.mcp_catalog import load_mcp_catalog, load_tool_labels
from modules.connections.contract import TEAM_SYNC_QUEUE
from modules.connections.workflows.events import ConnectionEvents
from modules.connections.workflows.provision import ProvisionWorkflows
from modules.connections.workflows.team import TeamSyncWorkflows
from modules.conversations.workflows.events import ConversationEvents
from modules.evaluation.contract import EVAL_QUEUE
from modules.evaluation.workflows.eval import EvalWorkflows
from modules.evaluation.workflows.events import EvaluationEvents
from modules.harness.adapters.dbos_task_scheduler import DbosTaskScheduler
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.harness.contract import TASK_QUEUE, WEBHOOK_QUEUE
from modules.harness.workflows.tasks import TaskWorkflows
from modules.knowledge.contract import INGEST_QUEUE
from modules.platform.adapters.guardrail_pack import load_pack
from modules.platform.contract import NOTIFY_QUEUE, PendingApproval
from modules.platform.workflows.notify import NotifyWorkflows
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.workflows.events import StudioEvents

# Göstergesi izlenen kuyruklar (bütün süreçlerinki; ad sözleşmedir)
JOB_QUEUES = (INGEST_QUEUE, EVAL_QUEUE, NOTIFY_QUEUE, EVENTS_QUEUE, WEBHOOK_QUEUE, TEAM_SYNC_QUEUE, TASK_QUEUE)


def create_app(http_transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:  # noqa: PLR0915 DZ2 taban (ADR-094)
    """`http_transport` yalnızca testlerde sahte Keycloak vermek için."""
    settings = get_portal_settings()
    if settings.portal_url.startswith("https://") and not settings.session_cookie_secure:
        # TLS arkasında Secure olmayan oturum çerezi düz HTTP'ye sızabilir (security Ö5)
        raise RuntimeError("PORTAL_URL https iken SESSION_COOKIE_SECURE=true olmalı")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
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
        engine = make_engine()
        app.state.engine = engine
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        app.state.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        # görev koşusu dökümü (GK)
        app.state.checkpointers = TenantCheckpointers(conninfo(settings.database_url), settings.checkpoint_pool_max,
                                                      vault_credentials(settings.database_url))
        # İş kuyruğu (DBOS, H17): üretici istemci; bağlantıyı ilk kullanımda açar
        app.state.jobs_client = durable.make_client(instances=WORKFLOW_CLASSES)
        app.state.documents_bucket = None     # nesne deposu: ilk kullanımda kurulur (dependencies.get_object_store)
        app.state.sandbox_bucket = None
        try:
            async with httpx.AsyncClient(timeout=settings.http_timeout_s, transport=http_transport) as client, \
                    httpx.AsyncClient(base_url=settings.agent_service_url, timeout=settings.agent_timeout_s,
                                      transport=http_transport) as agent_http:
                app.state.http = client
                app.state.agent_http = agent_http      # asistan koşusu: Agent Protocol istemcisi (HS 4c)
                # Kullanıcı başına OAuth (ADR-072): dış istekler yalnızca çıkış vekilinden; ortama güvenilmez
                app.state.egress_http = httpx.AsyncClient(proxy=settings.egress_proxy, trust_env=False,
                                                    timeout=settings.egress_timeout_s) \
                    if settings.egress_proxy else None
                app.state.oidc = None          # ilk istekte kurulur (dependencies.get_identity_provider)
                with metrics.serve(settings.metrics_port):
                    if settings.eval_worker_enabled:
                        # Süreç içi DBOS işçisi (H17): değerlendirme kuyruğu ve zamanlanmış işler. Master key
                        # yalnızca portal-api'de kalır (security Z4); işler G/Ç beklemesi, web isteklerini bekletmez.
                        # İş akışı örnekleri launch'tan önce, bağımlılıkları kurucuda (ADR-096)
                        team_sync = build_team_sync(app.state)
                        workflows = [EvalWorkflows(build_eval_runner(app.state)),
                                     NotifyWorkflows(build_notifications(app.state)),
                                     TeamSyncWorkflows(team_sync), ConnectionEvents(team_sync),
                                     ProvisionWorkflows(build_provisioning(app.state)),
                                     TaskWorkflows(build_task_fire(app.state)),      # otonom görevler (OT O1)
                                     ConversationEvents(), EvaluationEvents(), StudioEvents()]
                        # Bütün kuyrukların göstergeleri tek yerden (portal-api kazınıyor)
                        collector = durable.JobsCollector(app.state.jobs_client, JOB_QUEUES)
                        REGISTRY.register(collector)
                        await durable.launch(PORTAL_APP, engine,
                                             [Queue(EVAL_QUEUE, worker_concurrency=settings.eval_worker_jobs,
                                                    partition_concurrency=1),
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
                    else:
                        yield
        finally:
            if getattr(app.state, "egress_http", None) is not None:
                await app.state.egress_http.aclose()
            for bucket in (app.state.documents_bucket, app.state.sandbox_bucket):
                if bucket is not None:
                    await bucket.aclose()
            await app.state.redis.aclose()
            await app.state.checkpointers.close()
            app.state.jobs_client.destroy()
            await engine.dispose()

    app = FastAPI(title="Hisar portal-api", lifespan=lifespan, dependencies=[Depends(require_csrf)],
                  **docs_urls(settings.expose_api_docs))
    errors.install(app, "portal-api", settings.metrics_port)
    app.add_exception_handler(PendingApproval, change_requests.pending_approval_handler)   # dört göz: 202
    # Akışlı uçlar Traefik'te tamponsuz (buffering yanıtı da tutar): gövde sınırı burada
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.stream_max_body_bytes,
                       applies=lambda path: path.endswith("/stream") or path.startswith(("/embed/v1/", "/v1/embed/")))
    app.include_router(health.router)
    app.include_router(memory.router)
    app.include_router(auth.router)
    app.include_router(signup.router)
    app.include_router(tenants.router)
    app.include_router(question_insights.router)
    app.include_router(tenant_settings.router)
    app.include_router(sso.router)
    app.include_router(users.router)
    app.include_router(tenant_roles.router)
    app.include_router(tenant_groups.router)
    app.include_router(api_keys.router)
    app.include_router(collections.router)
    app.include_router(voice_lexicon.router)
    app.include_router(voice_library.router)
    app.include_router(voice_consent.router)
    app.include_router(voice_studio.router)
    app.include_router(voice_detect.router)
    app.include_router(voice_batches.router)
    app.include_router(voice_design.router)
    app.include_router(voice_agent.router)
    app.include_router(voice_calls.router)
    app.include_router(documents.router)
    app.include_router(skills.router)
    app.include_router(files.router)
    app.include_router(assistant_dependencies.router)     # /assistants/{id} kalıbından önce
    app.include_router(assistants.router)
    app.include_router(lifecycle.router)
    app.include_router(template_export.router)
    app.include_router(template_updates.router)
    app.include_router(conversations.router)
    app.include_router(general_chat.router)
    app.include_router(evaluations.router)
    app.include_router(usage.router)
    app.include_router(overview.router)
    app.include_router(playground.router)
    app.include_router(models.router)
    app.include_router(guardrails.router)
    app.include_router(embed.router)
    app.include_router(mcp.router)
    app.include_router(webhooks.router)
    app.include_router(tasks.router)               # otonom görevler (OT O1)
    app.include_router(actions.router)             # asistan işlemine dört göz (KK-B)
    app.include_router(tasks.public)               # görev olay tetiği (OT O2; API ana makinesi)
    app.include_router(sandbox_domains.router)
    app.include_router(sandbox_domains.internet_router)
    app.include_router(change_requests.router)
    app.include_router(marketplace.router)
    return app


configure_logging("portal-api")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
