"""Kurum sözlüğü (SES S3): telaffuz kayıtları ve tanınacak kelimeler. Okuma kurum üyesi, yazma owner/admin; kurallar
voice modülünde (`Lexicon` sözleşmesi). Seslendirmede ve yazıya dökmede API, stüdyo ve ses ajanında uygulanır."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.voice import get_lexicon
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.voice.contract import Lexicon, LexiconEntry, LexiconInput

router = APIRouter(prefix="/voice/lexicon")


class LexiconIn(BaseModel):
    kind: Literal["tts", "stt"]
    term: str = Field(min_length=1, max_length=200)
    reading: str | None = Field(default=None, max_length=400)
    case_sensitive: bool = False
    note: str | None = Field(default=None, max_length=400)


class LexiconOut(BaseModel):
    id: UUID
    kind: str
    term: str
    reading: str | None
    case_sensitive: bool
    note: str | None
    created_by: str | None
    updated_at: datetime | None


def _out(e: LexiconEntry) -> LexiconOut:
    return LexiconOut(id=e.id, kind=e.kind, term=e.term, reading=e.reading, case_sensitive=e.case_sensitive,
                      note=e.note, created_by=e.created_by, updated_at=e.updated_at)


def _input(body: LexiconIn) -> LexiconInput:
    return LexiconInput(body.kind, body.term, body.reading, body.case_sensitive, body.note)


def _admin(principal: Principal) -> Principal:
    principal.require(Perm.VOICE_LEXICON_MANAGE)
    return principal


@router.get("", response_model=list[LexiconOut])
async def list_entries(kind: Literal["tts", "stt"] | None = None, principal: Principal = Depends(current_principal),
                       lexicon: Lexicon = Depends(get_lexicon)):
    return [_out(e) for e in await lexicon.list(principal.tenant_id, kind)]


@router.post("", response_model=LexiconOut, status_code=201)
async def add(body: LexiconIn, principal: Principal = Depends(current_principal),
              lexicon: Lexicon = Depends(get_lexicon)):
    return _out(await lexicon.add(_admin(principal).tenant_id, _input(body), principal.subject))


@router.put("/{entry_id}", response_model=LexiconOut)
async def update(entry_id: UUID, body: LexiconIn, principal: Principal = Depends(current_principal),
                 lexicon: Lexicon = Depends(get_lexicon)):
    return _out(await lexicon.update(_admin(principal).tenant_id, entry_id, _input(body), principal.subject))


@router.delete("/{entry_id}", status_code=204)
async def delete(entry_id: UUID, principal: Principal = Depends(current_principal),
                 lexicon: Lexicon = Depends(get_lexicon)):
    await lexicon.delete(_admin(principal).tenant_id, entry_id, principal.subject)
    return Response(status_code=204)
