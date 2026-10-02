from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core import errors
from portal_api.config import get_portal_settings
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from portal_api.api import api_keys, auth, health, signup, tenants, users
from portal_api.api.security import require_csrf


def create_app(http_transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`http_transport` yalnızca testlerde sahte Keycloak vermek için."""
    settings = get_portal_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.limit_defaults = load_defaults(settings.limits_file)   # bozuksa başlamaz (docs/11)
        engine = make_engine()
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        app.state.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            async with httpx.AsyncClient(timeout=10.0, transport=http_transport) as client:
                app.state.http = client
                yield
        finally:
            await app.state.redis.aclose()
            await engine.dispose()

    app = FastAPI(title="Hisar portal-api", lifespan=lifespan, dependencies=[Depends(require_csrf)])
    errors.install(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(signup.router)
    app.include_router(tenants.router)
    app.include_router(users.router)
    app.include_router(api_keys.router)
    return app


app = create_app()
