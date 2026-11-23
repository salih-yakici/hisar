"""Ses kütüphanesi (SES S4a, ADR-088 eki): kurum sesleri. Okuma kurum üyesi (yalnızca kullanabildiği sesler, YT3 K9);
oluşturma, rıza bağlantısı, onay, askı, geri çekme, erişim ve kullanım geçmişi (S4b) owner/admin. Kurallar voice
modülünde (`VoiceLibrary`, `may_use_voice`; dört göz orada). Önizleme onay bekleyen sesi de seslendirir (yalnızca
yönetici, yalnızca portal)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import UseAccessIn
from apps.portal_api.api.voice.detect import SynthesisOut, people, synthesis_out
from apps.portal_api.dependencies import get_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from apps.portal_api.wiring.voice import get_library, get_speech, get_voice_caller, voice_identity
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import (
    ConsentStatus,
    Speech,
    SpeechRequest,
    VoiceDraft,
    VoiceLibrary,
    VoiceProfile,
    VoiceProfileKind,
    VoiceStatus,
    may_use_voice,
)

router = APIRouter(prefix="/voice/library")


class VoiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    owner_name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=400)
    allowed_keys: list[str] = Field(default_factory=list, max_length=40)


class ConsentOut(BaseModel):
    status: ConsentStatus
    expires_at: datetime
    score: float | None
    decided_at: datetime | None


class VoiceProfileOut(BaseModel):
    id: UUID
    name: str
    description: str
    owner_name: str
    status: VoiceStatus
    allowed_keys: list[str]
    requested_by: str
    approved_by: str | None
    sample_seconds: float | None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None
    revoked_at: datetime | None
    consent: ConsentOut | None
    requested_by_me: bool       # dört göz: oluşturan onaylayamaz (ekranda düğme yerine açıklama)
    kind: VoiceProfileKind = VoiceProfileKind.CLONE
    gender: str | None = None   # tasarlanmış seste kadin · erkek
    allowed_groups: list[str] = Field(default_factory=list)   # portalda kullanabilen gruplar (YT3 K9); boş = herkes


class LinkOut(BaseModel):
    token: str                  # bağlantının sırrı: yalnızca bir kez döner; portal /voice-consent#<token> kurar
    expires_at: datetime


class PreviewIn(BaseModel):
    input: str = Field(min_length=1, max_length=400)


def _out(v: VoiceProfile, principal: Principal) -> VoiceProfileOut:
    consent = ConsentOut(status=v.consent.status, expires_at=v.consent.expires_at, score=v.consent.score,
                         decided_at=v.consent.decided_at) if v.consent else None
    return VoiceProfileOut(id=v.id, name=v.name, description=v.description, owner_name=v.owner_name, status=v.status,
                           allowed_keys=list(v.allowed_keys), requested_by=v.requested_by, approved_by=v.approved_by,
                           sample_seconds=v.sample_seconds, created_at=v.created_at, updated_at=v.updated_at,
                           approved_at=v.approved_at, revoked_at=v.revoked_at, consent=consent,
                           requested_by_me=v.requested_by == principal.subject, kind=v.kind, gender=v.gender,
                           allowed_groups=list(v.allowed_groups))


def _draft(body: VoiceIn) -> VoiceDraft:
    return VoiceDraft(body.name, body.owner_name, body.description, tuple(body.allowed_keys))


def _admin(principal: Principal) -> Principal:
    principal.require(Perm.VOICE_LIBRARY_MANAGE)
    return principal


def _usable(principal: Principal, v: VoiceProfile) -> bool:
    """Kişinin kullanabildiği ses (YT3 K9); yönetici bütün sesleri görür."""
    return may_use_voice(v.allowed_groups, v.allowed_keys, voice_identity(principal, ""))


@router.get("", response_model=list[VoiceProfileOut])
async def list_voices(principal: Principal = Depends(current_principal), library: VoiceLibrary = Depends(get_library)):
    return [_out(v, principal) for v in await library.list(principal.tenant_id) if _usable(principal, v)]


@router.post("", response_model=VoiceProfileOut, status_code=201)
async def create(body: VoiceIn, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    return _out(await library.create(_admin(principal).tenant_id, _draft(body), principal.subject), principal)


@router.get("/{voice_id}", response_model=VoiceProfileOut)
async def get(voice_id: UUID, principal: Principal = Depends(current_principal),
              library: VoiceLibrary = Depends(get_library)):
    voice = await library.get(principal.tenant_id, voice_id)
    if not _usable(principal, voice):
        raise AppError("not_found", 404, "Ses bulunamadı")      # varlığı sızmaz
    return _out(voice, principal)


@router.put("/{voice_id}", response_model=VoiceProfileOut)
async def update(voice_id: UUID, body: VoiceIn, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    updated = await library.update(_admin(principal).tenant_id, voice_id, _draft(body), principal.subject)
    return _out(updated, principal)


@router.put("/{voice_id}/access", response_model=VoiceProfileOut)
async def set_access(voice_id: UUID, body: UseAccessIn, principal: Principal = Depends(current_principal),
                     library: VoiceLibrary = Depends(get_library)):
    """Kullanabilen gruplar (YT3 K9): grubu dışındaki kişi sesi seçemez, seslendiremez, sesli görüşmede kullanamaz;
    API anahtarı yalnızca adı listede açıkça yazılıysa. Boş = voice.use taşıyan herkes."""
    updated = await library.set_access(_admin(principal).tenant_id, voice_id, body.allowed_groups, principal.subject)
    return _out(updated, principal)


@router.post("/{voice_id}/invite", response_model=LinkOut)
async def invite(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    link = await library.invite(_admin(principal).tenant_id, voice_id, principal.subject)
    return LinkOut(token=link.token, expires_at=link.expires_at)


@router.post("/{voice_id}/approve", response_model=VoiceProfileOut)
async def approve(voice_id: UUID, principal: Principal = Depends(current_principal),
                  library: VoiceLibrary = Depends(get_library)):
    """Dört göz: sesi oluşturan onaylayamaz (four_eyes_required)."""
    return _out(await library.approve(_admin(principal).tenant_id, voice_id, principal.subject), principal)


@router.post("/{voice_id}/suspend", response_model=VoiceProfileOut)
async def suspend(voice_id: UUID, principal: Principal = Depends(current_principal),
                  library: VoiceLibrary = Depends(get_library)):
    return _out(await library.suspend(_admin(principal).tenant_id, voice_id, principal.subject), principal)


@router.post("/{voice_id}/resume", response_model=VoiceProfileOut)
async def resume(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    return _out(await library.resume(_admin(principal).tenant_id, voice_id, principal.subject), principal)


@router.post("/{voice_id}/revoke", response_model=VoiceProfileOut)
async def revoke(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    """Her yerde anında kapanır; örnek ve rıza kaydı silinir."""
    return _out(await library.revoke(_admin(principal).tenant_id, voice_id, principal.subject), principal)


@router.delete("/{voice_id}", status_code=204)
async def delete(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    await library.delete(_admin(principal).tenant_id, voice_id, principal.subject)
    return Response(status_code=204)


@router.get("/{voice_id}/usage", response_model=list[SynthesisOut])
async def usage(voice_id: UUID, limit: int = Query(default=50, ge=1, le=200),
                principal: Principal = Depends(current_principal), library: VoiceLibrary = Depends(get_library),
                scope: PgTenantScope = Depends(get_scope)):
    """Sesin son seslendirmeleri (S4b; kim, kanal, karakter, süre — metin yok). owner/admin."""
    rows = await library.usage(_admin(principal).tenant_id, voice_id, limit)
    names = await people(scope, principal) if rows else {}
    return [synthesis_out(r, names) for r in rows]


@router.post("/{voice_id}/preview", response_class=StreamingResponse, responses={200: {"content": {"audio/wav": {}}}})
async def preview(voice_id: UUID, body: PreviewIn, principal: Principal = Depends(current_principal),
                  caller: ApiKeyIdentity = Depends(get_voice_caller), service: Speech = Depends(get_speech)):
    _admin(principal)
    audio = await service.synthesize(caller, SpeechRequest(body.input, str(voice_id)), preview=True)
    return StreamingResponse(audio.chunks, media_type=audio.media_type, background=BackgroundTask(audio.aclose))
