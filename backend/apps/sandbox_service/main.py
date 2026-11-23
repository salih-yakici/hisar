"""sandbox-service süreci (ADR-042; M1: ilk `apps/` bileşimi): oturum servisi + uçlar `modules/sandbox`'ta."""
import json
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from apps.sandbox_service.config import get_sandbox_settings
from apps.sandbox_service.dependencies import agent_sandbox
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.job_token import JobTokenVerifier
from hisar_core.log import configure_logging
from modules.sandbox.adapters.http_mcp_relay import HttpMcpRelay
from modules.sandbox.api import health, sessions
from modules.sandbox.api.deps import JOB_ISSUERS
from modules.sandbox.contract import JOB_TOKEN_AUDIENCE
from modules.sandbox.domain.spec import Limits

log = logging.getLogger("hisar.sandbox")


def create_app() -> FastAPI:
    settings = get_sandbox_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if not all(settings.service_tokens().values()):
            raise RuntimeError("SANDBOX_TOKEN_AGENT / SANDBOX_TOKEN_RUNS tanımlı değil (make sandbox-cluster-service)")
        jwks = json.loads(settings.sandbox_job_jwks or "{}")
        if not jwks.get("keys"):
            raise RuntimeError("SANDBOX_JOB_JWKS tanımlı değil (make sandbox-cluster-service; kasadaki iş anahtarları)")
        caps = Limits(settings.max_cpu_millis, settings.max_memory_mb, settings.max_pids, settings.max_disk_mb,
                      settings.max_exec_timeout_s, settings.max_session_ttl_s)
        app.state.service_tokens = settings.service_tokens()
        app.state.job_tokens = JobTokenVerifier(jwks, JOB_TOKEN_AUDIENCE, JOB_ISSUERS)
        # Tarayıcı MCP geçidi (TA): bağlantı kısa, okuma tarayıcı işleminin süresi kadar (gezinme 30 sn + pay)
        async with agent_sandbox(settings, caps) as svc, httpx.AsyncClient(
                timeout=httpx.Timeout(120, connect=5)) as relay_client:
            app.state.sessions = svc
            app.state.relay = HttpMcpRelay(relay_client)
            if svc.runtime == "runc":
                log.warning("sandbox.weak_isolation")      # yalnızca yerel geliştirme (ADR-042)
            await svc.probe()                             # küme erişilemiyorsa servis başlamaz
            log.info("sandbox.ready", extra={"runtime": svc.runtime, "egress": svc.egress_available,
                                             "browser": svc.browser_available})
            with metrics.serve(settings.metrics_port):
                yield

    app = FastAPI(title="Hisar sandbox-service", lifespan=lifespan, **docs_urls(expose=settings.expose_api_docs))
    errors.install(app, "sandbox-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(sessions.router)
    return app


configure_logging("sandbox-service")
app = create_app()
