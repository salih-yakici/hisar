"""Ses tasarlama (SES, TL 2026-11-09): model rastgele yapay sesler üretir, kullanıcı dinleyip birini seçer, ad ve tını
verir; ses kurum sesi olur ve dört göz onayı bekler (rıza adımı yok — ses kimsenin değil). İsteğe bağlı tarif deneysel
(TL 2026-11-09): modele `instructions` olarak gider; VoxCPM2 vLLM-Omni üzerinden tarifi şu an uygulamıyor (sunucu
denemesi), sonuç dinlenerek seçilir.

Aday kurumun anahtarıyla üretilir (seslendirme yolu: filigran ve kayıt aynen, kanal preview), 1 saat geçerli;
seçilen adayın kaydı sesin örneği olur, seçilmeyenler saklama işiyle silinir."""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.platform.contract import ApiKeyIdentity, TenantDirectory, TenantLimits
from modules.voice.contract import (
    DEFAULT_VOICE,
    VOICE_GENDERS,
    DesignCandidate,
    Speech,
    SpeechRequest,
    VoiceDraft,
    VoiceGender,
    VoiceProfile,
)
from modules.voice.domain.library import clean_draft, engine_name, wav_seconds
from modules.voice.ports import AudioObjects, DesignCandidates, VoiceStore

log = logging.getLogger("hisar.voice")
CANDIDATE_TTL = timedelta(hours=1)
CANDIDATES_MAX = 5
PROMPT_MAX = 300                       # deneysel ses tarifi (modele `instructions`)
DESIGNED_OWNER = "Yapay ses"           # ses sahibi alanı (kişi yok)
SAMPLE_TEXT = ("Merhaba, size nasıl yardımcı olabilirim? Talebinizi dinliyorum; gerekirse sizi hemen ilgili ekibe "
               "aktarabilirim. Bugün hava çok güzel, toplantımız saat üçte başlayacak.")
_GONE = "Aday bulunamadı ya da süresi doldu; yeni aday üret"


class DesignService:
    def __init__(self, speech: Speech, objects: AudioObjects, candidates: DesignCandidates, store: VoiceStore,
                 limits: TenantLimits, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._speech, self._objects, self._candidates = speech, objects, candidates
        self._store, self._limits, self._clock = store, limits, clock

    async def candidates(self, caller: ApiKeyIdentity, actor: str, count: int,
                         prompt: str | None = None) -> list[DesignCandidate]:
        t = caller.tenant_id
        prompt = " ".join((prompt or "").split())[:PROMPT_MAX] or None
        count = max(1, min(count, CANDIDATES_MAX))
        ceiling = await self._limits.get(t, Limit.VOICE_DESIGN_CANDIDATES_PER_HOUR)
        if await self._candidates.count_since(t, self._clock() - timedelta(hours=1)) + count > ceiling:
            raise AppError("design_limit", 429, f"Kurum saatte en çok {ceiling} aday üretebilir; biraz sonra dene")
        out: list[DesignCandidate] = []
        for _ in range(count):
            stream = await self._speech.synthesize(
                caller, SpeechRequest(SAMPLE_TEXT, DEFAULT_VOICE, "wav", instructions=prompt), preview=True)
            try:
                audio = b"".join([chunk async for chunk in stream.chunks])
            finally:
                await stream.aclose()
            candidate_id = uuid4()
            key = f"{t}/design/{candidate_id}.wav"
            seconds = wav_seconds(audio)
            await self._objects.put(key, audio, "audio/wav")
            await self._candidates.add(t, candidate_id, key, seconds, actor)
            out.append(DesignCandidate(candidate_id, seconds))
        return out

    async def candidate_audio(self, tenant_id: UUID, candidate_id: UUID) -> bytes:
        key, _ = await self._fresh(tenant_id, candidate_id)
        audio = await self._objects.get(key)
        if audio is None:
            raise AppError.shared(Shared.NOT_FOUND, _GONE)
        return audio

    async def create(self, tenant_id: UUID, candidate_id: UUID, draft: VoiceDraft, gender: str,
                     actor: str) -> VoiceProfile:
        if gender not in VOICE_GENDERS:              # yalnızca yeni değerler yazılır (DZ6)
            raise AppError("validation_error", 422, "Tını kadın ya da erkek olmalı",
                           details=[{"field": "gender", "issue": "invalid"}])
        draft = clean_draft(VoiceDraft(draft.name, DESIGNED_OWNER, draft.description, draft.allowed_keys))
        ceiling = await self._limits.get(tenant_id, Limit.VOICE_PROFILES_PER_TENANT)
        if await self._store.count_active(tenant_id) >= ceiling:
            raise AppError("voice_limit_reached", 409, f"Kurum en çok {ceiling} ses tutar; kullanılmayanı geri çek")
        key, seconds = await self._fresh(tenant_id, candidate_id)
        audio = await self._objects.get(key)
        if audio is None:
            raise AppError.shared(Shared.NOT_FOUND, _GONE)
        voice_id = uuid4()
        sample_key = f"{tenant_id}/voices/{voice_id}/sample.wav"
        await self._objects.put(sample_key, audio, "audio/wav")
        try:
            profile = await self._store.create_designed(tenant_id, voice_id, draft, VoiceGender(gender), engine_name(),
                                                        sample_key, seconds, actor)
        except AppError:
            await self._objects.delete([sample_key])
            raise
        await self._objects.delete([key])
        await self._candidates.drop(tenant_id, candidate_id)
        return profile

    async def _fresh(self, tenant_id: UUID, candidate_id: UUID) -> tuple[str, float]:
        found = await self._candidates.get(tenant_id, candidate_id, self._clock() - CANDIDATE_TTL)
        if found is None:
            raise AppError.shared(Shared.NOT_FOUND, _GONE)
        return found


class DesignRetention:
    """1 saati geçen adaylar: önce nesne, sonra satır. Zamanlanmış iş (voice-worker), kiracı kiracı."""

    def __init__(self, directory: TenantDirectory, candidates: DesignCandidates, objects: AudioObjects,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._dir, self._candidates, self._objects, self._clock = directory, candidates, objects, clock

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                for candidate_id, key in await self._candidates.expired(tenant_id, self._clock() - CANDIDATE_TTL):
                    await self._objects.delete([key])
                    await self._candidates.drop(tenant_id, candidate_id)
                    purged += 1
            except Exception:
                log.warning("voice.design_retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        return purged
