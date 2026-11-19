"""api-bridge süreci (connections; M3: `apps/` bileşimi): müşterinin REST API'sini MCP sunucusu olarak sunar."""
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.api_bridge.config import get_bridge_settings
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.crypto import make_crypto
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from modules.connections.adapters.http_caller import HttpApiCaller
from modules.connections.adapters.pg_bridge_store import DbApiStore
from modules.connections.api import bridge_admin, bridge_mcp, health
from modules.connections.services.bridge import BridgeService
from modules.platform.adapters.pg_limits import PgTenantLimits

log = logging.getLogger("hisar.api_bridge")


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde (sahte müşteri API'si)."""
    settings = get_bridge_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not (settings.api_bridge_secret and settings.api_bridge_token_portal and settings.api_secrets_key
                and settings.database_url):
            raise RuntimeError("API_BRIDGE_SECRET, API_BRIDGE_TOKEN_PORTAL, API_SECRETS_KEY ve DATABASE_URL gerekli "
                               "(kasa; make env-sync)")
        if transport is None and not settings.egress_proxy:
            log.warning("api_bridge.no_egress_proxy")            # yalnızca yerel; sunucuda check-env yakalar
        crypto = make_crypto("api-secrets", settings.api_secrets_key)   # kasada transit (SG F1.7)
        if crypto is None:
            raise RuntimeError("API_SECRETS_KEY ya da kasa gerekli (müşteri API sırrı)")
        engine = make_engine(settings.database_url)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        dev = frozenset(h.strip() for h in settings.mcp_dev_hosts.split(",") if h.strip())
        async with httpx.AsyncClient(proxy=settings.egress_proxy, trust_env=False, transport=transport) as client:
            app.state.bridge = BridgeService(DbApiStore(sessions, crypto),
                                             HttpApiCaller(client, dev),
                                             PgTenantLimits(sessions, load_defaults(settings.limits_file)))
            async with app.state.mcp.run():
                with metrics.serve(settings.metrics_port):
                    yield
        await engine.dispose()

    app = FastAPI(title="Hisar api-bridge", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    app.state.bridge_secret = settings.api_bridge_secret          # uçların bağımlılıkları (modules/connections/api)
    app.state.service_tokens = {"portal-api": (settings.api_bridge_token_portal,
                                               settings.api_bridge_token_portal_previous)}
    app.state.spec_fetch_max_bytes = settings.spec_fetch_max_bytes
    app.state.mcp = bridge_mcp.session_manager(h.strip() for h in settings.api_bridge_hosts.split(",") if h.strip())
    errors.install(app, "api-bridge", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(bridge_mcp.router)
    app.include_router(bridge_admin.router)
    return app


configure_logging("api-bridge")
app = create_app()
