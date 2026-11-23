"""Operatör konsolu › Ses › Merkezi sözlük (ADR-088 ek): bütün kurumlarda geçerli okunuşlar (yalnızca seslendirme).
Kurum görmez; kurumun aynı yazılıştaki kaydı ezer. platform-operator ya da catalog-editor; her yazma işlem kaydına
operatörün kimliğiyle. Değişiklik seslendirmede en geç bir dakikada geçerli (önbellek)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from apps.ops_api.api.ops import catalog_operator, operator_of
from apps.ops_api.dependencies import get_central_lexicon
from modules.platform.domain.session import SessionData
from modules.voice.contract import CentralEntry, CentralInput, CentralLexiconAdmin

router = APIRouter(prefix="/ops/voice/lexicon")

Domain = Literal["abbreviation", "organization", "finance", "law", "unit", "technology", "word"]


class OpsCentralLexiconIn(BaseModel):
    term: str = Field(min_length=1, max_length=80)
    reading: str = Field(min_length=1, max_length=200)
    case_sensitive: bool = True
    stem: bool = False
    domain: Domain = "abbreviation"


class OpsCentralLexiconOut(BaseModel):
    id: UUID
    term: str
    reading: str
    case_sensitive: bool
    stem: bool
    domain: Domain
    updated_by: str
    updated_at: datetime


def _out(e: CentralEntry) -> OpsCentralLexiconOut:
    return OpsCentralLexiconOut(**e.__dict__)


def _input(body: OpsCentralLexiconIn) -> CentralInput:
    return CentralInput(body.term, body.reading, body.case_sensitive, body.stem, body.domain)


@router.get("", response_model=list[OpsCentralLexiconOut])
async def list_entries(_: SessionData = Depends(catalog_operator),
                       svc: CentralLexiconAdmin = Depends(get_central_lexicon)):
    return [_out(e) for e in await svc.list()]


@router.post("", response_model=OpsCentralLexiconOut, status_code=201)
async def add(body: OpsCentralLexiconIn, op: SessionData = Depends(catalog_operator),
              svc: CentralLexiconAdmin = Depends(get_central_lexicon)):
    return _out(await svc.add(_input(body), operator_of(op)))


@router.put("/{entry_id}", response_model=OpsCentralLexiconOut)
async def update(entry_id: UUID, body: OpsCentralLexiconIn, op: SessionData = Depends(catalog_operator),
                 svc: CentralLexiconAdmin = Depends(get_central_lexicon)):
    return _out(await svc.update(entry_id, _input(body), operator_of(op)))


@router.delete("/{entry_id}", status_code=204)
async def delete(entry_id: UUID, op: SessionData = Depends(catalog_operator),
                 svc: CentralLexiconAdmin = Depends(get_central_lexicon)):
    await svc.delete(entry_id, operator_of(op))
    return Response(status_code=204)
