"""docgen-service iç uçları (SM, B3; iç ağ). Her uç iki kanıt ister (security koşul 5): çağıran başına servis
belirteci (`x-hisar-service-token`) ve kasada imzalı iş belirteci (`x-hisar-job-token`, `aud = docgen-service`,
imzalayan o çağıranın anahtarı). Kurum yalnızca iş belirtecinden; gövdede ya da yolda kurum yok.

- `PUT /internal/templates/{template_id}` (portal-api): ham gövde .pptx / .potx → doğrulanır, saklanır; anahtar,
  envanter, boyut, sha256 döner.
- `PUT /internal/logos/{logo_id}` (portal-api): ham gövde PNG / JPEG → temizlenmiş PNG saklanır; anahtar döner.
- `DELETE /internal/objects/{object_id}` (portal-api): `docgen/<kurum>/<object_id>` silinir (idempotent).
- `POST /internal/render` (agent-service, runs-worker): `Deck` JSON → .pptx (base64), dosya adı, slayt sayısı.
- `POST /internal/preview` (agent-service, runs-worker): `Deck` JSON → HTML önizleme (A3 tüketicisi; portala çıkmaz).
- `GET /health`.

Geçersiz yapı (`DeckError`) HTTP hata kodu değil: 422 `{"deck_error": {path, reason}}`; çağıran modele araç hatası
olarak verir. Gövde, yapı ve metin loglanmaz.
"""
from __future__ import annotations

import base64
from collections.abc import Awaitable, Callable
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from hisar_core.errors import AppError
from hisar_core.job_token import JOB_TOKEN_HEADER
from hisar_core.service_token import require_service_token
from modules.docgen.api.deck_wire import deck_from_json
from modules.docgen.contract import DOCGEN_TOKEN_SIGNERS, RENDER_CALLERS, TEMPLATE_CALLERS, DeckError
from modules.docgen.services.processing import TemplateProcessing
from modules.docgen.services.rendering import RenderService

router = APIRouter()


def caller_tenant(callers: frozenset[str]) -> Callable[[Request], Awaitable[UUID]]:
    """Servis belirteci → çağıran; çağıran bu uca açık olmalı; iş belirteci o çağıranın anahtarıyla imzalı olmalı."""
    async def tenant(request: Request) -> UUID:
        await require_service_token(lambda: request.app.state.service_tokens)(request)
        caller = str(getattr(request.state, "service_caller", ""))
        if caller not in callers:
            raise AppError("not_authenticated", 401, "Bu uç bu çağırana açık değil")
        found = request.app.state.services.verifier.verify(request.headers.get(JOB_TOKEN_HEADER),
                                                           DOCGEN_TOKEN_SIGNERS[caller])
        if found is None:
            raise AppError("not_authenticated", 401, "İş belirteci geçersiz")
        return found
    return tenant


template_tenant = caller_tenant(TEMPLATE_CALLERS)
render_tenant = caller_tenant(RENDER_CALLERS)


def get_processing(request: Request) -> TemplateProcessing:
    return request.app.state.services.processing


def get_rendering(request: Request) -> RenderService:
    return request.app.state.services.rendering


async def deck_error_response(_request: Request, exc: Exception) -> JSONResponse:
    """Geçersiz sunum yapısı: yol + Türkçe neden (metin içeriği yok)."""
    if not isinstance(exc, DeckError):
        raise exc
    return JSONResponse({"deck_error": {"path": exc.path, "reason": exc.reason}}, status_code=422)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.put("/internal/templates/{template_id}")
async def store_template(template_id: UUID, request: Request, tenant: UUID = Depends(template_tenant),
                         svc: TemplateProcessing = Depends(get_processing)) -> dict[str, object]:
    stored = await svc.store_template(tenant, template_id, await request.body())
    return {"object_key": stored.object_key, "inventory": dict(stored.inventory), "size": stored.size,
            "sha256": stored.sha256}


@router.put("/internal/logos/{logo_id}")
async def store_logo(logo_id: UUID, request: Request, tenant: UUID = Depends(template_tenant),
                     svc: TemplateProcessing = Depends(get_processing)) -> dict[str, str]:
    return {"object_key": await svc.store_logo(tenant, logo_id, await request.body())}


@router.delete("/internal/objects/{object_id}", status_code=204)
async def delete_object(object_id: UUID, tenant: UUID = Depends(template_tenant),
                        svc: TemplateProcessing = Depends(get_processing)) -> Response:
    await svc.delete(tenant, object_id)
    return Response(status_code=204)


@router.post("/internal/render")
async def render(request: Request, tenant: UUID = Depends(render_tenant),
                 svc: RenderService = Depends(get_rendering)) -> dict[str, object]:
    rendered = await svc.render(tenant, deck_from_json(await request.body()))
    return {"filename": rendered.filename, "slide_count": rendered.slide_count,
            "content_b64": base64.b64encode(rendered.content).decode()}


@router.post("/internal/preview")
async def preview(request: Request, tenant: UUID = Depends(render_tenant),
                  svc: RenderService = Depends(get_rendering)) -> dict[str, str]:
    return {"html": await svc.preview_html(tenant, deck_from_json(await request.body()))}
