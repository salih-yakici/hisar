"""Kurum sesleri (SES S4a, ADR-088 eki): taslak → rıza bağlantısı → (ses sahibi rıza verir, örnek kaydeder) →
ikinci yönetici onayı → kullanımda; askıya alma, geri çekme. Yazma yetkisi bileşimde (owner/admin); dört göz burada:
onaylayan isteyenden farklı olmalı."""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits, normalize_groups
from modules.voice.contract import ConsentLink, Synthesis, VoiceDraft, VoiceProfile
from modules.voice.domain.library import ACTIONS, CONSENT_VERSION, clean_draft, make_token, new_phrase, require
from modules.voice.ports import AudioObjects, SynthesisLog, VoiceStore
from modules.voice.services.speakers import SpeakerSync


class VoiceLibraryService:
    def __init__(self, store: VoiceStore, objects: AudioObjects, speakers: SpeakerSync, limits: TenantLimits,
                 syntheses: SynthesisLog | None = None,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._store, self._objects, self._speakers, self._limits, self._clock = store, objects, speakers, limits, clock
        self._syntheses = syntheses

    async def list(self, tenant_id: UUID) -> list[VoiceProfile]:
        return await self._store.list(tenant_id)

    async def get(self, tenant_id: UUID, voice_id: UUID) -> VoiceProfile:
        return (await self._record(tenant_id, voice_id)).profile

    async def usage(self, tenant_id: UUID, voice_id: UUID, limit: int) -> list[Synthesis]:
        await self._record(tenant_id, voice_id)                 # yoksa not_found
        if self._syntheses is None:
            return []
        return await self._syntheses.for_voice(tenant_id, voice_id, max(1, min(limit, 200)))

    async def create(self, tenant_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile:
        draft = clean_draft(draft)
        ceiling = await self._limits.get(tenant_id, Limit.VOICE_PROFILES_PER_TENANT)
        if await self._store.count_active(tenant_id) >= ceiling:
            raise AppError("voice_limit_reached", 409, f"Kurum en çok {ceiling} ses tutar; kullanılmayanı geri çek")
        return await self._store.create(tenant_id, draft, actor)

    async def update(self, tenant_id: UUID, voice_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile:
        require((await self._record(tenant_id, voice_id)).profile.status, "update")
        return await self._store.update(tenant_id, voice_id, clean_draft(draft), actor)

    async def invite(self, tenant_id: UUID, voice_id: UUID, actor: str) -> ConsentLink:
        require((await self._record(tenant_id, voice_id)).profile.status, "invite")
        hours = await self._limits.get(tenant_id, Limit.VOICE_CONSENT_LINK_HOURS)
        consent_id = uuid4()
        token, secret_hash = make_token(tenant_id, consent_id)
        expires = self._clock() + timedelta(hours=hours)
        await self._store.open_consent(tenant_id, voice_id, consent_id, secret_hash, new_phrase(), CONSENT_VERSION,
                                       expires, actor)
        return ConsentLink(token, expires)

    async def approve(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile:
        profile = (await self._record(tenant_id, voice_id)).profile
        require(profile.status, "approve")
        if profile.requested_by == actor:
            raise AppError("four_eyes_required", 409, "Sesi oluşturan onaylayamaz; başka bir yönetici onaylamalı")
        return await self._move(tenant_id, voice_id, "approve", "approved", actor)

    async def suspend(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile:
        return await self._move(tenant_id, voice_id, "suspend", "suspended", actor)

    async def resume(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile:
        return await self._move(tenant_id, voice_id, "resume", "approved", actor)

    async def revoke(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile:
        record = await self._record(tenant_id, voice_id)
        require(record.profile.status, "revoke")
        keys = await self._store.media_keys(tenant_id, voice_id)
        profile = await self._move(tenant_id, voice_id, "revoke", "revoked", actor)   # kapı: bundan sonra kullanılmaz
        await self._objects.delete(keys)
        await self._speakers.forget(record.engine_voice)
        return profile

    async def delete(self, tenant_id: UUID, voice_id: UUID, actor: str) -> None:
        require((await self._record(tenant_id, voice_id)).profile.status, "delete")
        keys = await self._store.media_keys(tenant_id, voice_id)
        await self._store.delete(tenant_id, voice_id, ACTIONS["delete"], actor)
        await self._objects.delete(keys)

    async def set_access(self, tenant_id: UUID, voice_id: UUID, groups: list[str], actor: str) -> VoiceProfile:
        clean = normalize_groups(groups, await self._limits.get(tenant_id, Limit.RESOURCE_GROUPS_MAX))
        await self._record(tenant_id, voice_id)                 # yoksa not_found
        return await self._store.set_access(tenant_id, voice_id, clean, actor)

    async def _move(self, tenant_id: UUID, voice_id: UUID, action: str, status: str, actor: str) -> VoiceProfile:
        return await self._store.transition(tenant_id, voice_id, ACTIONS[action], status, actor, f"voice.{status}")

    async def _record(self, tenant_id: UUID, voice_id: UUID):
        record = await self._store.record(tenant_id, voice_id)
        if record is None:
            raise AppError("not_found", 404, "Ses bulunamadı")
        return record
