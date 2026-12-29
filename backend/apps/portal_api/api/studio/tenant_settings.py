"""Kurum ayarları (`/tenants/me/...`; studio): genel asistan (ADR-037), kurum talimatı (docs/19 §3.1), yayın
kuralları (ADR-043), bekleme ifadeleri (göç 0096)."""
from datetime import datetime
from typing import get_args

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.api.studio.assistants import vision_roles
from apps.portal_api.api.studio.schemas import (
    AgentSettingsIn,
    AgentSettingsOut,
    GeneralAssistantCollectionsIn,
    GeneralAssistantCollectionsOut,
    GeneralAssistantIn,
    GeneralAssistantOut,
    GeneralAssistantSetupIn,
    PublishRulesIn,
    PublishRulesOut,
)
from apps.portal_api.wiring.studio import (
    get_agent_settings_service,
    get_general_assistant_service,
    get_publishing_service,
    get_wait_phrases_service,
)
from hisar_core.identity import Principal
from modules.platform.contract import ApprovalRules
from modules.studio.contract import (
    GENERAL_ROLE,
    AgentInstructions,
    AssistantPublishing,
    GeneralAssistant,
    GeneralIdentityField,
    GeneralSwitch,
    PublishRules,
    TenantWaitPhrase,
    TenantWaitPhrases,
    WaitKind,
)

router = APIRouter(prefix="/tenants")

_IDENTITY: tuple[GeneralIdentityField, ...] = get_args(GeneralIdentityField)


@router.get("/me/general-assistant", response_model=GeneralAssistantOut)
async def general_assistant(principal: Principal = Depends(current_principal),
                            svc: GeneralAssistant = Depends(get_general_assistant_service),
                            vision: frozenset[str] = Depends(vision_roles)):
    """Genel asistan ayarı (ADR-037): açık mı, kurum talimatı, yetenek anahtarları (GY); genel sohbetin modeli resim
    görüyor mu (GR `image_input`); görüşmenin sesi ve kurumda kullanılabilirliği (GSS `voice`, `voice_available`)."""
    return GeneralAssistantOut.of(await svc.get(principal), image_input=GENERAL_ROLE in vision,
                                  voice_available=await svc.voice_available(principal))


@router.put("/me/general-assistant", response_model=GeneralAssistantOut)
async def save_general_assistant(body: GeneralAssistantIn, principal: Principal = Depends(current_principal),
                                 svc: GeneralAssistant = Depends(get_general_assistant_service),
                                 vision: frozenset[str] = Depends(vision_roles)):
    """`studio.assistants.manage`: genel asistanı aç / kapat, kurum talimatını, adını, simgesini ve yetenek
    anahtarlarını değiştir (gönderilmeyen alan değişmez; talimatı "" boşaltır). Ad, simge, düşünme seviyesi (RE) ve
    görüşmenin sesinde (GSS) `null` boşaltır. Genel sohbete uygun olmayan ses 422 (`field: voice`)."""
    switches = {s: on for s in GeneralSwitch if (on := getattr(body, s.value)) is not None}
    fields = body.model_dump(include={"enabled", "instructions", "reasoning_effort", "voice"})
    given = body.model_fields_set
    identity: dict[GeneralIdentityField, str | None] = {f: getattr(body, f) for f in _IDENTITY if f in given}
    saved = await svc.save(principal, **fields, switches=switches, reasoning_set="reasoning_effort" in given,
                           voice_set="voice" in given, identity=identity)
    return GeneralAssistantOut.of(saved, image_input=GENERAL_ROLE in vision,
                                  voice_available=await svc.voice_available(principal))


@router.post("/me/general-assistant/setup", response_model=GeneralAssistantOut)
async def complete_general_setup(body: GeneralAssistantSetupIn, principal: Principal = Depends(current_principal),
                                 svc: GeneralAssistant = Depends(get_general_assistant_service),
                                 vision: frozenset[str] = Depends(vision_roles)):
    """`studio.assistants.manage`: ilk kurulumu bitir (IKK). Ad, talimat ve verildiyse simge tek yazımda kaydedilir;
    kurulum zaten bitmişse 409 `general_setup_done` ve hiçbir şey yazılmaz."""
    saved = await svc.complete_setup(principal, **body.model_dump())
    return GeneralAssistantOut.of(saved, image_input=GENERAL_ROLE in vision,
                                  voice_available=await svc.voice_available(principal))


@router.get("/me/general-assistant/collections", response_model=GeneralAssistantCollectionsOut)
async def general_assistant_collections(principal: Principal = Depends(current_principal),
                                        svc: GeneralAssistant = Depends(get_general_assistant_service)):
    """`studio.assistants.manage`: genel sohbete bağlı koleksiyonlar (GY)."""
    return GeneralAssistantCollectionsOut(collection_ids=list(await svc.collections(principal)))


@router.put("/me/general-assistant/collections", response_model=GeneralAssistantCollectionsOut)
async def save_general_assistant_collections(body: GeneralAssistantCollectionsIn,
                                             principal: Principal = Depends(current_principal),
                                             svc: GeneralAssistant = Depends(get_general_assistant_service)):
    """`studio.assistants.manage`: bağı bütünüyle değiştir. Koleksiyon bu kurumda olmalı (yoksa 404
    `collection_not_found`) ve arşivde olmamalı (409 `collection_archived`)."""
    return GeneralAssistantCollectionsOut(collection_ids=list(await svc.set_collections(principal,
                                                                                         body.collection_ids)))


@router.get("/me/agent-settings", response_model=AgentSettingsOut)
async def agent_settings(principal: Principal = Depends(current_principal),
                         svc: AgentInstructions = Depends(get_agent_settings_service)):
    """Kurum talimatı: kurumun bütün asistanlarına uygulanır (docs/19 §3.1)."""
    return AgentSettingsOut(**(await svc.get(principal)).__dict__)


@router.put("/me/agent-settings", response_model=AgentSettingsOut)
async def save_agent_settings(body: AgentSettingsIn, principal: Principal = Depends(current_principal),
                              svc: AgentInstructions = Depends(get_agent_settings_service)):
    """owner/admin: kurum talimatını değiştir (dil, hitap, üslup; platform kurallarıyla çelişirse onlar geçerli)."""
    return AgentSettingsOut(**(await svc.save(principal, body.instructions)).__dict__)


@router.get("/me/publish-rules", response_model=PublishRulesOut)
async def publish_rules(principal: Principal = Depends(current_principal),
                        svc: AssistantPublishing = Depends(get_publishing_service)):
    """Kurumun yayın kuralları (ADR-043): isteğe bağlı; varsayılan kural yok."""
    return _rules_out(*await svc.publish_rules(principal))


@router.put("/me/publish-rules", response_model=PublishRulesOut)
async def save_publish_rules(body: PublishRulesIn, principal: Principal = Depends(current_principal),
                             svc: AssistantPublishing = Depends(get_publishing_service)):
    """owner/admin: asgari değerlendirme skoru, değişiklikten sonra değerlendirme zorunluluğu."""
    flags = {k.removeprefix("four_eyes_"): v for k, v in body.model_dump().items() if k.startswith("four_eyes_")}
    return _rules_out(*await svc.save_publish_rules(principal, body.min_eval_score, flags=flags,
                                                    **body.model_dump(include={"require_eval"})))


def _rules_out(rules: PublishRules, four_eyes: ApprovalRules) -> PublishRulesOut:
    """Yayın kuralları (studio) + dört göz bayrakları (platform onay sözleşmesi); API biçimi değişmedi."""
    return PublishRulesOut.model_validate({**rules.__dict__,
                                           **{f"four_eyes_{k}": v for k, v in four_eyes.flags().items()}})




class WaitPhraseIn(BaseModel):
    status: str | None = Field(default=None, max_length=200)          # boş: merkezi varsayılan
    phrases: list[str] | None = Field(default=None, max_length=20)    # boş: merkezi varsayılan


class WaitPhraseOut(OutModel):
    kind: WaitKind
    default_status: str | None
    default_phrases: list[str]
    status: str | None
    phrases: list[str] | None
    updated_at: datetime | None


def _phrase_out(p: TenantWaitPhrase) -> WaitPhraseOut:
    return WaitPhraseOut.of(p, status=p.status_line, phrases=p.phrases or None)


@router.get("/me/wait-phrases", response_model=list[WaitPhraseOut])
async def wait_phrases(principal: Principal = Depends(current_principal),
                       svc: TenantWaitPhrases = Depends(get_wait_phrases_service)):
    """Bekleme ifadeleri: asistan araç kullanırken yazı modunda durum satırı, seste ara cümle; seste bekleme,
    sessizlik, veda. Merkezi varsayılan ve kurumun kendi ifadesi."""
    return [_phrase_out(p) for p in await svc.list(principal)]


@router.put("/me/wait-phrases/{kind}", response_model=WaitPhraseOut)
async def save_wait_phrase(kind: WaitKind, body: WaitPhraseIn, principal: Principal = Depends(current_principal),
                           svc: TenantWaitPhrases = Depends(get_wait_phrases_service)):
    """owner/admin: kurumun kendi ifadesi (boş alan merkezi varsayılanı kullanır; ikisi de boşsa sıfırlanır)."""
    return _phrase_out(await svc.save(principal, kind, body.status, body.phrases))


@router.delete("/me/wait-phrases/{kind}", response_model=WaitPhraseOut)
async def reset_wait_phrase(kind: WaitKind, principal: Principal = Depends(current_principal),
                            svc: TenantWaitPhrases = Depends(get_wait_phrases_service)):
    """owner/admin: merkezi varsayılana dön."""
    return _phrase_out(await svc.reset(principal, kind))
