"""Ses sahibinin rıza akışı (SES S4a, ADR-088 eki): girişsiz, tek kullanımlık ve süreli bağlantı. Ses sahibi rıza
metnini görür, rastgele doğrulama cümlesini sesli okur (kurumun STT'si yazıya döker, kelime benzerliği eşiği), sonra
örnek kaydını verir; ses ikinci yönetici onayına düşer. Kayıtlar kurumun nesne deposunda; içerik loglanmaz."""
from __future__ import annotations

import hmac
import json
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits
from modules.voice.contract import ConsentStatus, ConsentView, PhraseCheck, Speech, TranscriptionRequest, VoiceStatus
from modules.voice.domain.library import (
    CONSENT_TEXT,
    MAX_ATTEMPTS,
    PASS_SCORE,
    check_sample,
    engine_name,
    invalid_link,
    parse_token,
    phrase_score,
    wav_seconds,
)
from modules.voice.ports import AudioObjects, ConsentRecord, TenantCaller, VoiceStore

MAX_PHRASE_SECONDS = 30


class ConsentService:
    def __init__(self, store: VoiceStore, objects: AudioObjects, speech: Speech, tenants: TenantCaller,
                 limits: TenantLimits, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._store, self._objects, self._speech, self._tenants = store, objects, speech, tenants
        self._limits, self._clock = limits, clock

    async def view(self, token: str) -> ConsentView:
        tenant_id, consent = await self._open(token)
        return ConsentView(
            tenant_name=await self._tenants.tenant_name(tenant_id), voice_name=consent.voice_name,
            owner_name=consent.owner_name, consent_text=CONSENT_TEXT, consent_version=consent.consent_version,
            phrase=consent.phrase, status=consent.status, expires_at=consent.expires_at,
            sample_min_seconds=await self._limits.get(tenant_id, Limit.VOICE_SAMPLE_MIN_SECONDS),
            sample_max_seconds=await self._limits.get(tenant_id, Limit.VOICE_SAMPLE_MAX_SECONDS),
            attempts_left=max(0, MAX_ATTEMPTS - consent.attempts))

    async def verify(self, token: str, audio: bytes) -> PhraseCheck:
        tenant_id, consent = await self._open(token)
        check_sample(wav_seconds(audio), 1, MAX_PHRASE_SECONDS)
        caller = await self._tenants.caller(tenant_id)
        transcript = await self._speech.transcribe(caller, TranscriptionRequest(
            audio, "phrase.wav", "audio/wav", response_format="json", language="tr"))
        heard = str(json.loads(transcript.body).get("text", "")).strip()
        score = phrase_score(consent.phrase, heard)
        passed = score >= PASS_SCORE
        key = None
        if passed:      # rıza kanıtı: cümleyi okuyan kayıt (geri çekmede silinir)
            key = f"{tenant_id}/consents/{consent.id}/phrase.wav"
            await self._objects.put(key, audio, "audio/wav")
        left = await self._store.record_attempt(tenant_id, consent.id, score, passed=passed, evidence_key=key)
        return PhraseCheck(passed, score, heard, left)

    async def complete(self, token: str, sample: bytes) -> None:
        tenant_id, consent = await self._open(token)
        if consent.status != ConsentStatus.VERIFIED:
            raise AppError("phrase_not_verified", 409, "Önce doğrulama cümlesini sesli oku")
        seconds = wav_seconds(sample)
        check_sample(seconds, await self._limits.get(tenant_id, Limit.VOICE_SAMPLE_MIN_SECONDS),
                     await self._limits.get(tenant_id, Limit.VOICE_SAMPLE_MAX_SECONDS))
        key = f"{tenant_id}/voices/{consent.voice_id}/sample.wav"
        await self._objects.put(key, sample, "audio/wav")
        await self._store.accept(tenant_id, consent.id, engine_name(), key, seconds)

    async def decline(self, token: str) -> None:
        tenant_id, consent = await self._open(token)
        await self._store.decline(tenant_id, consent.id)

    async def _open(self, token: str) -> tuple[UUID, ConsentRecord]:
        """Bağlantı geçerli mi: kayıt var, sır tutuyor, süresi dolmamış, kullanılmamış, deneme hakkı var, ses hâlâ
        rıza bekliyor. Hangisi tutmazsa tutmasın aynı yanıt (bağlantının varlığı sızmasın)."""
        tenant_id, consent_id, secret_hash = parse_token(token)
        consent = await self._store.consent(tenant_id, consent_id)
        if (consent is None or not hmac.compare_digest(consent.secret_hash, secret_hash)
                or consent.status not in (ConsentStatus.PENDING, ConsentStatus.VERIFIED)
                or consent.expires_at <= self._clock()
                or consent.attempts >= MAX_ATTEMPTS and consent.status != ConsentStatus.VERIFIED
                or consent.voice_status != VoiceStatus.CONSENT_PENDING):
            raise invalid_link()
        return tenant_id, consent
