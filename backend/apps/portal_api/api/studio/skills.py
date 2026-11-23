"""Skill deposu (ADR-045, docs/03 › Skill'ler): asistan formunun listesi, platform skill'leri, kurum skill'leri."""
from dataclasses import asdict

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
from modules.studio.contract import Skill, SkillContent, SkillDraft, SkillVersion, TenantSkill, TenantSkills

router = APIRouter(tags=["skills"])


def _suggestions(request: Request) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for card in request.app.state.mcp_catalog.values():
        for slug in card.skills:
            out.setdefault(slug, []).append(card.slug)
    return out


def _skill_changes(k: Skill, suggested: dict[str, list[str]]) -> dict[str, object]:
    """Skill'in görünümden biçimi değişen alanları (aynı adlılar `from_attributes` ile)."""
    return {"files": [p for p, _ in k.files], "suggested_for": suggested.get(k.slug, [])}


def _skill_out(k: Skill, suggested: dict[str, list[str]]) -> SkillOut:
    return SkillOut.of(k, **_skill_changes(k, suggested))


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
    return [PlatformSkillOut.of(k, **_skill_changes(k, suggested), body=k.instruction) for k in svc.platform()]


def _content(c: SkillContent) -> dict[str, object]:
    """Sürümlenen içeriğin alanları (ayrı nesnede): aynı adlarla, dosyalar sözlük olarak."""
    return {**asdict(c), "files": dict(c.files)}


def _tenant_out(s: TenantSkill) -> TenantSkillOut:
    return TenantSkillOut.of(s, **_content(s.content))


def _draft(body: SkillIn) -> SkillDraft:
    return SkillDraft(body.title, body.description, body.kind, body.category, body.body, dict(body.files),
                      tuple(body.tool_scope))


def _version_out(v: SkillVersion, active: int | None) -> SkillVersionOut:
    return SkillVersionOut.of(v, active=v.version == active)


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
    return [ScanWarningOut.model_validate(w) for w in await svc.scan(principal, slug)]


@router.get("/skills/{slug}/usage", response_model=list[SkillUsageOut])
async def usage(slug: str, principal: Principal = Depends(current_principal),
                svc: TenantSkills = Depends(get_skills_service)):
    return [SkillUsageOut.model_validate(u) for u in await svc.usage(principal, slug)]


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
    return SkillVersionDetailOut.of(v, active=False, **_content(v.content))


@router.post("/skills/{slug}/versions/{version}/restore", response_model=TenantSkillOut)
async def restore(slug: str, version: int, body: RestoreIn, principal: Principal = Depends(current_principal),
                  svc: TenantSkills = Depends(get_skills_service)):
    return _tenant_out(await svc.restore(principal, slug, version, body.note))
