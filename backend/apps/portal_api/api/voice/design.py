"""Ses tasarlama (SES, TL 2026-11-09): "Aday üret" → dinle → birini seç, ad ve tını ver → kurum sesi (tasarlanmış,
rıza yok; başka bir yönetici onaylar). Kurallar voice modülünde (`VoiceDesign`). Yetki owner/admin. Aday kurumun kısa
ömürlü portal anahtarıyla seslendirilir (harcama kuruma, kişiyle)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.api.voice.library import VoiceProfileOut, admin_of, profile_out
from apps.portal_api.wiring.voice import get_design, get_voice_caller
from hisar_core.identity import Principal
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import VoiceDesign, VoiceDraft, VoiceGender

router = APIRouter(prefix="/voice/design")


class CandidatesIn(BaseModel):
    count: int = Field(default=3, ge=1, le=5)
    prompt: str | None = Field(default=None, max_length=300)   # deneysel ses tarifi (modele instructions)


class CandidateOut(OutModel):
    id: UUID
    seconds: float


class DesignIn(BaseModel):
    candidate_id: UUID
    name: str = Field(min_length=1, max_length=120)
    gender: VoiceGender                # yalnızca female · male yazılır (eski değer 422; DZ6)
    description: str = Field(default="", max_length=400)
    allowed_keys: list[str] = Field(default_factory=list[str], max_length=40)


@router.post("/candidates", response_model=list[CandidateOut])
async def candidates(body: CandidatesIn, principal: Principal = Depends(current_principal),
                     caller: ApiKeyIdentity = Depends(get_voice_caller), design: VoiceDesign = Depends(get_design)):
    """Model rastgele sesler üretir (kurumun saatlik sınırı `voice_design_candidates_per_hour`); aday 1 saat geçerli."""
    admin_of(principal)
    made = await design.candidates(caller, principal.subject, body.count, body.prompt)
    return [CandidateOut.model_validate(c) for c in made]


@router.get("/candidates/{candidate_id}/audio", response_class=Response,
            responses={200: {"content": {"audio/wav": {}}}})
async def candidate_audio(candidate_id: UUID, principal: Principal = Depends(current_principal),
                          design: VoiceDesign = Depends(get_design)):
    audio = await design.candidate_audio(admin_of(principal).tenant_id, candidate_id)
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "private, max-age=3600"})


@router.post("", response_model=VoiceProfileOut, status_code=201)
async def create(body: DesignIn, principal: Principal = Depends(current_principal),
                 design: VoiceDesign = Depends(get_design)):
    """Seçilen aday kurum sesi olur ve onay bekler (oluşturan onaylayamaz)."""
    voice = await design.create(admin_of(principal).tenant_id, body.candidate_id,
                                VoiceDraft(body.name, "", body.description, tuple(body.allowed_keys)), body.gender,
                                principal.subject)
    return profile_out(voice, principal)
