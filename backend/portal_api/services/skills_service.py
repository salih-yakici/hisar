"""Skill deposu (ADR-045): platform skill'leri (katalog, salt okunur) + kurumun portalda yazdığı skill'ler.

Kurum skill'i taslakta yazılır; owner/admin sürüm notuyla yayınlar. Asistanlar yalnızca yayınlanmış sürümü
seçebilir ve çalıştırır. Yayın penceresi istem enjeksiyonu işaretlerini uyarı olarak gösterir (engel değil).
Denetim kaydına içerik yazılmaz (yalnızca kısa ad, sürüm, uyarı sayısı).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.skills import NAME_PATTERN, Skill
from portal_api.domain.publish import clean_note
from portal_api.domain.skill import (
    ScanWarning,
    SkillContent,
    SkillLimits,
    SkillUsage,
    SkillVersion,
    TenantSkill,
    clean_content,
    scan,
)
from portal_api.ports import TenantScope


async def available_skills(uow: Any, platform: dict[str, Skill]) -> dict[str, Skill]:
    """Asistanın seçebileceği skill'ler: platform + kurumun yayınlanmış skill'leri (etkin sürüm)."""
    published = await uow.skills.published()
    tenant = {slug: content.as_skill(slug, version) for slug, (version, content) in published.items()}
    return {**platform, **tenant}


@dataclass(frozen=True)
class SkillDraft:
    title: str
    description: str
    kind: str
    category: str
    body: str
    files: dict[str, str]


class SkillsService:
    def __init__(self, scope: TenantScope, platform: dict[str, Skill]) -> None:
        self._scope, self._platform = scope, platform

    def platform(self) -> list[Skill]:
        return list(self._platform.values())

    async def available(self, actor: Principal) -> list[Skill]:
        """Asistan formunun listesi (herkes): platform + kurumun yayınlanmış skill'leri."""
        async with self._scope(actor.tenant_id) as uow:
            return list((await available_skills(uow, self._platform)).values())

    async def list(self, actor: Principal) -> list[TenantSkill]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.skills.list()

    async def get(self, actor: Principal, slug: str) -> TenantSkill:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return _found(await uow.skills.get(slug))

    async def create(self, actor: Principal, slug: str, draft: SkillDraft) -> TenantSkill:
        actor.require_role(Role.OWNER, Role.ADMIN)
        slug = (slug or "").strip()
        if not NAME_PATTERN.match(slug):
            raise AppError("validation_error", 422, "Kısa ad küçük harf, rakam ve tireden oluşmalı (en çok 64)")
        if slug in self._platform:
            raise AppError("skill_slug_taken", 409, "Bu kısa ad bir platform skill'inde kullanılıyor")
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            content = _content(draft, limits, slug)
            if await uow.skills.count() >= limits[Limit.SKILLS_PER_TENANT]:
                raise AppError("skill_limit_reached", 409, f"Skill sınırı ({limits[Limit.SKILLS_PER_TENANT]}) dolu")
            await uow.skills.create(slug, content, actor.subject)
            await uow.audit.append("skill.created", resource=slug, actor_type="user",
                                   detail={"by": actor.subject, "kind": content.kind})
            return _found(await uow.skills.get(slug))

    async def update(self, actor: Principal, slug: str, draft: SkillDraft) -> TenantSkill:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            current = _found(await uow.skills.get(slug))
            content = _content(draft, await uow.effective_limits(), slug)
            if current.published_version is not None and content.kind != current.content.kind:
                # Tür sonradan değişirse yayındaki asistanlarda skill'in yeri (talimat / dizin) sessizce kayar
                raise AppError("validation_error", 422, "Yayınlanmış skill'in türü değiştirilemez")
            await uow.skills.update(slug, content, actor.subject)
            await uow.audit.append("skill.updated", resource=slug, actor_type="user", detail={"by": actor.subject})
            return _found(await uow.skills.get(slug))

    async def delete(self, actor: Principal, slug: str) -> None:
        """Yayındaki asistan sürümleri skill'in kopyasını taşır: silmek onları bozmaz; taslaklarda seçim düşer
        (asistan formu uyarır)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.skills.get(slug))
            await uow.skills.delete(slug)
            await uow.audit.append("skill.deleted", resource=slug, actor_type="user", detail={"by": actor.subject})

    # --- yaşam döngüsü --------------------------------------------------------------------------------------
    async def scan(self, actor: Principal, slug: str) -> list[ScanWarning]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return scan(_found(await uow.skills.get(slug)).content)

    async def publish(self, actor: Principal, slug: str, note: str | None) -> TenantSkill:
        actor.require_role(Role.OWNER, Role.ADMIN)
        note = clean_note(note)
        async with self._scope(actor.tenant_id) as uow:
            skill = _found(await uow.skills.get(slug))
            if not skill.has_unpublished_changes:
                raise AppError("nothing_to_publish", 409, "Taslak yayındaki sürümle aynı; yayınlanacak değişiklik yok")
            warnings = len(scan(skill.content))
            version = await uow.skills.add_version(slug, skill.content, note, warnings, actor.subject)
            await uow.audit.append("skill.published", resource=slug, actor_type="user",
                                   detail={"by": actor.subject, "version": version, "warnings": warnings})
            return _found(await uow.skills.get(slug))

    async def versions(self, actor: Principal, slug: str) -> tuple[TenantSkill, list[SkillVersion]]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            skill = _found(await uow.skills.get(slug))
            return skill, await uow.skills.versions(slug)

    async def version(self, actor: Principal, slug: str, version: int) -> SkillVersion:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.skills.get(slug))
            found = await uow.skills.version(slug, version)
        if found is None:
            raise AppError("not_found", 404, "Sürüm bulunamadı")
        return found

    async def restore(self, actor: Principal, slug: str, version: int, note: str | None) -> TenantSkill:
        """Eski sürüm yeni sürüm olarak yayınlanır, taslak ona eşitlenir (asistan geri dönüşüyle aynı)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.skills.get(slug))
            old = await uow.skills.version(slug, version)
            if old is None:
                raise AppError("not_found", 404, "Sürüm bulunamadı")
            await uow.skills.update(slug, old.content, actor.subject)
            note = clean_note(note or f"v{version} sürümüne geri dönüldü")
            new = await uow.skills.add_version(slug, old.content, note, old.warnings, actor.subject)
            await uow.audit.append("skill.restored", resource=slug, actor_type="user",
                                   detail={"by": actor.subject, "from": version, "version": new})
            return _found(await uow.skills.get(slug))

    async def usage(self, actor: Principal, slug: str) -> list[SkillUsage]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.skills.get(slug))
            return await uow.skills.usage(slug)


def _content(draft: SkillDraft, limits: Any, slug: str) -> SkillContent:
    return clean_content(draft.title, draft.description, draft.kind, draft.category, draft.body, draft.files,
                         SkillLimits(limits[Limit.SKILL_BODY_MAX_CHARS], limits[Limit.SKILL_FILES_MAX],
                                     limits[Limit.SKILL_TOTAL_MAX_BYTES]), slug)


def _found(skill: TenantSkill | None) -> TenantSkill:
    if skill is None:
        raise AppError("skill_not_found", 404, "Skill bulunamadı")
    return skill
