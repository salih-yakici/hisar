"""sandbox-service süreci (ADR-042; M1: ilk `apps/` bileşimi): oturum servisi + uçlar `modules/sandbox`'ta."""
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from apps.sandbox_service.backends import agent_sandbox, docker
from apps.sandbox_service.config import get_sandbox_settings
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.log import configure_logging
from modules.sandbox.api import health, sessions
from modules.sandbox.domain.spec import Limits

log = logging.getLogger("hisar.sandbox")


def create_app(transport: httpx.AsyncBaseTransport | None = None, probe: bool = True) -> FastAPI:
    """`transport` / `probe` yalnızca testlerde (sahte Docker)."""
    settings = get_sandbox_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not settings.sandbox_service_token:
            raise RuntimeError("SANDBOX_SERVICE_TOKEN tanımlı değil (infra/.env)")
        caps = Limits(settings.max_cpu_millis, settings.max_memory_mb, settings.max_pids, settings.max_disk_mb,
                      settings.max_exec_timeout_s, settings.max_session_ttl_s)
        app.state.service_token = settings.sandbox_service_token
        backend = agent_sandbox(settings, caps) if settings.sandbox_backend == "agent-sandbox" else \
            docker(settings, caps, transport)
        async with backend as svc:
            app.state.sessions = svc
            if svc.runtime == "runc":
                log.warning("sandbox.weak_isolation")      # yalnızca yerel geliştirme (ADR-042)
            if probe:
                swept = await svc.sweep()
                await svc.probe()                         # runsc / imaj / küme yoksa servis başlamaz
                log.info("sandbox.ready", extra={"runtime": svc.runtime, "swept": swept,
                                                 "backend": settings.sandbox_backend,
                                                 "egress": svc.egress_available})
            with metrics.serve(settings.metrics_port):
                yield

    app = FastAPI(title="Hisar sandbox-service", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    errors.install(app, "sandbox-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(sessions.router)
    return app


configure_logging("sandbox-service")
app = create_app()
