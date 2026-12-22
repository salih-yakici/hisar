"""Sesli dene (SES S6, ADR-089): görüşme bileti. Portal kişinin asistana erişimini denetler, görüşme boyunca geçerli
taze bir çağrı anahtarı basar ve bileti Redis'e yazar (`vt:<bilet>`, 60 sn, tek kullanım); tarayıcı WebSocket'le
voice-agent'a bu biletle bağlanır. Anahtar tarayıcıya gitmez.

Kurum belirteci (SG F2; TL 2026-11-19 "biletle taze belirteç"): görüşme belirteçten (5 dk) uzun sürer; bilet bir
yenileme yetkisi taşır, voice-agent belirteci bitince `/voice/agent/org-token`'dan (servis belirteciyle) yenisini
alır — portal onu kişinin oturumundan Keycloak'tan alır. Oturum kapanınca yenileme 401, görüşme biter.

Telefon bileti (TEL, ADR-106; T7): voice-agent Asterisk'ten gelen çağrının numarasıyla `/voice/agent/phone-sessions`'ı
yalnızca servis belirteciyle çağırır; çerez ve oturum okunmaz (CSRF muafiyeti bu koşulla güvenli). Bilet gövdesi
yanıttadır (Redis'e yazılmaz); anahtar ve numara loglanmaz.

Genel sohbet bileti (GSA): `general: true` ile hedef kurumun genel asistanıdır; kararlar görünümde
(`VoiceTicketService.general_ticket`), router yalnızca hedefi seçer."""
from __future__ import annotations

import json
import secrets
from typing import Literal, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, model_validator

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.config import get_portal_settings
from apps.portal_api.views.voice_ticket_service import PhoneTicketService, VoiceTicketService
from apps.portal_api.wiring.platform import current_session, get_org_tokens, session_id
from apps.portal_api.wiring.voice import (
    RedisVoiceTickets,
    get_phone_ticket_service,
    get_voice_ticket_service,
    get_voice_tickets,
    voice_identity,
)
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.service_token import SERVICE_TOKEN_HEADER, match_service_token
from modules.platform.domain.session import SessionData
from modules.platform.services.org_tokens import OrgTokens

router = APIRouter(prefix="/voice/agent")
TICKET_TTL_S = 60
RENEWAL_SLACK_S = 120           # yenileme yetkisi görüşme üst süresinden biraz uzun (bağlanma, kapanış kaydı)
SAMPLE_RATE_IN, SAMPLE_RATE_OUT = 16_000, 48_000


class SessionIn(BaseModel):
    """Hedef: tam biri — `assistant_id` (kurumun asistanı) ya da `general: true` (genel sohbet, GSA). İkisi birden,
    hiçbiri ya da `general: false` 422 `validation_error`."""
    assistant_id: UUID | None = None
    general: Literal[True] | None = None

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.assistant_id is None) == (self.general is None):
            raise ValueError("assistant_id ya da general: true — tam biri")
        return self


class PhoneSessionIn(BaseModel):
    number: str = Field(min_length=1, max_length=32)       # biçimi görünüm çözer (eşsiz biçim not_found)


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
                tickets: RedisVoiceTickets = Depends(get_voice_tickets),
                service: VoiceTicketService = Depends(get_voice_ticket_service)):
    # Bilet kurgusu görünümde (GS K11, views/voice_ticket_service.py); burada yalnızca oturum, kurum belirteci
    # yenilemesi ve bileti Redis'e yazmak
    identity, assistant_id = voice_identity(principal, ""), body.assistant_id     # hedef tam biri (SessionIn)
    built = (await service.ticket(principal, assistant_id, identity) if assistant_id is not None
             else await service.general_ticket(principal, identity))
    ticket = dict(built.payload)
    renew = await tokens.renewal(session_id(request) or "", session, built.max_minutes * 60 + RENEWAL_SLACK_S)
    if renew:
        ticket["renew"] = renew
    token = secrets.token_urlsafe(32)
    await tickets.put(token, json.dumps(ticket), TICKET_TTL_S)
    return SessionOut(token=token, path="/voice-agent/ws", sample_rate_in=SAMPLE_RATE_IN,
                      sample_rate_out=SAMPLE_RATE_OUT)


def _voice_agent(request: Request) -> None:
    """Yalnızca voice-agent'ın servis belirteci (çerez ve oturum okunmaz)."""
    caller = match_service_token(request.headers.get(SERVICE_TOKEN_HEADER, ""),
                                 {"voice-agent": get_portal_settings().portal_token_voice_agent})
    if caller is None:
        raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")


@router.post("/phone-sessions")
async def phone_session(body: PhoneSessionIn, _caller: None = Depends(_voice_agent),
                        service: PhoneTicketService = Depends(get_phone_ticket_service)) -> dict[str, object]:
    """voice-agent: telefon bileti — tarayıcı biletiyle aynı alanlar + `channel: phone` (kişisiz kısa ömürlü anahtar
    yalnızca bu gövdede). Ret: `not_found` 404 (eşsiz / kapalı numara; başka kurumda var olduğu sızmaz),
    `rate_limited` 429, `tenant_not_active` 403, `assistant_archived` / `assistant_not_published` /
    `voice_channel_off` 409, `forbidden` 403 (gruba kısıtlı asistan ya da ses)."""
    return (await service.ticket(body.number)).payload


@router.post("/org-token", response_model=RenewOut)
async def org_token(body: RenewIn, request: Request, tokens: OrgTokens = Depends(get_org_tokens)) -> RenewOut:
    """voice-agent: görüşmenin yenileme yetkisiyle taze kurum belirteci (oturumsuz, çerezsiz; servis belirteci)."""
    _voice_agent(request)
    token, expires_in = await tokens.renew(body.renew)
    return RenewOut(token=token, expires_in=expires_in)

