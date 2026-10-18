"""Asistan tanımı ve taslağı (docs/03 › Asistanlar): katalog, liste, oluşturma, güncelleme, silme. Herkes listeler ve
sohbet eder; oluşturma, düzenleme, silme owner/admin. Şablon kopyalanır: şablon sonradan değişse de asistan değişmez.
Yayın ve sürümler `publishing`, avatar ve gömme ayarı `appearance` (M4: `assistants_service` üçe bölündü)."""
from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from modules.platform.contract import normalize_groups
from modules.studio.contract import (
    Assistant,
    AssistantDeleted,
    Definition,
    Skill,
    Template,
    can_use,
    clean_collection_ids,
)
from modules.studio.domain.assistant import clean_description, clean_name, found, slug_base, unique_slug
from modules.studio.ports import StudioScope
from modules.studio.services.checks import approved_mcp, check_auto_tools, check_delegates, require_collections
from modules.studio.services.skills import available_skills


class AssistantDefinitionsService:
    def __init__(self, scope: StudioScope, catalog: dict[str, Template], skills: dict[str, Skill] | None = None,
                 assistant_models: Callable[[UUID], frozenset[str] | None] | None = None) -> None:
        """`assistant_models`: kiracı → seçebileceği roller (inference `available_models`, H18)."""
        self._scope, self._catalog, self._skills = scope, catalog, skills or {}
        self._roles = assistant_models or (lambda tenant_id: None)

    def catalog(self) -> list[Template]:
        return list(self._catalog.values())

    @property
    def templates(self) -> dict[str, Template]:
        return self._catalog

    async def list(self, actor: Principal) -> list[Assistant]:
        async with self._scope(actor.tenant_id) as uow:
            found_ = await uow.assistants.list()
        if actor.role in (Role.OWNER, Role.ADMIN):
            return found_
        # Üye yalnızca yayındakini (ADR-043) ve erişebildiğini (AY) görür
        return [a for a in found_ if a.published_version is not None and can_use(False, actor.groups, a.allowed_groups)]

    async def get(self, actor: Principal, assistant_id: UUID) -> Assistant:
        async with self._scope(actor.tenant_id) as uow:
            assistant = found(await uow.assistants.get(assistant_id))
        # Erişemediği asistan üyeye yok gibi görünür (AY; koleksiyon kuralı, varlığı sızmaz)
        return found(assistant if can_use(_manager(actor), actor.groups, assistant.allowed_groups) else None)

    async def set_access(self, actor: Principal, assistant_id: UUID, groups: list[str]) -> Assistant:
        """Kimler kullanabilir (AY): boş = herkes. Yayın gerektirmez, hemen geçerli; denetime yazılır."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        cleaned = normalize_groups(groups)
        async with self._scope(actor.tenant_id) as uow:
            before = found(await uow.assistants.get(assistant_id)).allowed_groups
            await uow.assistants.set_access(assistant_id, cleaned)
            await uow.audit.append("assistant.access_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "before": list(before), "after": list(cleaned)})
            return found(await uow.assistants.get(assistant_id))

    async def create(self, actor: Principal, template_slug: str | None, name: str, collection_ids: list[UUID],
                     description: str | None, user_id: UUID | None, definition: Definition | None = None) -> Assistant:
        """Hızlı oluşturma (şablon olduğu gibi) ya da adım adım form (özelleştirilmiş tanım). Şablonsuz
        (boş asistan) yalnızca tanımla."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        template = self._catalog.get(template_slug) if template_slug is not None else None
        if template_slug is not None and template is None:
            raise AppError("template_not_found", 404, "Şablon bulunamadı")
        if template is None and definition is None:
            raise AppError("validation_error", 422, "Şablonsuz asistan için tanım (model, talimat) gerekli")
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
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
                                           "collections": len(ids)})
            created = await uow.assistants.get(assistant_id)
        return found(created)

    async def update(self, actor: Principal, assistant_id: UUID, name: str, description: str | None,
                     definition: Definition, collection_ids: list[UUID]) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            current = found(await uow.assistants.get(assistant_id))
            definition = await self._validated(uow, actor, definition)
            await check_auto_tools(uow, definition)
            await check_delegates(uow, definition, current.slug)
            await require_collections(uow, ids)
            await uow.assistants.update(assistant_id, name, description, definition)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.updated", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "prompt_changed":
                                           definition.system_prompt != current.definition.system_prompt,
                                           "tools": list(definition.tools), "collections": len(ids)})
            updated = await uow.assistants.get(assistant_id)
        return found(updated)

    async def delete(self, actor: Principal, assistant_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            current = found(await uow.assistants.get(assistant_id))
            await uow.assistants.delete(assistant_id)
            # Konuşmalar ve geri bildirimler (conversations) olayla, aynı transaction'da (FK yerine, HS)
            await uow.events.publish(AssistantDeleted(actor.tenant_id, assistant_id))
            await uow.audit.append("assistant.deleted", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": current.slug})

    async def _validated(self, uow, actor: Principal, definition: Definition) -> Definition:
        limits = await uow.effective_limits()
        return definition.validated(limits[Limit.TOOLS_PER_ASSISTANT],
                                    frozenset(await available_skills(uow, self._skills)), await approved_mcp(uow),
                                    limits[Limit.MCP_PER_ASSISTANT], self._roles(actor.tenant_id),
                                    max_prompt=limits[Limit.ASSISTANT_PROMPT_MAX_CHARS])


def _manager(actor: Principal) -> bool:
    return actor.role in (Role.OWNER, Role.ADMIN)
