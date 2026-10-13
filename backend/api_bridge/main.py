import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from api_bridge.adapters.http_caller import HttpApiCaller
from api_bridge.adapters.store_db import DbApiStore
from api_bridge.api import admin, health, mcp
from api_bridge.config import get_bridge_settings
from api_bridge.services.bridge import BridgeService
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from hisar_core.secretbox import SecretBox
from modules.platform.adapters.pg_limits import PgTenantLimits

log = logging.getLogger("hisar.api_bridge")


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde (sahte müşteri API'si)."""
    settings = get_bridge_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not settings.api_bridge_secret or not settings.api_secrets_key or not settings.database_url:
            raise RuntimeError("API_BRIDGE_SECRET, API_SECRETS_KEY ve DATABASE_URL gerekli (infra/.env)")
        if transport is None and not settings.egress_proxy:
            log.warning("api_bridge.no_egress_proxy")            # yalnızca yerel; sunucuda check-env yakalar
        engine = make_engine(settings.database_url)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        dev = frozenset(h.strip() for h in settings.mcp_dev_hosts.split(",") if h.strip())
        async with httpx.AsyncClient(proxy=settings.egress_proxy, trust_env=False, transport=transport) as client:
            app.state.bridge = BridgeService(DbApiStore(sessions, SecretBox(settings.api_secrets_key)),
                                             HttpApiCaller(client, dev),
                                             PgTenantLimits(sessions, load_defaults(settings.limits_file)))
            with metrics.serve(settings.metrics_port):
                yield
        await engine.dispose()

    app = FastAPI(title="Hisar api-bridge", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    errors.install(app, "api-bridge", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(mcp.router)
    app.include_router(admin.router)
    return app


configure_logging("api-bridge")
app = create_app()
