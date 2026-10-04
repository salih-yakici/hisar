from __future__ import annotations

from uuid import UUID

from hisar_core.assistants import Definition, Skill, Template
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from portal_api.domain.assistant import (Assistant, clean_collection_ids, clean_description, clean_name,
                                         slug_base)
from portal_api.ports import TenantScope


class AssistantsService:
    """Katalog ve kiracının asistanları (docs/03 › Asistanlar). Herkes listeler ve sohbet eder;
    oluşturma, düzenleme, silme owner/admin. Şablon kopyalanır: şablon sonradan değişse de asistan değişmez."""

    def __init__(self, scope: TenantScope, catalog: dict[str, Template], skills: dict[str, Skill] | None = None) -> None:
        self._scope, self._catalog, self._skills = scope, catalog, skills or {}

    def catalog(self) -> list[Template]:
        return list(self._catalog.values())

    def skills(self) -> list[Skill]:
        return list(self._skills.values())

    @property
    def templates(self) -> dict[str, Template]:
        return self._catalog

    async def list(self, actor: Principal) -> list[Assistant]:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.assistants.list()

    async def get(self, actor: Principal, assistant_id: UUID) -> Assistant:
        async with self._scope(actor.tenant_id) as uow:
            return _found(await uow.assistants.get(assistant_id))

    async def create(self, actor: Principal, template_slug: str, name: str, collection_ids: list[UUID],
                     description: str | None, user_id: UUID | None, definition: Definition | None = None) -> Assistant:
        """Hızlı oluşturma (şablon olduğu gibi) ya da adım adım form (özelleştirilmiş tanım)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        template = self._catalog.get(template_slug)
        if template is None:
            raise AppError("template_not_found", 404, "Şablon bulunamadı")
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            if await uow.assistants.count() >= limits[Limit.ASSISTANTS_PER_TENANT]:
                raise AppError("assistant_limit_reached", 409,
                               f"Asistan sınırı ({limits[Limit.ASSISTANTS_PER_TENANT]}) dolu")
            await _require_collections(uow, ids)
            definition = (definition or template.definition).validated(limits[Limit.TOOLS_PER_ASSISTANT],
                                                                      frozenset(self._skills), await _approved_mcp(uow))
            slug = _unique_slug(slug_base(name), await uow.assistants.slugs_like(slug_base(name)))
            assistant_id = await uow.assistants.create(slug, name, description or template.description,
                                                       template.slug, template.version, definition, user_id)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.created", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "template": template.slug, "collections": len(ids)})
            created = await uow.assistants.get(assistant_id)
        return _found(created)

    async def update(self, actor: Principal, assistant_id: UUID, name: str, description: str | None,
                     definition: Definition, collection_ids: list[UUID]) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            current = _found(await uow.assistants.get(assistant_id))
            definition = definition.validated((await uow.effective_limits())[Limit.TOOLS_PER_ASSISTANT],
                                              frozenset(self._skills), await _approved_mcp(uow))
            await _require_collections(uow, ids)
            await uow.assistants.update(assistant_id, name, description, definition)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.updated", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "prompt_changed":
                                           definition.system_prompt != current.definition.system_prompt,
                                           "tools": list(definition.tools), "collections": len(ids)})
            updated = await uow.assistants.get(assistant_id)
        return _found(updated)

    async def delete(self, actor: Principal, assistant_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            current = _found(await uow.assistants.get(assistant_id))
            await uow.assistants.delete(assistant_id)
            await uow.audit.append("assistant.deleted", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": current.slug})


def _found(assistant: Assistant | None) -> Assistant:
    if assistant is None:
        raise AppError("not_found", 404, "Asistan bulunamadı")
    return assistant


async def _require_collections(uow, ids: tuple[UUID, ...]) -> None:
    """Bağlanacak koleksiyonlar bu kiracıda olmalı (FK de engeller; burada anlamlı hata için)."""
    for cid in ids:
        if await uow.collections.get(cid) is None:
            raise AppError("collection_not_found", 404, "Bağlanacak koleksiyon bulunamadı")


def _unique_slug(base: str, taken: set[str]) -> str:
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


async def _approved_mcp(uow) -> frozenset[str]:
    """Asistana yalnızca onaylı MCP bağlantıları verilebilir (ADR-021)."""
    return frozenset(c.slug for c in await uow.mcp.list() if c.status == "approved")
