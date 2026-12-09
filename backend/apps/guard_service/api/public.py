"""Dış koruma API'si (KS adım 9, docs/03 › Koruma API'si): `Authorization: Bearer <müşterinin API anahtarı>`.
Traefik `api.*` altında yalnızca `/v1/guard/*` ve `/v1/moderations` bu sürece gelir. Anahtar platformun `ApiKeys`
sözleşmesiyle doğrulanır (rag-service ile aynı yol); kurum anahtardan. İnce router: karar `GuardApi`'de. Gövde
loglanmaz.

- `POST /v1/guard/check`: karar, kategori / konu kırılımı, KVKK varlıkları, tetiklenen özel kurallar, maskeli metin.
- `POST /v1/moderations`: OpenAI uyumlu (kurum varsayılan profili, girdi tarafı); `model` kabul edilir, yok sayılır.
"""
from __future__ import annotations

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from hisar_core.errors import AppError, bind_tenant
from modules.guard.contract import Category, EntityAction, Mode, RuleAction, RuleKind, Side, Verdict
from modules.guard.domain.report import CheckReport, moderation
from modules.guard.services.public_api import GuardApi
from modules.platform.contract import ApiKeyIdentity

router = APIRouter(prefix="/v1")
MODERATION_MODEL = "hisar-guard"
INPUT_MAX = 1_000_000            # şema tavanı; asıl sınır kurum kısıtı (`guard_check_max_chars`, 422)
MODERATION_INPUTS_MAX = 32


async def api_key(request: Request) -> ApiKeyIdentity:
    """Yalnızca kurum API anahtarı (müşterinin API anahtarları sayfasında oluşturduğu; amaç taşımaz): amaçlı her iç
    anahtar (portal, gömme, görev, yargıç …) `forbidden` — ses `org_api_key` emsali. Sıra: kimlik (401) → anahtar
    türü (403) → girdi (422) → sonuç (404 / 429); ret gövde doğrulamasından önce."""
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer ") or not header[7:].strip():
        raise AppError("not_authenticated", 401, "Authorization: Bearer <API anahtarı> gerekli")
    identity = await request.app.state.services.api_keys.authenticate(header[7:].strip())
    bind_tenant(request, identity.tenant_id)          # reddedilen denemenin isteği de kuruma bağlı loglansın
    if identity.metadata.get("purpose"):
        raise AppError("forbidden", 403, "Koruma API'si yalnızca kurumun API anahtarıyla çağrılır")
    return identity


def guard_api(request: Request) -> GuardApi:
    return request.app.state.services.api


class GuardCheckIn(BaseModel):
    """Bilinmeyen alanlar yok sayılır; gövdedeki kurum alanı etkisizdir (kurum anahtardan)."""
    input: str = Field(min_length=1, max_length=INPUT_MAX)
    side: Side = Side.INPUT
    profile: str | None = Field(default=None, min_length=1, max_length=200,
                                description="Profil kimliği ya da adı; yoksa kurum varsayılanı")


class CategoryOut(BaseModel):
    category: Category
    detected: bool
    action: RuleAction


class EntityOut(BaseModel):
    label: str
    count: int
    action: EntityAction


class RuleOut(BaseModel):
    label: str
    kind: RuleKind
    count: int
    action: EntityAction


class TopicOut(BaseModel):
    id: str
    label: str
    detected: bool
    action: RuleAction


class GuardCheckOut(BaseModel):
    safe: bool
    action: Verdict
    mode: Mode
    unchecked: bool
    categories: list[CategoryOut]
    entities: list[EntityOut]
    rules: list[RuleOut]
    topics: list[TopicOut]
    masked_text: str | None
    refusal: str | None

    @classmethod
    def of(cls, r: CheckReport) -> GuardCheckOut:
        return cls(safe=not r.flagged, action=r.result.verdict, mode=r.result.mode, unchecked=r.result.unchecked,
                   categories=[CategoryOut(category=c.category, detected=c.detected, action=c.action)
                               for c in r.categories],
                   entities=[EntityOut(label=e.label, count=e.count, action=e.action) for e in r.entities],
                   rules=[RuleOut(label=x.label, kind=x.kind, count=x.count, action=x.action) for x in r.rules],
                   topics=[TopicOut(id=t.id, label=t.label, detected=t.detected, action=t.action) for t in r.topics],
                   masked_text=r.masked_text, refusal=r.result.refusal)


ModerationText = Annotated[str, Field(min_length=1, max_length=INPUT_MAX)]


class ModerationIn(BaseModel):
    input: ModerationText | Annotated[list[ModerationText], Field(min_length=1, max_length=MODERATION_INPUTS_MAX)]
    model: str | None = Field(default=None, max_length=100)          # yok sayılır (OpenAI istemcileri gönderir)


class ModerationResult(BaseModel):
    flagged: bool
    categories: dict[str, bool]
    category_scores: dict[str, float]


class ModerationOut(BaseModel):
    id: str
    model: str
    results: list[ModerationResult]


def _moderation_result(r: CheckReport) -> ModerationResult:
    hits = moderation(r)
    return ModerationResult(flagged=r.flagged, categories=hits,
                            category_scores={k: 1.0 if v else 0.0 for k, v in hits.items()})


@router.post("/guard/check", response_model=GuardCheckOut)
async def guard_check(body: GuardCheckIn, identity: ApiKeyIdentity = Depends(api_key),
                      svc: GuardApi = Depends(guard_api)) -> GuardCheckOut:
    """`safe`: kategori, konu ya da engel kuralı yakalanmadı (izle kipinde de). `action`: uygulanan karar."""
    return GuardCheckOut.of(await svc.check(identity.tenant_id, body.input, body.side, body.profile))


@router.post("/moderations", response_model=ModerationOut)
async def moderations(body: ModerationIn, identity: ApiKeyIdentity = Depends(api_key),
                      svc: GuardApi = Depends(guard_api)) -> ModerationOut:
    texts = [body.input] if isinstance(body.input, str) else body.input
    reports = await svc.moderate(identity.tenant_id, texts)
    return ModerationOut(id=f"modr-{uuid4().hex}", model=MODERATION_MODEL,
                         results=[_moderation_result(r) for r in reports])
