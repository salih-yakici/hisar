"""Operatör konsolu › Şablonlar (SK adım 3, ADR-080): taslak (YAML), yayım (yeni sürüm, değişmez), hedef, geri
çekme. platform-operator ya da catalog-editor; her yazma şablon işlem kaydına operatörün kimliğiyle. YAML bu katmanda
okunur / yazılır (iç katmanlarda yaml yok); kurallar studio'da (`parse_template`)."""
from __future__ import annotations

import json
from typing import Any

import yaml
from fastapi import APIRouter, Depends

from apps.ops_api.api.ops import catalog_operator, operator_of
from apps.ops_api.api.schemas import (
    OpsTemplateAudienceIn,
    OpsTemplateDetailOut,
    OpsTemplateDraftIn,
    OpsTemplateEventOut,
    OpsTemplateRowOut,
    OpsTemplateVersionOut,
    OpsTemplateWithdrawIn,
)
from apps.ops_api.dependencies import get_template_catalog
from apps.shared.api.templates import TemplateOut
from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.platform.domain.session import SessionData
from modules.studio.contract import CatalogDetail, RetrievalMode, TemplateCatalogAdmin

router = APIRouter(prefix="/ops/templates")


@router.get("", response_model=list[OpsTemplateRowOut])
async def list_templates(_: SessionData = Depends(catalog_operator),
                         svc: TemplateCatalogAdmin = Depends(get_template_catalog)):
    """Yerleşik (dosya, salt okunur) + konsol şablonları; kullanım yalnızca sayı."""
    return [OpsTemplateRowOut(**r.__dict__) for r in await svc.list()]


@router.get("/{slug}", response_model=OpsTemplateDetailOut)
async def get_template(slug: str, _: SessionData = Depends(catalog_operator),
                       svc: TemplateCatalogAdmin = Depends(get_template_catalog)):
    return _detail(await svc.get(slug))


@router.post("/draft", response_model=OpsTemplateDetailOut)
async def save_draft(body: OpsTemplateDraftIn, op: SessionData = Depends(catalog_operator),
                     svc: TemplateCatalogAdmin = Depends(get_template_catalog)):
    """Taslağı kaydet (yoksa oluşur): katalog biçiminde YAML (SD'nin dışa aktardığı dosya olduğu gibi) ya da form."""
    if (body.yaml is None) == (body.document is None):
        raise AppError("validation_error", 422, "Taslak için YAML ya da form alanlarından yalnızca biri gönderilir")
    raw = _parse_yaml(body.yaml) if body.yaml is not None else _form(body.document or {})
    return _detail(await svc.save_draft(operator_of(op), raw))


@router.post("/{slug}/publish", response_model=OpsTemplateDetailOut)
async def publish(slug: str, body: OpsTemplateAudienceIn, op: SessionData = Depends(catalog_operator),
                  svc: TemplateCatalogAdmin = Depends(get_template_catalog)):
    """Taslak yeni sürüm olarak yayımlanır (değişmez); hedef herkes ya da seçili kurumlar (kısa adla)."""
    return _detail(await svc.publish(operator_of(op), slug, body.audience, body.tenants))


@router.put("/{slug}/audience", response_model=OpsTemplateDetailOut)
async def set_audience(slug: str, body: OpsTemplateAudienceIn, op: SessionData = Depends(catalog_operator),
                       svc: TemplateCatalogAdmin = Depends(get_template_catalog)):
    return _detail(await svc.set_audience(operator_of(op), slug, body.audience, body.tenants))


@router.post("/{slug}/withdraw", response_model=OpsTemplateDetailOut)
async def withdraw(slug: str, body: OpsTemplateWithdrawIn, op: SessionData = Depends(catalog_operator),
                   svc: TemplateCatalogAdmin = Depends(get_template_catalog)):
    """Yeni kurulum kapanır; şablondan kurulmuş asistanlar çalışmaya devam eder."""
    return _detail(await svc.withdraw(operator_of(op), slug, body.reason))


def _parse_yaml(source: str) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(source)
    except yaml.YAMLError:
        raise _invalid("YAML okunamadı; dosyanın biçimini kontrol et") from None
    if not is_object(raw):
        raise _invalid("YAML bir şablon sözlüğü olmalı (slug, name, …)")
    return _jsonable(raw)


def _form(document: dict[str, Any]) -> dict[str, Any]:
    """Formdan gelen sözlük yeni istektir: kalkan arama kipi (`routed`) burada reddedilir, YAML dosyasında okunur."""
    if "retrieval_mode" in document and document["retrieval_mode"] not in tuple(RetrievalMode):
        raise _invalid(f"retrieval_mode: {', '.join(RetrievalMode)}")
    return _jsonable(document)


def _invalid(reason: str) -> AppError:
    return AppError("template_invalid", 422, reason, [{"field": "reason", "issue": reason}])


def _jsonable(raw: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(raw, ensure_ascii=False, default=str))      # tarih vb. → metin (jsonb)


def _detail(d: CatalogDetail) -> OpsTemplateDetailOut:
    e = d.entry
    return OpsTemplateDetailOut(
        slug=e.slug, status=e.status, audience=e.audience, audience_tenants=list(d.audience_slugs),
        latest_version=e.latest_version, created_by=e.created_by, updated_at=e.updated_at,
        draft=e.draft, draft_yaml=yaml.safe_dump(e.draft, allow_unicode=True, sort_keys=False, width=110),
        card=TemplateOut.model_validate(d.template) if d.template else None, problem=d.problem,
        unpublished_changes=d.unpublished_changes,
        versions=[OpsTemplateVersionOut(**v.__dict__) for v in e.versions],
        events=[OpsTemplateEventOut(**v.__dict__) for v in e.events])
