"""Sesli görüşme bileti (SES S6, ADR-089; GS ADR-100 K11): birden çok modülün verisini okuyan tablosuz görünüm (M6 K2).

Bilet kurgusunun kararları burada (§4 "router iş kararı vermez"): asistana erişim, ses kanalı ve yayın, sesin kişiye
açıklığı, kurum durumu, taze çağrı anahtarı, kurum kısıtlarından süre / eşzamanlılık / konuşmacı doğrulama, yayın
sürümünün sonuç şeması ve bekleme ifadeleri. HTTP'ye özgü olan (oturum, kurum belirteci yenilemesi, bilet belirteci ve
Redis) router'da; görünüm bilet gövdesini ve görüşmenin süresini döner.

Genel sohbet bileti (GSA; `general_ticket`): genel asistanın kurum ayarı her istekte sunucudan
(`AssistantCatalog.general_settings`); ses kanalı tanımda değil, `VoiceChannel()` varsayılanı, sesi kurum ayarındaki ses
(boşsa görüşme sesi `CALL_VOICE`). Ayardaki ses bilet anında genel sohbete uygun değilse (voice `unfit_for_general`,
kurum düzeyi) ya da kişinin ses listesinde yoksa herkes için görüşme sesi (GSS şart 2) ve içeriksiz log satırı.

Görüşme sesi (GSS): her bilette ses voice sözleşmesinin `call_voice` sorusundan geçer — örneksiz hazır ses (istek
başına başka konuşmacı) görüşmede görüşme sesiyle konuşur. Asistan ve telefon biletinde başka düşüş yok: kişiye açık
olmayan ses 403, kanal kapalı 409 (GSS şart 3).

Telefon bileti (TEL, ADR-106; `PhoneTicketService`): arayan kişisizdir. Numara kurumdan önce çözülür; asistan kurumun
işleminde kimlikle ve yayın sürümüyle okunur (var olan studio okuma yolları), kısıtı görünüm kendisi denetler.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from uuid import UUID

from apps.shared.views.ports import ViewScope
from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import PHONE_PURPOSE, ApiKeyIdentity, CallKeys, TenantLimits, TenantStatus
from modules.studio.contract import (
    GENERAL_SLUG,
    VOICE_KINDS,
    AssistantCatalog,
    AssistantDefinitions,
    StoredAssistant,
    VoiceChannel,
    WaitPhraseSource,
    can_use,
)
from modules.voice.contract import CALL_VOICE, CallChannel, PhoneDirectory, Speech, VoiceUnfitReason

log = logging.getLogger("hisar.voice")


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
        async with self._scope(tenant_id) as uow:
            voice = replace(voice, voice=await uow.voices.call_voice(voice.voice))     # örneksiz → görüşme sesi
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
        # Asistanın sesi kişiye açık olmalı (YT3 K9): yedeğe (görüşme sesi) düşmez, görüşme açılmaz (GSS şart 3)
        if not await self._speech.usable(identity, voice.voice):
            raise AppError("voice_not_allowed", 403, "Bu asistanın sesi senin grubuna açık değil; yöneticinden sesin "
                                                     "erişimini ya da asistanın sesini değiştirmesini iste")
        if tenant is None or team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
        key = await self._keys.fresh_key(tenant_id, team, tenant.slug, principal.subject, principal.groups,
                                         manager=principal.can(Perm.CONTENT_VIEW_ALL))
        published = await self._catalog.get(tenant_id, assistant.slug, version=assistant.published_version)
        return await _ticket(self._phrases, tenant_id, assistant.slug, assistant.published_version, published, voice,
                             key, await self._limits.effective(tenant_id))

    async def general_ticket(self, principal: Principal, identity: ApiKeyIdentity) -> VoiceTicket:
        """Genel sohbette sesli görüşme (GSA). Sıra: sohbet izni (403) → genel asistan kurumda kapalı (403) →
        `voice_call` kapalı (409) → kurum hazır mı (403) → anahtar; ret dallarında anahtar basılmaz. Ses reddi yok:
        kullanılamayan ses görüşme sesine düşer (GSS). Biletin hiçbir alanı istekten gelmez: kurum ve kişi
        `principal`'dan, ses kurum ayarından, `assistant` `GENERAL_SLUG`, sürüm boş, sonuç şeması yok. Süre:
        varsayılan ses kanalının 10 dakikası ile kurumun `voice_call_max_minutes` değerinin küçüğü."""
        principal.require(Perm.CHAT_USE)
        tenant_id = principal.tenant_id
        settings = (await self._catalog.general_settings(tenant_id)).settings
        if not settings.enabled:
            raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
        if not settings.voice_call:
            raise AppError("voice_channel_off", 409, "Genel sohbette sesli görüşme kapalı; Ayarlar › Asistanlar › "
                                                     "Genel asistan'dan aç")
        chosen = settings.voice or CALL_VOICE
        async with self._scope(tenant_id) as uow:
            unfit = await uow.voices.unfit_for_general(chosen)
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
        if tenant is None or team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
        if unfit is None and chosen not in {v.id for v in await self._speech.voices(identity)}:
            unfit = VoiceUnfitReason.RESTRICTED        # kurum düzeyinde uygun, kişinin listesinde değil (şart 2)
        if unfit is not None and chosen != CALL_VOICE:
            log.warning("voice.general_voice_fallback",
                        extra={"tenant_id": str(tenant_id), "voice_id": chosen, "reason": unfit.value})
        voice = VoiceChannel(voice=chosen if unfit is None else CALL_VOICE)
        key = await self._keys.fresh_key(tenant_id, team, tenant.slug, principal.subject, principal.groups,
                                         manager=principal.can(Perm.CONTENT_VIEW_ALL))
        return await _ticket(self._phrases, tenant_id, GENERAL_SLUG, None, None, voice, key,
                             await self._limits.effective(tenant_id))


class PhoneTicketService:
    """Telefon bileti (TEL, ADR-106): servis belirteçli iç uç (router adım 8) numarayla çağırır; oturum yok."""

    def __init__(self, phones: PhoneDirectory, catalog: AssistantCatalog, phrases: WaitPhraseSource, speech: Speech,
                 keys: CallKeys, limits: TenantLimits, scope: ViewScope) -> None:
        self._phones, self._catalog, self._phrases, self._speech = phones, catalog, phrases, speech
        self._keys, self._limits, self._scope = keys, limits, scope

    async def ticket(self, number: str) -> VoiceTicket:
        """Sıra: numara (404; başka kurumda var olduğu sızmaz) → kurumun dakikalık sınırı (429; sınır kurum başına,
        kurum numaradan) → kurum etkin (403) → asistan: silinmiş 404, arşivde / yayında değil / ses kanalı kapalı 409
        → gruba kısıtlı asistan ya da ses 403 (arayanın grubu yok) → anahtar. Ret dallarında anahtar basılmaz."""
        route = await self._phones.resolve(number)
        if route is None:
            raise AppError.shared(Shared.NOT_FOUND, "Numara bulunamadı")
        tenant_id = route.tenant_id
        effective = await self._limits.effective(tenant_id)
        await self._keys.admit(tenant_id, effective[Limit.AGENT_CALLS_PER_MINUTE])
        async with self._scope(tenant_id) as uow:
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
            assistant = await uow.assistants.get(route.assistant_id)
        if tenant is None or tenant.status != TenantStatus.ACTIVE or team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı etkin değil")
        if assistant is None:
            raise AppError.shared(Shared.NOT_FOUND, "Asistan bulunamadı")
        if assistant.archived_at is not None:
            raise AppError("assistant_archived", 409, "Bu asistan arşivde")
        published = (None if assistant.published_version is None else
                     await self._catalog.get(tenant_id, assistant.slug, version=assistant.published_version))
        if published is None:
            raise AppError("assistant_not_published", 409, "Asistan yayında değil")
        voice = published.definition.voice
        if voice is None:
            raise AppError("voice_channel_off", 409, "Bu asistanda ses kanalı kapalı")
        async with self._scope(tenant_id) as uow:                  # örneksiz → görüşme sesi (GSS)
            voice = replace(voice, voice=await uow.voices.call_voice(voice.voice))
        caller = ApiKeyIdentity("", tenant_id, team, None, {"purpose": PHONE_PURPOSE, "user_groups": [],
                                                            "user": f"phone:{route.number_id}"})
        if not can_use(manager=False, groups=(), grants=assistant.grants) or not await self._speech.usable(
                caller, voice.voice):
            raise AppError("forbidden", 403, "Asistan ya da sesi gruba kısıtlı; telefonda karşılanmaz")
        key = await self._keys.phone_key(tenant_id, team, tenant.slug, assistant.slug, route.number_id)
        built = await _ticket(self._phrases, tenant_id, assistant.slug, assistant.published_version, published, voice,
                              key, effective)
        return VoiceTicket({**built.payload, "channel": CallChannel.PHONE.value}, built.max_minutes)


async def _ticket(phrases: WaitPhraseSource, tenant_id: UUID, slug: str, version: int | None,
                  published: StoredAssistant | None, voice: VoiceChannel, key: str,
                  effective: Mapping[Limit, int]) -> VoiceTicket:
    """Bilet gövdesi (tarayıcı ve telefon ortak): kurum tavanıyla süre, eşzamanlılık, ses türü cümleleri, konuşmacı
    doğrulama; sonuç şeması yayın sürümünden (ADR-100), taslaktan değil, yalnızca açıksa."""
    max_minutes = min(voice.max_minutes, effective[Limit.VOICE_CALL_MAX_MINUTES])
    payload: dict[str, object] = {"tenant_id": str(tenant_id), "assistant": slug, "key": key,
                                  "max_concurrent": effective[Limit.VOICE_CALLS_CONCURRENT_PER_TENANT],
                                  "voice": {**voice.to_dict(), "max_minutes": max_minutes},
                                  "wait": await _voice_phrases(phrases, tenant_id)}
    if effective[Limit.VOICE_SPEAKER_CHECK]:
        payload["speaker"] = _speaker_params(effective)
    payload["assistant_version"] = version
    outcome = published.definition.outcome if published is not None else None
    if outcome is not None and outcome.enabled:
        payload["outcome"] = outcome.to_dict()
    return VoiceTicket(payload, max_minutes)


async def _voice_phrases(phrases: WaitPhraseSource, tenant_id: UUID) -> dict[str, list[str]]:
    """Görüşmenin ses türü cümleleri (bekleme ifadeleri, göç 0096): cevap gecikince, sessizlikte, vedada; araç
    türleri koşunun akışında gelir."""
    effective = await phrases.effective(tenant_id)
    return {k: list(effective[k].phrases) for k in VOICE_KINDS if k in effective}


def _speaker_params(effective: Mapping[Limit, int]) -> dict[str, float | int]:
    """Konuşmacı doğrulama (KV, ADR-089 ek 6): kurumun kısıtları biletle voice-agent'a; eşik yüzde → kosinüs."""
    return {"threshold": effective[Limit.VOICE_SPEAKER_THRESHOLD_PCT] / 100,
            "enroll_ms": effective[Limit.VOICE_SPEAKER_ENROLL_MS],
            "window_ms": effective[Limit.VOICE_SPEAKER_WINDOW_MS],
            "min_ms": effective[Limit.VOICE_SPEAKER_MIN_MS],
            "reject_streak": effective[Limit.VOICE_SPEAKER_REJECT_STREAK]}
