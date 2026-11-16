"""Operatör konsolu › Katalog › Bekleme ifadeleri (göç 0096): merkezi varsayılanlar — asistan araç kullanırken yazı
modunda durum satırı, seste ara cümle; seste bekleme, sessizlik, veda. Kurum kendi ifadesini girerse onunki geçerli.
platform-operator ya da catalog-editor; satırlar sabit, yalnızca güncellenir."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.ops_api.api.ops import _actor, catalog_operator
from apps.ops_api.dependencies import get_central_wait_phrases
from apps.portal_api.api.studio.tenant_settings import WaitKind
from modules.platform.domain.session import SessionData
from modules.studio.contract import CentralWaitPhrase, CentralWaitPhrasesAdmin

router = APIRouter(prefix="/ops/wait-phrases")


class OpsWaitPhraseIn(BaseModel):
    status: str | None = Field(default=None, max_length=200)
    phrases: list[str] = Field(min_length=1, max_length=20)


class OpsWaitPhraseOut(BaseModel):
    kind: WaitKind
    status: str | None
    phrases: list[str]
    updated_by: str
    updated_at: datetime


def _out(p: CentralWaitPhrase) -> OpsWaitPhraseOut:
    return OpsWaitPhraseOut(kind=p.kind, status=p.status, phrases=list(p.phrases), updated_by=p.updated_by,
                            updated_at=p.updated_at)


@router.get("", response_model=list[OpsWaitPhraseOut])
async def list_phrases(_: SessionData = Depends(catalog_operator),
                       svc: CentralWaitPhrasesAdmin = Depends(get_central_wait_phrases)):
    return [_out(p) for p in await svc.list()]


@router.put("/{kind}", response_model=OpsWaitPhraseOut)
async def update_phrase(kind: WaitKind, body: OpsWaitPhraseIn, op: SessionData = Depends(catalog_operator),
                        svc: CentralWaitPhrasesAdmin = Depends(get_central_wait_phrases)):
    return _out(await svc.update(kind, body.status, body.phrases, _actor(op)))
