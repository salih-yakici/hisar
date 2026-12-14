"""litellm-admin süreci (SG F1.8, TL 2026-11-17): portal-api'nin LiteLLM yönetim API'sine giden tek yolu.

Kural denetimli ara geçit: çağıranın belirtecini doğrular (portal-api; guard-service yalnızca kurumun yargıç
anahtarı için, KS adım 9a), isteği `modules/platform/domain/litellm_gate.py` kurallarıyla denetler, ana anahtarı
kendisi ekleyip LiteLLM'e iletir; yanıtı (MCP akışı dahil) olduğu gibi döndürür.
portal-api'nin bağdaştırıcıları aynı kalır (adres ve anahtar değişir). Kullanıcı kipindeki MCP keşfi kendi kısa
ömürlü anahtarını taşır: o istek ana anahtar almadan aynen geçer (LiteLLM anahtarı kendisi doğrular). İç ağda, dışarı
rota yok; gövde loglanmaz. Hata gövdesi ortak biçimde (`hisar_core.errors`, `request_id` ile).
"""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse

from apps.litellm_admin.config import get_admin_gate_settings
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.log import configure_logging
from hisar_core.service_token import match_service_token
from modules.inference.adapters.litellm_deployments import deployments
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.domain.litellm_gate import MCP_PATH, DeniedError, GateRules, canonical, check, check_guard

log = logging.getLogger("hisar.litellm_admin")
HOP = {"host", "authorization", "content-length", "connection", "transfer-encoding", "keep-alive", "upgrade",
       "accept-encoding"}
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
GUARD = "guard-service"      # yalnızca kurumun yargıç anahtarı (KS adım 9a)


def build_rules(models_file: Path, backend: str) -> GateRules:
    cat = catalog(models_file, backend)
    return GateRules(deployments=frozenset(canonical(d["model_name"], d["litellm_params"]) for d in deployments(cat)),
                     customer_models=frozenset(cat.customer_names()),
                     models=frozenset(m.name for m in cat.models.values()))


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde (sahte LiteLLM)."""
    settings = get_admin_gate_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if not (settings.litellm_master_key and settings.litellm_admin_token_portal):
            raise RuntimeError("LITELLM_MASTER_KEY ve LITELLM_ADMIN_TOKEN_PORTAL gerekli (kasa)")
        app.state.rules = build_rules(settings.models_file, settings.model_backend)
        async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=httpx.Timeout(60, connect=5),
                                     transport=transport) as client:
            app.state.client = client
            with metrics.serve(settings.metrics_port):   # METRICS_PORT: ayrı iç port (DZ1 B2; diğer süreçlerle aynı)
                yield

    app = FastAPI(title="Hisar litellm-admin", lifespan=lifespan, **docs_urls(expose=False))

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok"}

    @app.api_route("/{path:path}", methods=METHODS, include_in_schema=False)
    async def gate(path: str, request: Request) -> Response:
        path = "/" + path
        bearer = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        caller = match_service_token(bearer, {
            "portal-api": (settings.litellm_admin_token_portal, settings.litellm_admin_token_portal_previous),
            GUARD: (settings.litellm_admin_token_guard, settings.litellm_admin_token_guard_previous)})
        raw = await request.body()
        if caller is None:
            if not (MCP_PATH.match(path) and bearer.startswith("sk-")):   # kullanıcı anahtarlı MCP keşfi
                raise errors.AppError("not_authenticated", 401, "Servis belirteci geçersiz")
            auth = request.headers["authorization"]
        else:
            try:
                body = json.loads(raw) if raw else None
            except ValueError:
                raise errors.AppError("validation_error", 422, "İstek gövdesi JSON değil") from None
            try:
                (check_guard if caller == GUARD else check)(request.method, path, body, app.state.rules)
            except DeniedError as exc:
                log.warning("litellm_admin.denied", extra={"caller": caller, "method": request.method, "path": path,
                                                           "reason": str(exc)})
                raise errors.AppError("forbidden", 403, str(exc)) from None
            auth = f"Bearer {settings.litellm_master_key}"
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP} | {"authorization": auth}
        client: httpx.AsyncClient = app.state.client
        upstream = await client.send(client.build_request(request.method, path, params=request.query_params,
                                                          content=raw, headers=headers), stream=True)
        out = {k: v for k, v in upstream.headers.items() if k.lower() not in HOP | {"content-encoding"}}

        async def body_iter() -> AsyncIterator[bytes]:
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()
        return StreamingResponse(body_iter(), status_code=upstream.status_code, headers=out)

    errors.install(app, "litellm-admin", settings.metrics_port)
    return app


app = create_app()
configure_logging("litellm-admin")
