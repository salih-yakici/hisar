import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from rag_service.api import health, search
from rag_service.config import get_rag_settings
from rag_service.dependencies import build_reranker

log = logging.getLogger("hisar.rag")


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_rag_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not settings.rag_service_token:
            raise RuntimeError("RAG_SERVICE_TOKEN tanımlı değil (infra/.env)")
        if not settings.system_ingest_key:
            raise RuntimeError("SYSTEM_INGEST_KEY tanımlı değil (make ingest-key, docs/05)")
        app.state.limit_defaults = load_defaults(settings.limits_file)
        app.state.reranker = build_reranker(settings.reranker)
        if settings.reranker == "none":
            log.warning("search.reranker_disabled")     # docs/04: yerelde beklenen durum
        engine = make_engine()
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=30.0,
                                         transport=transport) as client:
                app.state.http = client
                with metrics.serve(settings.metrics_port):
                    yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Hisar rag-service", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    errors.install(app, "rag-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(search.router)
    return app


configure_logging("rag-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
