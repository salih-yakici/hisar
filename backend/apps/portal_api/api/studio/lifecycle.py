"""Asistan yaşam döngüsü uçları (ADR-043, ADR-047): yayın penceresi, yayın, üretime alma, sürümler, geri dönüş.
Kademe (YT3 K8): yayın `düzenler` ya da `studio.assistants.publish`, sürümler `görür`; dört göz akışı aynen."""
from uuid import UUID

from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.assistants import assistant_out, tenant_templates, vision_roles
from apps.portal_api.api.studio.schemas import (
    AssistantOut,
    AssistantVersionDetailOut,
    AssistantVersionOut,
    LastEvalOut,
    PublishCheckOut,
    PublishIn,
    RestoreIn,
    VersionSkillOut,
)
from apps.portal_api.wiring.studio import get_publishing_service
from hisar_core.identity import Principal
from modules.studio.contract import AssistantPublishing, AssistantVersion, PublishCheck, Template, from_snapshot

router = APIRouter()


@router.get("/assistants/{assistant_id}/publish-check", response_model=PublishCheckOut)
async def publish_check(assistant_id: UUID, principal: Principal = Depends(current_principal),
                        svc: AssistantPublishing = Depends(get_publishing_service)):
    """Yayın penceresi: değişiklik, son değerlendirme (bu taslakla mı), kurumun kuralları."""
    c = await svc.publish_check(principal, assistant_id)
    return PublishCheckOut.of(c, last_eval=_last_eval(c))


@router.post("/assistants/{assistant_id}/publish", response_model=AssistantOut)
async def publish(assistant_id: UUID, body: PublishIn, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service),
                  catalog: dict[str, Template] = Depends(tenant_templates),
                  vision: frozenset[str] = Depends(vision_roles)):
    """Taslağı yeni sürüm olarak yayınla: `all` → Sohbet, API ve gömülü pencere bu sürümü çalıştırır; `test` →
    yalnızca test ortamı (`assistant:<ad>@test`, testteki gömme)."""
    return assistant_out(await svc.publish(principal, assistant_id, body.note, body.target), catalog, principal, vision)


@router.get("/assistants/{assistant_id}/promote-check", response_model=PublishCheckOut)
async def promote_check(assistant_id: UUID, principal: Principal = Depends(current_principal),
                        svc: AssistantPublishing = Depends(get_publishing_service)):
    """"Üretime al" penceresi (ADR-047): test sürümü ve kurumun kuralları (test sürümüyle)."""
    c = await svc.promote_check(principal, assistant_id)
    return PublishCheckOut.of(c, last_eval=_last_eval(c), skill_updates=[])


@router.post("/assistants/{assistant_id}/promote", response_model=AssistantOut)
async def promote(assistant_id: UUID, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service),
                  catalog: dict[str, Template] = Depends(tenant_templates),
                  vision: frozenset[str] = Depends(vision_roles)):
    """Test sürümünü üretime al (yeni sürüm açılmaz)."""
    return assistant_out(await svc.promote(principal, assistant_id), catalog, principal, vision)


@router.get("/assistants/{assistant_id}/versions", response_model=list[AssistantVersionOut])
async def versions(assistant_id: UUID, principal: Principal = Depends(current_principal),
                   svc: AssistantPublishing = Depends(get_publishing_service)):
    assistant, found = await svc.versions(principal, assistant_id)
    return [_version_out(v, assistant.published_version, assistant.test_version) for v in found]


@router.get("/assistants/{assistant_id}/versions/{version}", response_model=AssistantVersionDetailOut)
async def version(assistant_id: UUID, version: int, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service)):
    v = await svc.version(principal, assistant_id, version)
    skills = [VersionSkillOut.model_validate(k)
              for k in (from_snapshot(slug, e) for slug, e in (v.skills_snapshot or {}).items()
                        if not isinstance(e, str)) if k is not None]
    return AssistantVersionDetailOut.of(v, active=False, test=False, skills=skills)


@router.post("/assistants/{assistant_id}/versions/{version}/restore", response_model=AssistantOut)
async def restore(assistant_id: UUID, version: int, body: RestoreIn, principal: Principal = Depends(current_principal),
                  svc: AssistantPublishing = Depends(get_publishing_service),
                  catalog: dict[str, Template] = Depends(tenant_templates),
                  vision: frozenset[str] = Depends(vision_roles)):
    """Eski sürüme dön: içeriği yeni sürüm olarak yayınlanır, taslak da ona eşitlenir."""
    return assistant_out(await svc.restore(principal, assistant_id, version, body.note), catalog, principal, vision)


def _version_out(v: AssistantVersion, active: int | None, test: int | None = None) -> AssistantVersionOut:
    return AssistantVersionOut.of(v, active=v.version == active, test=v.version == test)


def _last_eval(c: PublishCheck) -> LastEvalOut | None:
    return LastEvalOut.of(c.last_eval, matches_draft=c.eval_matches_draft) if c.last_eval else None
