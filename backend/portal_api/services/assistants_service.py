from __future__ import annotations

import asyncio
from collections.abc import Callable
from uuid import UUID

from hisar_core.assistants import Definition, Skill, Template
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from portal_api.domain.assistant import Assistant, clean_collection_ids, clean_description, clean_name, slug_base
from portal_api.domain.avatar import MAX_UPLOAD_BYTES, UPLOAD, clean_preset
from portal_api.ports import TenantScope


class AssistantsService:
    """Katalog ve kiracının asistanları (docs/03 › Asistanlar). Herkes listeler ve sohbet eder;
    oluşturma, düzenleme, silme owner/admin. Şablon kopyalanır: şablon sonradan değişse de asistan değişmez."""

    def __init__(self, scope: TenantScope, catalog: dict[str, Template],
                 skills: dict[str, Skill] | None = None,
                 normalize_avatar: Callable[[bytes], tuple[bytes, str]] | None = None) -> None:
        """`normalize_avatar`: yüklenen görseli doğrulayıp 256×256 WebP'ye çeviren işlev (ADR-039, Pillow)."""
        self._scope, self._catalog, self._skills = scope, catalog, skills or {}
        self._normalize = normalize_avatar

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
            await _require_collections(uow, ids)
            if definition is None:
                assert template is not None                   # yukarıda denetlendi
                definition = template.definition
            definition = definition.validated(limits[Limit.TOOLS_PER_ASSISTANT],
                                                                      frozenset(self._skills), await _approved_mcp(uow))
            slug = _unique_slug(slug_base(name), await uow.assistants.slugs_like(slug_base(name)))
            assistant_id = await uow.assistants.create(
                slug, name, description or (template.description if template else None),
                template.slug if template else None, template.version if template else None, definition, user_id)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.created", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "template": template.slug if template else None,
                                           "collections": len(ids)})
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

    # --- avatar (ADR-039) -------------------------------------------------------------------------------
    async def set_avatar_preset(self, actor: Principal, assistant_id: UUID, preset: str) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        value = clean_preset(preset)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            await uow.assistants.set_avatar(assistant_id, value)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "preset"})
            return _found(await uow.assistants.get(assistant_id))

    async def upload_avatar(self, actor: Principal, assistant_id: UUID, data: bytes) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        if len(data) > MAX_UPLOAD_BYTES:
            raise AppError("avatar_too_large", 413, "Görsel en fazla 1 MB olabilir")
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
        if self._normalize is None:
            raise AppError("avatar_invalid", 422, "Görsel yükleme bu kurulumda kapalı")
        image, sha = await asyncio.to_thread(self._normalize, data)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            await uow.assistants.save_avatar_image(assistant_id, image, sha)
            await uow.assistants.set_avatar(assistant_id, UPLOAD)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "upload", "bytes": len(image)})
            return _found(await uow.assistants.get(assistant_id))

    async def reset_avatar(self, actor: Principal, assistant_id: UUID) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            await uow.assistants.set_avatar(assistant_id, None)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "default"})
            return _found(await uow.assistants.get(assistant_id))

    async def avatar_image(self, actor: Principal, assistant_id: UUID) -> tuple[bytes, str]:
        """Kurumun herkesi görür (asistanla sohbet eden herkes avatarı görür)."""
        async with self._scope(actor.tenant_id) as uow:
            found = await uow.assistants.avatar_image(assistant_id)
        if found is None:
            raise AppError("not_found", 404, "Avatar yok")
        return found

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
