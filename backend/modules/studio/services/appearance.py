"""Asistanın görünümü: avatar (ADR-039) ve gömme ayarı (ADR-020, ADR-046, ADR-047). `düzenler` kademesi (ya da
`studio.assistants.manage`) değiştirir; avatarı asistanı kullanabilen görür (YT3). Gömme oturumu ve penceresi
portalda (müşteri arka ucu, belirteç)."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.resource_access import Level
from modules.studio.contract import Assistant, EmbedSettings, clean_settings, require_level, write_connections
from modules.studio.contract.avatar import MAX_UPLOAD_BYTES, UPLOAD, clean_preset
from modules.studio.domain.assistant import found
from modules.studio.ports import StudioScope


class AssistantAppearanceService:
    def __init__(self, scope: StudioScope,
                 normalize_avatar: Callable[[bytes], tuple[bytes, str]] | None = None) -> None:
        """`normalize_avatar`: yüklenen görseli doğrulayıp 256×256 WebP'ye çeviren işlev (ADR-039, Pillow)."""
        self._scope, self._normalize = scope, normalize_avatar

    # --- avatar (ADR-039) -------------------------------------------------------------------------------
    async def set_avatar_preset(self, actor: Principal, assistant_id: UUID, preset: str) -> Assistant:
        value = clean_preset(preset)
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            await uow.assistants.set_avatar(assistant_id, value)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "preset"})
            return found(await uow.assistants.get(assistant_id))

    async def upload_avatar(self, actor: Principal, assistant_id: UUID, data: bytes) -> Assistant:
        if len(data) > MAX_UPLOAD_BYTES:
            raise AppError("avatar_too_large", 413, "Görsel en fazla 1 MB olabilir")
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
        if self._normalize is None:
            raise AppError("avatar_invalid", 422, "Görsel yükleme bu kurulumda kapalı")
        image, sha = await asyncio.to_thread(self._normalize, data)
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            await uow.assistants.save_avatar_image(assistant_id, image, sha)
            await uow.assistants.set_avatar(assistant_id, UPLOAD)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "upload", "bytes": len(image)})
            return found(await uow.assistants.get(assistant_id))

    async def reset_avatar(self, actor: Principal, assistant_id: UUID) -> Assistant:
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            await uow.assistants.set_avatar(assistant_id, None)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "default"})
            return found(await uow.assistants.get(assistant_id))

    async def avatar_image(self, actor: Principal, assistant_id: UUID) -> tuple[bytes, str]:
        """Asistanı kullanabilen görür (vitrinin parçası); kullanamayana asistan yok (404)."""
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.USE)
            image = await uow.assistants.avatar_image(assistant_id)
        if image is None:
            raise AppError("not_found", 404, "Avatar yok")
        return image

    # --- gömme ayarı (ADR-020) ----------------------------------------------------------------------------
    async def embed_settings(self, actor: Principal, assistant_id: UUID) -> EmbedSettings:
        """Gömme ayarı okunur `görür`'le, değişir `düzenler`'le (YT3)."""
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.VIEW)
            return await uow.embeds.get(assistant_id)

    async def save_embed_settings(self, actor: Principal, assistant_id: UUID, *, enabled: bool,
                                  origins: list[str], write_enabled: bool = False,
                                  environment: str = "production") -> EmbedSettings:
        settings = clean_settings(enabled=enabled, origins=origins, write_enabled=write_enabled,
                                  environment=environment)
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            if settings.enabled and assistant.published_version is None:
                raise AppError("assistant_not_published", 409, "Gömmek için önce asistanı yayınla")
            if settings.enabled and settings.environment == "test" and assistant.test_version is None:
                raise AppError("environment_empty", 409, "Test ortamında sürüm yok; önce teste yayınla")
            if settings.write_enabled and not write_connections(assistant.definition):
                # Pencerede yazma yalnızca asistanda onaylı yazma açıksa (ADR-046); kurumun bilinçli kararı
                raise AppError("validation_error", 422, "Pencerede yazma için asistanda onaylı yazma açık olmalı")
            await uow.embeds.save(assistant_id, settings)
            await uow.audit.append("assistant.embed_updated", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "enabled": settings.enabled,
                                           "origins": list(settings.origins), "write": settings.write_enabled,
                                           "environment": settings.environment})
        return settings
