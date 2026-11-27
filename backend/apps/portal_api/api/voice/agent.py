"""Sesli dene (SES S6, ADR-089): görüşme bileti. Portal kişinin asistana erişimini denetler, görüşme boyunca geçerli
taze bir çağrı anahtarı basar ve bileti Redis'e yazar (`vt:<bilet>`, 60 sn, tek kullanım); tarayıcı WebSocket'le
voice-agent'a bu biletle bağlanır. Anahtar tarayıcıya gitmez.

Kurum belirteci (SG F2; TL 2026-11-19 "biletle taze belirteç"): görüşme belirteçten (5 dk) uzun sürer; bilet bir
yenileme yetkisi taşır, voice-agent belirteci bitince `/voice/agent/org-token`'dan (servis belirteciyle) yenisini
alır — portal onu kişinin oturumundan Keycloak'tan alır. Oturum kapanınca yenileme 401, görüşme biter."""
from __future__ import annotations

import json
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.config import get_portal_settings
from apps.portal_api.views.voice_ticket_service import VoiceTicketService
from apps.portal_api.wiring.platform import current_session, get_org_tokens, session_id
from apps.portal_api.wiring.voice import RedisVoiceTickets, get_voice_ticket_service, get_voice_tickets, voice_identity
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
                tickets: RedisVoiceTickets = Depends(get_voice_tickets),
                service: VoiceTicketService = Depends(get_voice_ticket_service)):
    # Bilet kurgusu görünümde (GS K11, views/voice_ticket_service.py); burada yalnızca oturum, kurum belirteci
    # yenilemesi ve bileti Redis'e yazmak
    built = await service.ticket(principal, body.assistant_id, voice_identity(principal, ""))
    ticket = dict(built.payload)
    renew = await tokens.renewal(session_id(request) or "", session, built.max_minutes * 60 + RENEWAL_SLACK_S)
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

