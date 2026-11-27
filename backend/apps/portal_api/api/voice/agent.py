"""Sesli dene (SES S6, ADR-089): görüşme bileti. Portal kişinin asistana erişimini denetler, görüşme boyunca geçerli
taze bir çağrı anahtarı basar ve bileti Redis'e yazar (`vt:<bilet>`, 60 sn, tek kullanım); tarayıcı WebSocket'le
voice-agent'a bu biletle bağlanır. Anahtar tarayıcıya gitmez.

Kurum belirteci (SG F2; TL 2026-11-19 "biletle taze belirteç"): görüşme belirteçten (5 dk) uzun sürer; bilet bir
yenileme yetkisi taşır, voice-agent belirteci bitince `/voice/agent/org-token`'dan (servis belirteciyle) yenisini
alır — portal onu kişinin oturumundan Keycloak'tan alır. Oturum kapanınca yenileme 401, görüşme biter."""
from __future__ import annotations

import json
import secrets
from collections.abc import Mapping
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_call_keys, get_scope
from apps.portal_api.wiring.platform import current_session, get_org_tokens, session_id
from apps.portal_api.wiring.studio import get_assistants_service, get_wait_phrase_source
from apps.portal_api.wiring.voice import (
    RedisVoiceTickets,
    get_assistant_catalog,
    get_speech,
    get_voice_limits,
    get_voice_tickets,
    voice_identity,
)
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.service_token import SERVICE_TOKEN_HEADER, match_service_token
from modules.platform.contract import CallKeys, TenantLimits
from modules.platform.domain.session import SessionData
from modules.platform.services.org_tokens import OrgTokens
from modules.studio.contract import VOICE_KINDS, AssistantCatalog, AssistantDefinitions, WaitPhraseSource
from modules.voice.contract import Speech

router = APIRouter(prefix="/voice/agent")
TICKET_TTL_S = 60
RENEWAL_SLACK_S = 120           # yenileme yetkisi görüşme üst süresinden biraz uzun (bağlanma, kapanış kaydı)
SAMPLE_RATE_IN, SAMPLE_RATE_OUT = 16_000, 48_000


class SessionIn(BaseModel):
    assistant_id: UUID


class RenewIn(BaseModel):
    renew: str


class RenewOut(OutModel):
    token: str
    expires_in: int             # sn; voice-agent bitmeden yeniler


class SessionOut(OutModel):
    token: str                  # tek kullanımlık bilet (60 sn)
    path: str                   # WebSocket yolu (portal ana makinesinde)
    sample_rate_in: int
    sample_rate_out: int


@router.post("/sessions", response_model=SessionOut)
async def start(body: SessionIn, request: Request, principal: Principal = Depends(current_principal),
                session: SessionData = Depends(current_session), tokens: OrgTokens = Depends(get_org_tokens),
                assistants: AssistantDefinitions = Depends(get_assistants_service),
                scope: PgTenantScope = Depends(get_scope), keys: CallKeys = Depends(get_call_keys),
                tickets: RedisVoiceTickets = Depends(get_voice_tickets),
                limits: TenantLimits = Depends(get_voice_limits),
                phrases: WaitPhraseSource = Depends(get_wait_phrase_source), speech: Speech = Depends(get_speech),
                catalog: AssistantCatalog = Depends(get_assistant_catalog)):
    assistant = await assistants.get(principal, body.assistant_id)          # erişemediği asistan not_found
    voice = assistant.definition.voice
    if voice is None:
        raise AppError("voice_channel_off", 409, "Bu asistanda ses kanalı kapalı; sihirbazın Yetenekler adımından aç")
    if assistant.published_version is None:
        raise AppError("assistant_not_published", 409, "Asistan henüz yayınlanmadı; sesli denemek için önce yayınla")
    # Asistanın sesi kişiye açık olmalı (YT3 K9): yedeğe (varsayılan ses) düşmez, görüşme açılmaz
    if not await speech.usable(voice_identity(principal, ""), voice.voice):
        raise AppError("voice_not_allowed", 403, "Bu asistanın sesi senin grubuna açık değil; yöneticinden sesin "
                                                 "erişimini ya da asistanın sesini değiştirmesini iste")
    async with scope(principal.tenant_id) as uow:
        tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
    if tenant is None or team is None:
        raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
    key = await keys.fresh_key(principal.tenant_id, team, tenant.slug, principal.subject, principal.groups,
                               manager=principal.can(Perm.CONTENT_VIEW_ALL))
    effective = await limits.effective(principal.tenant_id)
    max_minutes = min(voice.max_minutes, effective[Limit.VOICE_CALL_MAX_MINUTES])
    ticket: dict[str, object] = {"tenant_id": str(principal.tenant_id), "assistant": assistant.slug, "key": key,
                                 "max_concurrent": effective[Limit.VOICE_CALLS_CONCURRENT_PER_TENANT],
                                 "voice": {**voice.to_dict(), "max_minutes": max_minutes},
                                 "wait": await _voice_phrases(phrases, principal.tenant_id)}
    if effective[Limit.VOICE_SPEAKER_CHECK]:
        ticket["speaker"] = _speaker(effective)
    # Sonuç şeması yayın sürümünden (ADR-100), taslaktan değil; yalnızca açıksa
    ticket["assistant_version"] = assistant.published_version
    published = await catalog.get(principal.tenant_id, assistant.slug, version=assistant.published_version)
    outcome = published.definition.outcome if published is not None else None
    if outcome is not None and outcome.enabled:
        ticket["outcome"] = outcome.to_dict()
    renew = await tokens.renewal(session_id(request) or "", session, max_minutes * 60 + RENEWAL_SLACK_S)
    if renew:
        ticket["renew"] = renew
    token = secrets.token_urlsafe(32)
    await tickets.put(token, json.dumps(ticket), TICKET_TTL_S)
    return SessionOut(token=token, path="/voice-agent/ws", sample_rate_in=SAMPLE_RATE_IN,
                      sample_rate_out=SAMPLE_RATE_OUT)


@router.post("/org-token", response_model=RenewOut)
async def org_token(body: RenewIn, request: Request, tokens: OrgTokens = Depends(get_org_tokens)) -> RenewOut:
    """voice-agent: görüşmenin yenileme yetkisiyle taze kurum belirteci (oturumsuz, çerezsiz; servis belirteci)."""
    caller = match_service_token(request.headers.get(SERVICE_TOKEN_HEADER, ""),
                                 {"voice-agent": get_portal_settings().portal_token_voice_agent})
    if caller is None:
        raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")
    token, expires_in = await tokens.renew(body.renew)
    return RenewOut(token=token, expires_in=expires_in)


def _speaker(effective: Mapping[Limit, int]) -> dict[str, float | int]:
    """Konuşmacı doğrulama (KV, ADR-089 ek 6): kurumun kısıtları biletle voice-agent'a; eşik yüzde → kosinüs."""
    return {"threshold": effective[Limit.VOICE_SPEAKER_THRESHOLD_PCT] / 100,
            "enroll_ms": effective[Limit.VOICE_SPEAKER_ENROLL_MS],
            "window_ms": effective[Limit.VOICE_SPEAKER_WINDOW_MS],
            "min_ms": effective[Limit.VOICE_SPEAKER_MIN_MS],
            "reject_streak": effective[Limit.VOICE_SPEAKER_REJECT_STREAK]}


async def _voice_phrases(source: WaitPhraseSource, tenant_id: UUID) -> dict[str, list[str]]:
    """Görüşmenin ses türü cümleleri (bekleme ifadeleri, göç 0096): cevap gecikince, sessizlikte, vedada; araç türleri
    koşunun akışında gelir."""
    effective = await source.effective(tenant_id)
    return {k: list(effective[k].phrases) for k in VOICE_KINDS if k in effective}
