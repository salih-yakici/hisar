"""Skill deposu (ADR-045, docs/03 › Skill'ler): asistan formunun listesi, platform skill'leri, kurum skill'leri."""
from fastapi import APIRouter, Depends, Request, Response

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.schemas import PublishIn, RestoreIn
from apps.portal_api.api.studio.skill_schemas import (
    PlatformSkillOut,
    ScanWarningOut,
    SkillCreateIn,
    SkillIn,
    SkillOut,
    SkillUsageOut,
    SkillVersionDetailOut,
    SkillVersionOut,
    TenantSkillOut,
)
from apps.portal_api.wiring.studio import get_skills_service
from hisar_core.identity import Principal
from modules.studio.contract import Skill, SkillDraft, SkillVersion, TenantSkill, TenantSkills

router = APIRouter(tags=["skills"])


def _suggestions(request: Request) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for card in request.app.state.mcp_catalog.values():
        for slug in card.skills:
            out.setdefault(slug, []).append(card.slug)
    return out


def _skill_out(k: Skill, suggested: dict[str, list[str]]) -> SkillOut:
    return SkillOut(slug=k.slug, name=k.name, category=k.category, description=k.description,
                    kind=k.kind, source=k.source, version=k.version,  # type: ignore[arg-type]
                    allowed_tools=list(k.allowed_tools), tool_scope=list(k.tool_scope), files=[p for p, _ in k.files],
                    suggested_for=suggested.get(k.slug, []))


@router.get("/catalog/skills", response_model=list[SkillOut])
async def available(request: Request, principal: Principal = Depends(current_principal),
                    svc: TenantSkills = Depends(get_skills_service)):
    """Asistana seçilebilen skill'ler: platform + kurumun yayınlanmış skill'leri."""
    suggested = _suggestions(request)
    return [_skill_out(k, suggested) for k in await svc.available(principal)]


@router.get("/catalog/skills/platform", response_model=list[PlatformSkillOut])
async def platform(request: Request, principal: Principal = Depends(current_principal),
                   svc: TenantSkills = Depends(get_skills_service)):
    """Platform deposu (salt okunur): gövdesiyle — Skill'ler ekranında okunur."""
    suggested = _suggestions(request)
    return [PlatformSkillOut(**_skill_out(k, suggested).model_dump(), body=k.instruction, scripts=list(k.scripts))
            for k in svc.platform()]


def _tenant_out(s: TenantSkill) -> TenantSkillOut:
    c = s.content
    return TenantSkillOut(slug=s.slug, title=c.title, description=c.description, kind=c.kind,  # type: ignore[arg-type]
                          category=c.category, body=c.body, files=dict(c.files), tool_scope=list(c.tool_scope),
                          published_version=s.published_version, has_unpublished_changes=s.has_unpublished_changes,
                          created_by=s.created_by, created_at=s.created_at, changed_by=s.changed_by,
                          changed_at=s.changed_at)


def _draft(body: SkillIn) -> SkillDraft:
    return SkillDraft(body.title, body.description, body.kind, body.category, body.body, dict(body.files),
                      tuple(body.tool_scope))


def _version_out(v: SkillVersion, active: int | None) -> SkillVersionOut:
    return SkillVersionOut(version=v.version, note=v.note, warnings=v.warnings, published_by=v.published_by,
                           published_at=v.published_at, active=v.version == active)


@router.get("/skills", response_model=list[TenantSkillOut])
async def list_skills(principal: Principal = Depends(current_principal),
                      svc: TenantSkills = Depends(get_skills_service)):
    return [_tenant_out(s) for s in await svc.list(principal)]


@router.post("/skills", response_model=TenantSkillOut, status_code=201)
async def create(body: SkillCreateIn, principal: Principal = Depends(current_principal),
                 svc: TenantSkills = Depends(get_skills_service)):
    return _tenant_out(await svc.create(principal, body.slug, _draft(body)))


@router.get("/skills/{slug}", response_model=TenantSkillOut)
async def get(slug: str, principal: Principal = Depends(current_principal),
              svc: TenantSkills = Depends(get_skills_service)):
    return _tenant_out(await svc.get(principal, slug))


@router.put("/skills/{slug}", response_model=TenantSkillOut)
async def update(slug: str, body: SkillIn, principal: Principal = Depends(current_principal),
                 svc: TenantSkills = Depends(get_skills_service)):
    """Taslağı kaydeder; asistanlar yayınlanana kadar eski sürümü kullanır."""
    return _tenant_out(await svc.update(principal, slug, _draft(body)))


@router.delete("/skills/{slug}", status_code=204)
async def delete(slug: str, principal: Principal = Depends(current_principal),
                 svc: TenantSkills = Depends(get_skills_service)):
    await svc.delete(principal, slug)
    return Response(status_code=204)


@router.get("/skills/{slug}/scan", response_model=list[ScanWarningOut])
async def scan(slug: str, principal: Principal = Depends(current_principal),
               svc: TenantSkills = Depends(get_skills_service)):
    """İstem enjeksiyonu işaretleri (uyarı, engel değil)."""
    return [ScanWarningOut(rule=w.rule, where=w.where, excerpt=w.excerpt)  # type: ignore[arg-type]
            for w in await svc.scan(principal, slug)]


@router.get("/skills/{slug}/usage", response_model=list[SkillUsageOut])
async def usage(slug: str, principal: Principal = Depends(current_principal),
                svc: TenantSkills = Depends(get_skills_service)):
    return [SkillUsageOut(assistant_id=u.assistant_id, name=u.name, in_draft=u.in_draft,
                          published_skill_version=u.published_skill_version) for u in await svc.usage(principal, slug)]


@router.post("/skills/{slug}/publish", response_model=TenantSkillOut)
async def publish(slug: str, body: PublishIn, principal: Principal = Depends(current_principal),
                  svc: TenantSkills = Depends(get_skills_service)):
    """Taslağı yeni sürüm olarak yayınla; asistanlar bu sürümü seçer. Yayındaki asistanlar yeniden yayınlanana
    kadar kendi kopyalarıyla çalışır."""
    return _tenant_out(await svc.publish(principal, slug, body.note))


@router.get("/skills/{slug}/versions", response_model=list[SkillVersionOut])
async def versions(slug: str, principal: Principal = Depends(current_principal),
                   svc: TenantSkills = Depends(get_skills_service)):
    skill, found = await svc.versions(principal, slug)
    return [_version_out(v, skill.published_version) for v in found]


@router.get("/skills/{slug}/versions/{version}", response_model=SkillVersionDetailOut)
async def version(slug: str, version: int, principal: Principal = Depends(current_principal),
                  svc: TenantSkills = Depends(get_skills_service)):
    v = await svc.version(principal, slug, version)
    c = v.content
    return SkillVersionDetailOut(**_version_out(v, None).model_dump(), title=c.title, description=c.description,
                                 kind=c.kind, category=c.category, body=c.body,  # type: ignore[arg-type]
                                 files=dict(c.files), tool_scope=list(c.tool_scope))


@router.post("/skills/{slug}/versions/{version}/restore", response_model=TenantSkillOut)
async def restore(slug: str, version: int, body: RestoreIn, principal: Principal = Depends(current_principal),
                  svc: TenantSkills = Depends(get_skills_service)):
    return _tenant_out(await svc.restore(principal, slug, version, body.note))
