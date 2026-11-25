"""Ses kütüphanesi (SES S4a, ADR-088 eki): kurum sesleri. Okuma kurum üyesi (yalnızca kullanabildiği sesler, YT3 K9);
oluşturma, rıza bağlantısı, onay, askı, geri çekme, erişim ve kullanım geçmişi (S4b) owner/admin. Kurallar voice
modülünde (`VoiceLibrary`, `may_use_voice`; dört göz orada). Önizleme onay bekleyen sesi de seslendirir (yalnızca
yönetici, yalnızca portal)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel, Page, UseAccessIn, page
from apps.portal_api.api.voice.detect import SynthesisOut, people, synthesis_out
from apps.portal_api.api.voice.studio import audio_response
from apps.portal_api.dependencies import get_scope
from apps.portal_api.wiring.voice import get_library, get_speech, get_voice_caller, voice_identity
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import (
    ConsentStatus,
    Speech,
    SpeechRequest,
    VoiceDraft,
    VoiceGender,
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
    allowed_keys: list[str] = Field(default_factory=list[str], max_length=40)


class ConsentOut(OutModel):
    status: ConsentStatus
    expires_at: datetime
    score: float | None
    decided_at: datetime | None


class VoiceProfileOut(OutModel):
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
    gender: VoiceGender | None = None   # tasarlanmış seste tını
    allowed_groups: list[str] = Field(default_factory=list[str])   # portalda kullanabilen gruplar (YT3 K9); boş=herkes


class LinkOut(OutModel):
    token: str                  # bağlantının sırrı: yalnızca bir kez döner; portal /voice-consent#<token> kurar
    expires_at: datetime


class PreviewIn(BaseModel):
    input: str = Field(min_length=1, max_length=400)


def profile_out(v: VoiceProfile, principal: Principal) -> VoiceProfileOut:
    return VoiceProfileOut.of(v, requested_by_me=v.requested_by == principal.subject)


def _draft(body: VoiceIn) -> VoiceDraft:
    return VoiceDraft(body.name, body.owner_name, body.description, tuple(body.allowed_keys))


def admin_of(principal: Principal) -> Principal:
    principal.require(Perm.VOICE_LIBRARY_MANAGE)
    return principal


def _usable(principal: Principal, v: VoiceProfile) -> bool:
    """Kişinin kullanabildiği ses (YT3 K9); yönetici bütün sesleri görür."""
    return may_use_voice(v.allowed_groups, v.allowed_keys, voice_identity(principal, ""))


@router.get("", response_model=list[VoiceProfileOut])
async def list_voices(principal: Principal = Depends(current_principal), library: VoiceLibrary = Depends(get_library)):
    return [profile_out(v, principal) for v in await library.list(principal.tenant_id) if _usable(principal, v)]


@router.post("", response_model=VoiceProfileOut, status_code=201)
async def create(body: VoiceIn, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    return profile_out(await library.create(admin_of(principal).tenant_id, _draft(body), principal.subject), principal)


@router.get("/{voice_id}", response_model=VoiceProfileOut)
async def get(voice_id: UUID, principal: Principal = Depends(current_principal),
              library: VoiceLibrary = Depends(get_library)):
    voice = await library.get(principal.tenant_id, voice_id)
    if not _usable(principal, voice):
        raise AppError("not_found", 404, "Ses bulunamadı")      # varlığı sızmaz
    return profile_out(voice, principal)


@router.put("/{voice_id}", response_model=VoiceProfileOut)
async def update(voice_id: UUID, body: VoiceIn, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    updated = await library.update(admin_of(principal).tenant_id, voice_id, _draft(body), principal.subject)
    return profile_out(updated, principal)


@router.put("/{voice_id}/access", response_model=VoiceProfileOut)
async def set_access(voice_id: UUID, body: UseAccessIn, principal: Principal = Depends(current_principal),
                     library: VoiceLibrary = Depends(get_library)):
    """Kullanabilen gruplar (YT3 K9): grubu dışındaki kişi sesi seçemez, seslendiremez, sesli görüşmede kullanamaz;
    API anahtarı yalnızca adı listede açıkça yazılıysa. Boş = voice.use taşıyan herkes."""
    updated = await library.set_access(admin_of(principal).tenant_id, voice_id, body.allowed_groups, principal.subject)
    return profile_out(updated, principal)


@router.post("/{voice_id}/invite", response_model=LinkOut)
async def invite(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    link = await library.invite(admin_of(principal).tenant_id, voice_id, principal.subject)
    return LinkOut.model_validate(link)


@router.post("/{voice_id}/approve", response_model=VoiceProfileOut)
async def approve(voice_id: UUID, principal: Principal = Depends(current_principal),
                  library: VoiceLibrary = Depends(get_library)):
    """Dört göz: sesi oluşturan onaylayamaz (four_eyes_required)."""
    return profile_out(await library.approve(admin_of(principal).tenant_id, voice_id, principal.subject), principal)


@router.post("/{voice_id}/suspend", response_model=VoiceProfileOut)
async def suspend(voice_id: UUID, principal: Principal = Depends(current_principal),
                  library: VoiceLibrary = Depends(get_library)):
    return profile_out(await library.suspend(admin_of(principal).tenant_id, voice_id, principal.subject), principal)


@router.post("/{voice_id}/resume", response_model=VoiceProfileOut)
async def resume(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    return profile_out(await library.resume(admin_of(principal).tenant_id, voice_id, principal.subject), principal)


@router.post("/{voice_id}/revoke", response_model=VoiceProfileOut)
async def revoke(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    """Her yerde anında kapanır; örnek ve rıza kaydı silinir."""
    return profile_out(await library.revoke(admin_of(principal).tenant_id, voice_id, principal.subject), principal)


@router.delete("/{voice_id}", status_code=204)
async def delete(voice_id: UUID, principal: Principal = Depends(current_principal),
                 library: VoiceLibrary = Depends(get_library)):
    await library.delete(admin_of(principal).tenant_id, voice_id, principal.subject)
    return Response(status_code=204)


@router.get("/{voice_id}/usage", response_model=list[SynthesisOut])
async def usage(voice_id: UUID, pg: Page = Depends(page(200)),
                principal: Principal = Depends(current_principal), library: VoiceLibrary = Depends(get_library),
                scope: PgTenantScope = Depends(get_scope)):
    """Sesin son seslendirmeleri (S4b; kim, kanal, karakter, süre — metin yok). owner/admin."""
    rows = await library.usage(admin_of(principal).tenant_id, voice_id, pg.limit)
    names = await people(scope, principal) if rows else {}
    return [synthesis_out(r, names) for r in rows]


@router.post("/{voice_id}/preview", response_class=StreamingResponse, responses={200: {"content": {"audio/wav": {}}}})
async def preview(voice_id: UUID, body: PreviewIn, principal: Principal = Depends(current_principal),
                  caller: ApiKeyIdentity = Depends(get_voice_caller), service: Speech = Depends(get_speech)):
    admin_of(principal)
    audio = await service.synthesize(caller, SpeechRequest(body.input, str(voice_id)), preview=True)
    return audio_response(audio)
