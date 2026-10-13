import os

# LangSmith (LangChain bulut izleme) ZORLA kapalı: langgraph bağımlılığıyla gelir; veri yurt dışına çıkmaz
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from collections.abc import AsyncIterator  # noqa: E402
from contextlib import asynccontextmanager

import httpx  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402

from agent_service.adapters.catalog_files import load_harness, load_mcp_hints  # noqa: E402
from agent_service.adapters.checkpointer import TenantCheckpointers, conninfo  # noqa: E402
from agent_service.api import agent_protocol, chat, health, runs  # noqa: E402
from agent_service.config import get_agent_settings  # noqa: E402
from agent_service.dependencies import build_file_store, build_sandbox, build_scaling  # noqa: E402
from agent_service.services.run_service import booted_now  # noqa: E402
from hisar_core import durable, errors, metrics  # noqa: E402
from hisar_core.assistants import load_skills  # noqa: E402
from hisar_core.body_limit import BodyLimitMiddleware
from hisar_core.config import docs_urls, get_settings  # noqa: E402
from hisar_core.db import make_engine  # noqa: E402
from hisar_core.limits import load_defaults  # noqa: E402
from hisar_core.log import configure_logging  # noqa: E402


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_agent_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Kısıt dosyası hatalıysa servis başlamaz (docs/11)
        app.state.limit_defaults = load_defaults(settings.limits_file)
        build_scaling(app.state, settings)            # tek kopya: süreç içi kapı; Redis varsa ortak (ADR-048)
        app.state.run_tasks = {}                       # arka plan çalıştırmaları (ADR-046), süreç içi
        app.state.booted_at = booted_now()
        app.state.skills = load_skills(settings.catalog_dir / "skills")
        app.state.harness = load_harness(settings.catalog_dir / "harness" / "system.md")       # ADR-041
        app.state.mcp_hints = load_mcp_hints(settings.catalog_dir / "mcp" / "catalog.yaml")
        engine = make_engine()
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        app.state.checkpointers = TenantCheckpointers(conninfo(get_settings().database_url))   # ADR-064
        app.state.file_store = build_file_store(settings, app.state.sessions)     # ADR-042; yoksa None
        app.state.jobs_client = durable.make_client()  # webhook teslim işi kayıtla aynı transaction'da (H17)
        try:
            async with httpx.AsyncClient(
                base_url=settings.litellm_base_url,
                timeout=settings.litellm_timeout_s,
                transport=transport,
            ) as client:
                app.state.http = client
                # sandbox-service: komutlar uzun sürebilir; ayrı istemci (zaman aşımı istek başına)
                async with httpx.AsyncClient(timeout=60.0) as sandbox_client:
                    app.state.sandbox = build_sandbox(settings, sandbox_client)
                    with metrics.serve(settings.metrics_port):
                        yield
        finally:
            await app.state.checkpointers.close()
            if app.state.file_store is not None:
                await app.state.file_store.aclose()
            app.state.jobs_client.destroy()
            await engine.dispose()
            if getattr(app.state, "redis", None) is not None:
                await app.state.redis.aclose()

    app = FastAPI(title="Hisar agent-service", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    errors.install(app, "agent-service", settings.metrics_port, adopt_request_id=True)
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)   # Traefik tamponlamadan (akış)
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(runs.router)
    app.include_router(agent_protocol.router)
    return app


configure_logging("agent-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
