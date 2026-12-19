"""Kurum sunum şablonları (SM adım 7, docs/03 › Sunum şablonları): hepsi `docgen.templates.manage`. Yükleme çok
parçalı tek dosya; gövde Content-Length ile kurumun sınırına karşı okunmadan denetlenir (`template_too_large` /
`logo_invalid` 413 / 422), dosyayı yalnızca docgen-service açar. Başka kurumun şablonu 404. İnce router: karar
`TemplatesService`'te."""
from __future__ import annotations

from pathlib import PurePath
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from apps.portal_api.api.docgen.schemas import PresentationTemplateOut, PresentationTemplatePatch, template_out
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.wiring.docgen import TemplatePeople, docgen_actor_user, docgen_people, get_templates_service
from hisar_core.errors import AppError
from hisar_core.http import IdempotencyKey
from hisar_core.identity import Principal
from modules.docgen.domain.templates import NAME_MAX, TEMPLATE_TOO_LARGE
from modules.docgen.services.templates import TemplatesService

router = APIRouter(prefix="/presentation-templates")


@router.get("", response_model=list[PresentationTemplateOut])
async def list_templates(principal: Principal = Depends(current_principal),
                         svc: TemplatesService = Depends(get_templates_service),
                         who: TemplatePeople = Depends(docgen_people)):
    records = await svc.list(principal)
    people = await who(records)                       # yükleyen e-postaları izin denetiminden sonra
    return [template_out(r, people) for r in records]


@router.post("", response_model=PresentationTemplateOut, status_code=201, openapi_extra=UPLOAD_BODY)
async def upload_template(request: Request, principal: Principal = Depends(current_principal), *,
                          name: str | None = Query(None, min_length=1, max_length=NAME_MAX),
                          is_default: bool = False, svc: TemplatesService = Depends(get_templates_service),
                          user: UUID | None = Depends(docgen_actor_user),
                          who: TemplatePeople = Depends(docgen_people),
                          idempotency_key: IdempotencyKey = None):
    """.pptx / .potx (makrosuz, slaytsız). `name` verilmezse dosya adından. `Idempotency-Key`: aynı anahtar ve dosya
    ikinci şablon açmaz, ilkini döner."""
    ceiling, _ = await svc.upload_ceilings(principal)
    async with single_file(request, ceiling, AppError(*TEMPLATE_TOO_LARGE)) as file:
        content = await file.read(ceiling + 1)
        title = name or PurePath(file.filename or "").stem
    record = await svc.create(principal, title, content, make_default=is_default, user_id=user,
                              idempotency_key=idempotency_key)
    return template_out(record, await who([record]))


@router.get("/{template_id}", response_model=PresentationTemplateOut)
async def get_template(template_id: UUID, principal: Principal = Depends(current_principal),
                       svc: TemplatesService = Depends(get_templates_service),
                       who: TemplatePeople = Depends(docgen_people)):
    record = await svc.get(principal, template_id)
    return template_out(record, await who([record]))


@router.patch("/{template_id}", response_model=PresentationTemplateOut)
async def update_template(template_id: UUID, body: PresentationTemplatePatch,
                          principal: Principal = Depends(current_principal),
                          svc: TemplatesService = Depends(get_templates_service),
                          user: UUID | None = Depends(docgen_actor_user),
                          who: TemplatePeople = Depends(docgen_people)):
    record = await svc.update(principal, template_id, **body.model_dump(), user_id=user)
    return template_out(record, await who([record]))


@router.delete("/{template_id}", status_code=204)
async def delete_template(template_id: UUID, principal: Principal = Depends(current_principal),
                          svc: TemplatesService = Depends(get_templates_service),
                          user: UUID | None = Depends(docgen_actor_user)) -> Response:
    await svc.delete(principal, template_id, user)
    return Response(status_code=204)


@router.put("/{template_id}/logo", response_model=PresentationTemplateOut, openapi_extra=UPLOAD_BODY)
async def set_logo(template_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                   svc: TemplatesService = Depends(get_templates_service),
                   user: UUID | None = Depends(docgen_actor_user),
                   who: TemplatePeople = Depends(docgen_people)):
    """PNG / JPEG; sunucu meta verisiz PNG'ye yeniden kodlar."""
    _, ceiling = await svc.upload_ceilings(principal)
    too_large = AppError("logo_invalid", 422, "Logo dosyası boyut sınırını aşıyor")
    async with single_file(request, ceiling, too_large) as file:
        content = await file.read(ceiling + 1)
    record = await svc.set_logo(principal, template_id, content, user)
    return template_out(record, await who([record]))


@router.delete("/{template_id}/logo", response_model=PresentationTemplateOut)
async def remove_logo(template_id: UUID, principal: Principal = Depends(current_principal),
                      svc: TemplatesService = Depends(get_templates_service),
                      user: UUID | None = Depends(docgen_actor_user),
                      who: TemplatePeople = Depends(docgen_people)):
    record = await svc.remove_logo(principal, template_id, user)
    return template_out(record, await who([record]))
