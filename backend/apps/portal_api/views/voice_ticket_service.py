"""Sesli görüşme bileti (SES S6, ADR-089; GS ADR-100 K11): birden çok modülün verisini okuyan tablosuz görünüm (M6 K2).

Bilet kurgusunun kararları burada (§4 "router iş kararı vermez"): asistana erişim, ses kanalı ve yayın, sesin kişiye
açıklığı, kurum durumu, taze çağrı anahtarı, kurum kısıtlarından süre / eşzamanlılık / konuşmacı doğrulama, yayın
sürümünün sonuç şeması ve bekleme ifadeleri. HTTP'ye özgü olan (oturum, kurum belirteci yenilemesi, bilet belirteci ve
Redis) router'da; görünüm bilet gövdesini ve görüşmenin süresini döner.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from apps.shared.views.ports import ViewScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import ApiKeyIdentity, CallKeys, TenantLimits
from modules.studio.contract import VOICE_KINDS, AssistantCatalog, AssistantDefinitions, WaitPhraseSource
from modules.voice.contract import Speech


@dataclass(frozen=True)
class VoiceTicket:
    payload: dict[str, object]       # voice-agent'ın okuduğu bilet gövdesi (Redis'e router yazar)
    max_minutes: int                 # görüşmenin üst süresi: kurum belirteci yenilemesinin süresi bundan


class VoiceTicketService:
    def __init__(self, assistants: AssistantDefinitions, catalog: AssistantCatalog, phrases: WaitPhraseSource,
                 speech: Speech, keys: CallKeys, limits: TenantLimits, scope: ViewScope) -> None:
        self._assistants, self._catalog, self._phrases, self._speech = assistants, catalog, phrases, speech
        self._keys, self._limits, self._scope = keys, limits, scope

    async def ticket(self, principal: Principal, assistant_id: UUID, identity: ApiKeyIdentity) -> VoiceTicket:
        """`identity`: kişinin ses erişimi için kimliği (router verir). Sıra: erişim (404) → ses kanalı / yayın (409) →
        ses kişiye açık mı (403) → kurum hazır mı (403) → anahtar."""
        tenant_id = principal.tenant_id
        assistant = await self._assistants.get(principal, assistant_id)       # erişemediği asistan not_found
        voice = assistant.definition.voice
        if voice is None:
            raise AppError("voice_channel_off", 409,
                           "Bu asistanda ses kanalı kapalı; sihirbazın Yetenekler adımından aç")
        if assistant.published_version is None:
            raise AppError("assistant_not_published", 409,
                           "Asistan henüz yayınlanmadı; sesli denemek için önce yayınla")
        # Asistanın sesi kişiye açık olmalı (YT3 K9): yedeğe (varsayılan ses) düşmez, görüşme açılmaz
        if not await self._speech.usable(identity, voice.voice):
            raise AppError("voice_not_allowed", 403, "Bu asistanın sesi senin grubuna açık değil; yöneticinden sesin "
                                                     "erişimini ya da asistanın sesini değiştirmesini iste")
        async with self._scope(tenant_id) as uow:
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
        if tenant is None or team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
        key = await self._keys.fresh_key(tenant_id, team, tenant.slug, principal.subject, principal.groups,
                                         manager=principal.can(Perm.CONTENT_VIEW_ALL))
        effective = await self._limits.effective(tenant_id)
        max_minutes = min(voice.max_minutes, effective[Limit.VOICE_CALL_MAX_MINUTES])
        payload: dict[str, object] = {"tenant_id": str(tenant_id), "assistant": assistant.slug, "key": key,
                                      "max_concurrent": effective[Limit.VOICE_CALLS_CONCURRENT_PER_TENANT],
                                      "voice": {**voice.to_dict(), "max_minutes": max_minutes},
                                      "wait": await self._voice_phrases(tenant_id)}
        if effective[Limit.VOICE_SPEAKER_CHECK]:
            payload["speaker"] = _speaker_params(effective)
        # Sonuç şeması yayın sürümünden (ADR-100), taslaktan değil; yalnızca açıksa
        payload["assistant_version"] = assistant.published_version
        published = await self._catalog.get(tenant_id, assistant.slug, version=assistant.published_version)
        outcome = published.definition.outcome if published is not None else None
        if outcome is not None and outcome.enabled:
            payload["outcome"] = outcome.to_dict()
        return VoiceTicket(payload, max_minutes)

    async def _voice_phrases(self, tenant_id: UUID) -> dict[str, list[str]]:
        """Görüşmenin ses türü cümleleri (bekleme ifadeleri, göç 0096): cevap gecikince, sessizlikte, vedada; araç
        türleri koşunun akışında gelir."""
        effective = await self._phrases.effective(tenant_id)
        return {k: list(effective[k].phrases) for k in VOICE_KINDS if k in effective}


def _speaker_params(effective: Mapping[Limit, int]) -> dict[str, float | int]:
    """Konuşmacı doğrulama (KV, ADR-089 ek 6): kurumun kısıtları biletle voice-agent'a; eşik yüzde → kosinüs."""
    return {"threshold": effective[Limit.VOICE_SPEAKER_THRESHOLD_PCT] / 100,
            "enroll_ms": effective[Limit.VOICE_SPEAKER_ENROLL_MS],
            "window_ms": effective[Limit.VOICE_SPEAKER_WINDOW_MS],
            "min_ms": effective[Limit.VOICE_SPEAKER_MIN_MS],
            "reject_streak": effective[Limit.VOICE_SPEAKER_REJECT_STREAK]}
