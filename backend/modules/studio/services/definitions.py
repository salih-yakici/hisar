"""Asistan tanımı ve taslağı (docs/03 › Asistanlar): katalog, liste, oluşturma, güncelleme, erişim. Kaynak kademesi
(YT3): kullanan listeler ve sohbet eder, `görür` tanımı okur, `düzenler` taslağı değiştirir; oluşturma ve erişim
(kademe grupları) yalnızca `studio.assistants.manage`. Şablon kopyalanır: şablon sonradan değişse de asistan değişmez.
Yayın ve sürümler `publishing`, avatar ve gömme ayarı `appearance` (M4: `assistants_service` üçe bölündü)."""
from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level
from modules.inference.contract import ReasoningSpec, SamplingParam
from modules.platform.contract import normalize_groups
from modules.studio.contract import (
    Assistant,
    AssistantLevels,
    Definition,
    Skill,
    Template,
    TemplateUpdate,
    access_level,
    available_update,
    clean_collection_ids,
    require_level,
)
from modules.studio.domain.assistant import clean_description, clean_name, found, slug_base, unique_slug
from modules.studio.domain.template_rules import parse_template
from modules.studio.domain.template_update import apply_template
from modules.studio.ports import StudioScope, StudioUnit
from modules.studio.services.checks import check_auto_tools, check_delegates, check_guard, require_collections
from modules.studio.services.skills import available_skills

log = logging.getLogger("hisar.studio")


class AssistantDefinitionsService:
    def __init__(self, scope: StudioScope, catalog: dict[str, Template], skills: dict[str, Skill] | None = None,
                 assistant_models: Callable[[UUID], frozenset[str] | None] | None = None,
                 template_max_tools: int | None = None,
                 assistant_sampling: Callable[[UUID], Mapping[str, Sequence[SamplingParam]] | None] | None = None,
                 assistant_reasoning: Callable[[UUID], Mapping[str, ReasoningSpec | None] | None] | None = None
                 ) -> None:
        """`catalog`: yerleşik (dosya) şablonlar. `assistant_models`: kiracı → seçebileceği roller (inference
        `available_models`, H18). `assistant_sampling`: kiracı → rol → modelin örnekleme şeması (MAY); verilmezse
        yalnızca ad ve geçerli sınır denetlenir. `assistant_reasoning`: kiracı → rol → modelin düşünme yeteneği (RE);
        verilmezse yalnızca seviye adı denetlenir. `template_max_tools`: operatör şablonlarının doğrulandığı platform
        araç tavanı (dosya şablonlarıyla aynı); verilmezse kurumun sınırı."""
        self._scope, self._catalog, self._skills = scope, catalog, skills or {}
        self._roles: Callable[[UUID], frozenset[str] | None] = assistant_models or (lambda tenant_id: None)
        self._max_tools = template_max_tools
        self._sampling: Callable[[UUID], Mapping[str, Sequence[SamplingParam]] | None] = (
            assistant_sampling or (lambda tenant_id: None))
        self._reasoning: Callable[[UUID], Mapping[str, ReasoningSpec | None] | None] = (
            assistant_reasoning or (lambda tenant_id: None))

    async def catalog(self, actor: Principal) -> list[Template]:
        return list((await self.templates(actor)).values())

    async def templates(self, actor: Principal) -> dict[str, Template]:
        """Kurumun kataloğu (SK, ADR-080): yerleşik şablonlar + hedefi bu kurumu tutan, operatörün yayımladığı son
        sürümler. İkisi de aynı kurallardan geçer; geçmeyen ya da yerleşikle çakışan atlanır (log, içerik yok)."""
        async with self._scope(actor.tenant_id) as uow:
            return await self._templates(uow)

    async def _templates(self, uow: StudioUnit) -> dict[str, Template]:
        rows = await uow.catalog_templates.published()
        if not rows:
            return self._catalog
        max_tools = self._max_tools or (await uow.effective_limits())[Limit.TOOLS_PER_ASSISTANT]
        merged = dict(self._catalog)
        for document, version, published_at in rows:
            slug = str(document.get("slug", ""))
            if slug in merged:
                log.warning("catalog_template.skipped", extra={"template": slug, "reason": "slug_taken"})
                continue
            try:
                template = parse_template({**document, "version": version}, max_tools=max_tools,
                                          known_skills=frozenset(self._skills))
            except AppError as exc:
                log.warning("catalog_template.skipped", extra={"template": slug, "reason": exc.code})
                continue
            merged[slug] = dataclasses.replace(template, published_at=published_at)
        return merged

    async def list(self, actor: Principal) -> list[Assistant]:
        """Kullanabildikleri (YT3): `görür` ve üstü taslağı ve arşivdekini de görür (yapan taraf); yalnızca
        kullanan yayındaki, arşivde olmayanı (ADR-043, AY)."""
        async with self._scope(actor.tenant_id) as uow:
            found_ = await uow.assistants.list()
        return [a for a in found_ if _listed(actor, a)]

    async def get(self, actor: Principal, assistant_id: UUID) -> Assistant:
        """Kullanabildiği asistan (kullanır yeter; vitrin mi tanım mı portal şemasında `access`'e göre, K7).
        Kullanamadığı yok gibi görünür (404, varlığı sızmaz)."""
        async with self._scope(actor.tenant_id) as uow:
            return require_level(actor, await uow.assistants.get(assistant_id), Level.USE)

    async def set_access(self, actor: Principal, assistant_id: UUID, levels: AssistantLevels) -> Assistant:
        """Kademe grupları (AY; YT3 K1): kullanır boş = herkes; görür / düzenler / siler verilmezse değişmez.
        Yalnızca modül izni (kaynak üzerinden genişleme yok); her kademe `resource_groups_max`. Yayın gerektirmez,
        hemen geçerli; denetime değişen kademeler yazılır."""
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            cap = (await uow.effective_limits())[Limit.RESOURCE_GROUPS_MAX]
            current = require_level(actor, await uow.assistants.get(assistant_id), Level.USE)
            before = (current.allowed_groups, current.view_groups, current.edit_groups, current.delete_groups)
            after = tuple(normalize_groups(new, cap) if new is not None else old for new, old in
                          zip((levels.allowed, levels.view, levels.edit, levels.delete), before, strict=True))
            await uow.assistants.set_access(assistant_id, Grants(*after))
            detail: dict[str, Any] = {"by": actor.subject}
            for key, old, new in zip(("groups", "view_groups", "edit_groups", "delete_groups"), before, after,
                                     strict=True):
                if old != new:
                    detail[f"old_{key}"], detail[key] = list(old), list(new)
            await uow.audit.append("assistant.access_changed", resource=str(assistant_id), actor_type="user",
                                   detail=detail)
            return found(await uow.assistants.get(assistant_id))

    async def create(self, actor: Principal, template_slug: str | None, name: str, collection_ids: list[UUID],
                     description: str | None, user_id: UUID | None, definition: Definition | None = None) -> Assistant:
        """Hızlı oluşturma (şablon olduğu gibi) ya da adım adım form (özelleştirilmiş tanım). Şablonsuz
        (boş asistan) yalnızca tanımla."""
        actor.require(Perm.ASSISTANTS_MANAGE)
        if template_slug is None and definition is None:
            raise AppError("validation_error", 422, "Şablonsuz asistan için tanım (model, talimat) gerekli")
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            template = (await self._templates(uow)).get(template_slug) if template_slug is not None else None
            if template_slug is not None and template is None:
                raise AppError("template_not_found", 404, "Şablon bulunamadı")
            limits = await uow.effective_limits()
            if await uow.assistants.count() >= limits[Limit.ASSISTANTS_PER_TENANT]:
                raise AppError("assistant_limit_reached", 409,
                               f"Asistan sınırı ({limits[Limit.ASSISTANTS_PER_TENANT]}) dolu")
            await require_collections(uow, ids)
            if definition is None:
                assert template is not None                   # yukarıda denetlendi
                definition = template.definition
            definition = await self._validated(uow, actor, definition)
            await check_auto_tools(uow, definition)
            slug = unique_slug(slug_base(name), await uow.assistants.slugs_like(slug_base(name)))
            await check_delegates(uow, definition, slug)
            assistant_id = await uow.assistants.create(
                slug, name, description or (template.description if template else None),
                template.slug if template else None, template.version if template else None, definition, user_id)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.created", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "template": template.slug if template else None,
                                           "collections": len(ids), "guard_enabled": definition.guard_enabled})
            created = await uow.assistants.get(assistant_id)
        return found(created)

    async def update(self, actor: Principal, assistant_id: UUID, name: str, description: str | None,
                     definition: Definition, collection_ids: list[UUID]) -> Assistant:
        """Taslağı düzenle: `düzenler` kademesi ya da `studio.assistants.manage` (YT3)."""
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            current = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            definition = await self._validated(uow, actor, definition, current.definition)
            await check_auto_tools(uow, definition)
            await check_delegates(uow, definition, current.slug)
            await require_collections(uow, ids)
            await uow.assistants.update(assistant_id, name, description, definition)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.updated", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "prompt_changed":
                                           definition.system_prompt != current.definition.system_prompt,
                                           "tools": list(definition.tools), "collections": len(ids),
                                           "guard_enabled": definition.guard_enabled})     # KYR "Koruma kapalı"
            updated = await uow.assistants.get(assistant_id)
        return found(updated)

    # --- şablon güncellemesi (SK adım 5) -----------------------------------------------------------------------
    async def template_update(self, actor: Principal, assistant_id: UUID) -> TemplateUpdate:
        """Şablonun yeni sürümü (`görür`): bugünkü taslak ↔ uygulanınca olacak tanım. Yoksa 404."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.VIEW)
            return self._update_of(assistant, await self._templates(uow))

    async def apply_template_update(self, actor: Principal, assistant_id: UUID, version: int) -> Assistant:
        """Taslağa uygula (`düzenler`): yalnızca şablondan gelen alanlar değişir; yayın kurumun kuralıyla ayrı
        (ADR-043)."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            update = self._update_of(assistant, await self._templates(uow))
            if update.to_version != version:
                raise AppError("template_update_stale", 409, "Şablonun daha yeni sürümü var; farkı yeniden aç")
            definition = await self._validated(uow, actor, update.proposed, assistant.definition)
            await check_auto_tools(uow, definition)
            await check_delegates(uow, definition, assistant.slug)
            await uow.assistants.apply_template(assistant_id, version, definition)
            await uow.audit.append("assistant.template_applied", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "template": update.template_slug,
                                           "from": update.from_version, "to": version})
            return found(await uow.assistants.get(assistant_id))

    async def dismiss_template_update(self, actor: Principal, assistant_id: UUID, version: int) -> None:
        """"Şimdilik değil" (`düzenler`): o sürüm için bildirim kapanır; daha yeni sürümde yeniden çıkar."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            update = self._update_of(assistant, await self._templates(uow))
            if update.to_version != version:
                raise AppError("template_update_stale", 409, "Şablonun daha yeni sürümü var; farkı yeniden aç")
            await uow.assistants.dismiss_template(assistant_id, version)
            await uow.audit.append("assistant.template_update_dismissed", resource=str(assistant_id),
                                   actor_type="user",
                                   detail={"by": actor.subject, "template": update.template_slug, "version": version})

    def _update_of(self, assistant: Assistant, templates: dict[str, Template]) -> TemplateUpdate:
        template = templates.get(assistant.template_slug or "")
        version = available_update(assistant, template)
        if template is None or version is None:
            raise AppError("template_update_none", 404, "Şablonun yeni sürümü yok")
        return TemplateUpdate(template.slug, template.name, assistant.template_version, version, assistant.definition,
                              apply_template(assistant.definition, template.definition, frozenset(self._skills)))

    async def _validated(self, uow: StudioUnit, actor: Principal, definition: Definition,
                         previous: Definition | None = None) -> Definition:
        await check_guard(uow, actor.tenant_id, definition, previous)
        limits = await uow.effective_limits()
        return definition.validated(limits[Limit.TOOLS_PER_ASSISTANT],
                                    frozenset(await available_skills(uow, self._skills)),
                                    await uow.mcp.approved_slugs(),
                                    limits[Limit.MCP_PER_ASSISTANT], self._roles(actor.tenant_id),
                                    max_prompt=limits[Limit.ASSISTANT_PROMPT_MAX_CHARS],
                                    max_skills=limits[Limit.SKILLS_PER_ASSISTANT],
                                    sampling_params=self._sampling(actor.tenant_id),
                                    max_workflow=limits[Limit.PLAN_STEPS_PER_RUN],
                                    reasoning=self._reasoning(actor.tenant_id))


def _listed(actor: Principal, a: Assistant) -> bool:
    found_level = access_level(actor, a)
    if found_level is None:
        return False
    return found_level >= Level.VIEW or (a.published_version is not None and a.archived_at is None)
