"""docgen-service süreci (SM, ADR-108; docgen modülü): kurum sunum şablonunu işleme, nesne silme ve sunum çizimi.
Yalnızca iç uçlar (Traefik'te yok, çıkış ağı yok); güvenilmez şablon dosyası yalnızca bu süreçte açılır."""
from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from PIL import Image
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.docgen_service.api import internal
from apps.docgen_service.config import get_docgen_settings
from apps.docgen_service.dependencies import build, pg_limits, template_records
from hisar_core import errors, metrics
from hisar_core.body_limit import BodyLimitMiddleware
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.images import MAX_PIXELS
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from hisar_core.objectstore import S3Bucket, S3Config
from modules.docgen.adapters.s3_objects import S3TemplateObjects
from modules.docgen.contract import DeckError

log = logging.getLogger("hisar.docgen")


def create_app() -> FastAPI:
    settings = get_docgen_settings()
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS            # süreç genelinde: python-pptx'in kendi görsel açışı dahil (koşul 8)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if problems := settings.token_problems():
            raise RuntimeError(f"{'; '.join(problems)} (kasa)")
        if not settings.docgen_store_secret:
            raise RuntimeError("DOCGEN_STORE_SECRET tanımlı değil (kasa; nesne deposu kullanıcısı docgen)")
        engine = make_engine()
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        objects = S3TemplateObjects(S3Bucket(S3Config(settings.objectstore_endpoint, settings.docgen_store_user,
                                                      settings.docgen_store_secret, settings.objectstore_secure),
                                             settings.docgen_bucket))
        defaults = load_defaults(settings.limits_file)
        try:
            app.state.services = build(settings, template_records(sessions), objects, pg_limits(sessions, defaults),
                                       defaults)
            with metrics.serve(settings.metrics_port):
                yield
        finally:
            await objects.aclose()
            await engine.dispose()

    app = FastAPI(title="Hisar docgen-service", lifespan=lifespan, **docs_urls(expose=settings.expose_api_docs))
    app.state.service_tokens = settings.service_tokens()
    errors.install(app, "docgen-service", settings.metrics_port)
    app.add_exception_handler(DeckError, internal.deck_error_response)
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.docgen_max_body_bytes)
    app.include_router(internal.router)
    return app


configure_logging("docgen-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
