"""Sesli dene (SES S6, ADR-089): görüşme bileti. Portal kişinin asistana erişimini denetler, görüşme boyunca geçerli
taze bir çağrı anahtarı basar ve bileti Redis'e yazar (`vt:<bilet>`, 60 sn, tek kullanım); tarayıcı WebSocket'le
voice-agent'a bu biletle bağlanır. Anahtar tarayıcıya gitmez."""
from __future__ import annotations

import json
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.dependencies import get_call_keys, get_scope
from apps.portal_api.wiring.studio import get_assistants_service, get_wait_phrase_source
from apps.portal_api.wiring.transaction import PgTenantScope
from apps.portal_api.wiring.voice import get_voice_limits, get_voice_tickets
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import CallKeys, TenantLimits
from modules.studio.contract import VOICE_KINDS, WaitPhraseSource

router = APIRouter(prefix="/voice/agent")
TICKET_TTL_S = 60
SAMPLE_RATE_IN, SAMPLE_RATE_OUT = 16_000, 48_000


class SessionIn(BaseModel):
    assistant_id: UUID


class SessionOut(BaseModel):
    token: str                  # tek kullanımlık bilet (60 sn)
    path: str                   # WebSocket yolu (portal ana makinesinde)
    sample_rate_in: int
    sample_rate_out: int


@router.post("/sessions", response_model=SessionOut)
async def start(body: SessionIn, principal: Principal = Depends(current_principal),
                assistants=Depends(get_assistants_service), scope: PgTenantScope = Depends(get_scope),
                keys: CallKeys = Depends(get_call_keys), tickets=Depends(get_voice_tickets),
                limits: TenantLimits = Depends(get_voice_limits),
                phrases: WaitPhraseSource = Depends(get_wait_phrase_source)):
    assistant = await assistants.get(principal, body.assistant_id)          # erişemediği asistan not_found
    voice = assistant.definition.voice
    if voice is None:
        raise AppError("voice_channel_off", 409, "Bu asistanda ses kanalı kapalı; sihirbazın Yetenekler adımından aç")
    if assistant.published_version is None:
        raise AppError("assistant_not_published", 409, "Asistan henüz yayınlanmadı; sesli denemek için önce yayınla")
    async with scope(principal.tenant_id) as uow:
        tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
    if tenant is None or team is None:
        raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
    key = await keys.fresh_key(principal.tenant_id, team, tenant.slug, principal.subject, principal.groups,
                               principal.can(Perm.CONTENT_VIEW_ALL))
    ticket = {"tenant_id": str(principal.tenant_id), "assistant": assistant.slug, "key": key,
              "max_concurrent": await limits.get(principal.tenant_id, Limit.VOICE_CALLS_CONCURRENT_PER_TENANT),
              "voice": {**voice.to_dict(), "max_minutes": min(voice.max_minutes, await limits.get(
                  principal.tenant_id, Limit.VOICE_CALL_MAX_MINUTES))},
              "wait": await _voice_phrases(phrases, principal.tenant_id)}
    token = secrets.token_urlsafe(32)
    await tickets.put(token, json.dumps(ticket), TICKET_TTL_S)
    return SessionOut(token=token, path="/voice-agent/ws", sample_rate_in=SAMPLE_RATE_IN,
                      sample_rate_out=SAMPLE_RATE_OUT)


async def _voice_phrases(source: WaitPhraseSource, tenant_id: UUID) -> dict[str, list[str]]:
    """Görüşmenin ses türü cümleleri (bekleme ifadeleri, göç 0096): cevap gecikince, sessizlikte, vedada; araç türleri
    koşunun akışında gelir."""
    effective = await source.effective(tenant_id)
    return {k: list(effective[k].phrases) for k in VOICE_KINDS if k in effective}
