import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.log import configure_logging
from sandbox_service.adapters.docker_api import DockerApi
from sandbox_service.api import health, sessions
from sandbox_service.config import get_sandbox_settings
from sandbox_service.domain.spec import Limits
from sandbox_service.services.sessions import EgressConfig, SessionService

log = logging.getLogger("hisar.sandbox")


def create_app(transport: httpx.AsyncBaseTransport | None = None, probe: bool = True) -> FastAPI:
    """`transport` / `probe` yalnızca testlerde (sahte Docker)."""
    settings = get_sandbox_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not settings.sandbox_service_token:
            raise RuntimeError("SANDBOX_SERVICE_TOKEN tanımlı değil (infra/.env)")
        runtime = "runc" if settings.sandbox_dev_runc else "runsc"
        if runtime == "runc":
            log.warning("sandbox.weak_isolation")      # yalnızca yerel geliştirme (ADR-042)
        caps = Limits(settings.max_cpu_millis, settings.max_memory_mb, settings.max_pids, settings.max_disk_mb,
                      settings.max_exec_timeout_s, settings.max_session_ttl_s)
        async with httpx.AsyncClient(base_url=settings.docker_api_url, timeout=30.0, transport=transport) as client:
            egress = (EgressConfig(settings.sandbox_network, settings.sandbox_egress_addr,
                                   settings.sandbox_egress_secret) if settings.egress_enabled else None)
            svc = SessionService(DockerApi(client), settings.sandbox_image, runtime, caps,
                                 settings.max_output_bytes, settings.max_file_bytes, egress)
            app.state.sessions = svc
            if probe:
                swept = await svc.sweep()
                await svc.probe()                         # runsc / imaj yoksa servis başlamaz
                log.info("sandbox.ready", extra={"runtime": runtime, "swept": swept, "egress": egress is not None})
            with metrics.serve(settings.metrics_port):
                yield

    app = FastAPI(title="Hisar sandbox-service", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    errors.install(app, "sandbox-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(sessions.router)
    return app


configure_logging("sandbox-service")
app = create_app()
