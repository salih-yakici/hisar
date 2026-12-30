from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.agent_service.api import agent_protocol, chat, health, runs
from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import WORKFLOW_CLASSES
from apps.agent_service.wiring.infra import (
    build_file_store,
    build_guard_tokens,
    build_image_reader,
    build_marketplace_source,
    build_presentation,
    build_run_detail,
    build_sandbox,
    build_scaling,
    build_web_search,
    sandbox_http,
)
from hisar_core import durable, errors, metrics
from hisar_core.body_limit import BodyLimitMiddleware
from hisar_core.config import docs_urls, get_settings, required
from hisar_core.db import (
    make_engine,
    vault_credentials,
)
from hisar_core.images import BoundedImageCleaner
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from modules.harness.adapters.catalog_files import load_harness
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.harness.services.code_session import drain
from modules.inference.adapters.toml_catalog import catalog
from modules.studio.adapters.catalog_files import load_skills


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_agent_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        # Kısıt dosyası hatalıysa servis başlamaz (docs/11)
        app.state.limit_defaults = load_defaults(settings.limits_file)
        build_scaling(app.state, settings)            # tek kopya: süreç içi kapı; Redis varsa ortak (ADR-048)
        app.state.skills = load_skills(settings.catalog_dir / "skills")
        app.state.image_cleaner = BoundedImageCleaner(concurrency=settings.image_clean_concurrency,   # GR
                                                      timeout_s=settings.image_clean_timeout_s)
        app.state.harness = load_harness(settings.catalog_dir / "harness" / "system.md")       # ADR-041
        engine = make_engine()
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        # ADR-064
        app.state.checkpointers = TenantCheckpointers(conninfo(required(get_settings().database_url, "DATABASE_URL")),
                                                      get_settings().checkpoint_pool_max,
                                                      vault_credentials(get_settings().database_url),
                                                      embedding_dims=catalog(settings.models_file,
                                                                             settings.model_backend).dimensions())
        app.state.file_store = build_file_store(settings, app.state.sessions)     # ADR-042; yoksa None
        app.state.image_reader = build_image_reader(settings, app.state)          # GR; sır yoksa None
        app.state.marketplace_source = build_marketplace_source(settings, app.state)   # MP adım 4; yoksa None
        app.state.guard_tokens = build_guard_tokens("agent-service")                  # KS; kasa yoksa None
        # webhook teslim işi kayıtla aynı transaction'da (H17); iş akışı → sınıf eşlemesi (ADR-096)
        app.state.jobs_client = durable.make_client(instances=WORKFLOW_CLASSES)
        try:
            async with httpx.AsyncClient(
                base_url=settings.litellm_base_url,
                timeout=settings.litellm_timeout_s,
                transport=transport,
            ) as client:
                app.state.http = client
                build_web_search(settings, app.state)          # WA; kurulumda kapalıysa None
                app.state.run_details = build_run_detail(settings, client, app.state.sessions)    # KAY; kapalıysa None
                app.state.presentation = build_presentation(settings, client, "agent-service")   # SM; yoksa None
                # sandbox-service: komutlar uzun sürebilir; ayrı istemci (zaman aşımı istek başına)
                async with sandbox_http(settings) as sandbox_client:
                    app.state.sandbox = build_sandbox(settings, sandbox_client)
                    with metrics.serve(settings.metrics_port):
                        yield
                    await drain()                      # süren kaydet + kapat işleri (CAK); istemci ve depo açıkken
        finally:
            await app.state.checkpointers.close()
            if getattr(app.state, "web_http", None) is not None:
                await app.state.web_http.aclose()
            if app.state.file_store is not None:
                await app.state.file_store.aclose()
            if getattr(app.state, "images_bucket", None) is not None:
                await app.state.images_bucket.aclose()
            app.state.jobs_client.destroy()
            await engine.dispose()
            if getattr(app.state, "redis", None) is not None:
                await app.state.redis.aclose()

    app = FastAPI(title="Hisar agent-service", lifespan=lifespan, **docs_urls(expose=settings.expose_api_docs))
    errors.install(app, "agent-service", settings.metrics_port, adopt_request_id=True)
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)   # Traefik tamponlamadan (akış)
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(runs.router)
    app.include_router(agent_protocol.router)
    return app


configure_logging("agent-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
