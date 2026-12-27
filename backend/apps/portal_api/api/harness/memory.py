"""Belleğim ve asistan belleği (AM5, ADR-084; docs/03); kişinin genel sohbet tercihi aynı ayar kaydında (GDS)."""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.harness.schemas import (
    ChatPreferencesIn,
    ChatPreferencesOut,
    MemoryIn,
    MemoryOut,
    MemorySettingsIn,
    MemorySettingsOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.harness import get_chat_preferences, get_memory_service
from apps.portal_api.wiring.studio import get_assistants_service
from hisar_core.identity import Principal
from modules.harness.services.chat_preferences import ChatPreferences
from modules.harness.services.memory import MemoryService
from modules.studio.contract import AssistantDefinitions

router = APIRouter()


def _out(rows: list[tuple[str, str, datetime, str]] | list[tuple[str, str, datetime]]) -> list[MemoryOut]:
    """Satır (anahtar, not, güncelleme[, asistan]): kişisel bellekte asistan sütunu yok."""
    return [MemoryOut(key=key, note=note, updated_at=updated_at, assistant=next(iter(rest), None))
            for key, note, updated_at, *rest in rows]


@router.get("/memory", response_model=list[MemoryOut])
async def my_memory(principal: Principal = Depends(current_principal),
                    svc: MemoryService = Depends(get_memory_service)):
    return _out(await svc.mine(principal))


@router.get("/memory/settings", response_model=MemorySettingsOut)
async def my_settings(principal: Principal = Depends(current_principal),
                      svc: MemoryService = Depends(get_memory_service)):
    return MemorySettingsOut.of(await svc.preferences(principal))


@router.put("/memory/settings", response_model=MemorySettingsOut)
async def save_settings(body: MemorySettingsIn, principal: Principal = Depends(current_principal),
                        svc: MemoryService = Depends(get_memory_service)):
    return MemorySettingsOut.of(await svc.save_preferences(principal, **body.model_dump()))


@router.get("/chat-preferences", response_model=ChatPreferencesOut)
async def chat_preferences(principal: Principal = Depends(current_principal),
                           svc: ChatPreferences = Depends(get_chat_preferences)):
    return ChatPreferencesOut(reasoning_effort=await svc.reasoning(principal))


@router.put("/chat-preferences", response_model=ChatPreferencesOut)
async def save_chat_preferences(body: ChatPreferencesIn, principal: Principal = Depends(current_principal),
                                svc: ChatPreferences = Depends(get_chat_preferences)):
    return ChatPreferencesOut(reasoning_effort=await svc.save_reasoning(principal, body.reasoning_effort))


@router.put("/memory/{key}", status_code=204)
async def edit_note(key: str, body: MemoryIn, principal: Principal = Depends(current_principal),
                    svc: MemoryService = Depends(get_memory_service)):
    await svc.edit_mine(principal, key, body.note)
    return Response(status_code=204)


@router.delete("/memory/{key}", status_code=204)
async def forget_note(key: str, principal: Principal = Depends(current_principal),
                      svc: MemoryService = Depends(get_memory_service)):
    await svc.forget_mine(principal, key)
    return Response(status_code=204)


@router.delete("/memory", status_code=204)
async def forget_all(principal: Principal = Depends(current_principal),
                     svc: MemoryService = Depends(get_memory_service)):
    await svc.forget_mine(principal)
    return Response(status_code=204)


async def _slug(assistant_id: UUID, principal: Principal, assistants: AssistantDefinitions) -> str:
    return (await assistants.get(principal, assistant_id)).slug


@router.get("/assistants/{assistant_id}/memory", response_model=list[MemoryOut])
async def assistant_memory(assistant_id: UUID, principal: Principal = Depends(current_principal),
                           svc: MemoryService = Depends(get_memory_service),
                           assistants: AssistantDefinitions = Depends(get_assistants_service)):
    return _out(await svc.of_assistant(principal, await _slug(assistant_id, principal, assistants)))


@router.put("/assistants/{assistant_id}/memory/{key}", status_code=204)
async def edit_assistant_note(assistant_id: UUID, key: str, body: MemoryIn,
                              principal: Principal = Depends(current_principal),
                              svc: MemoryService = Depends(get_memory_service),
                              assistants: AssistantDefinitions = Depends(get_assistants_service)):
    await svc.edit_assistant(principal, await _slug(assistant_id, principal, assistants), key, body.note)
    return Response(status_code=204)


@router.delete("/assistants/{assistant_id}/memory/{key}", status_code=204)
async def forget_assistant_note(assistant_id: UUID, key: str, principal: Principal = Depends(current_principal),
                                svc: MemoryService = Depends(get_memory_service),
                                assistants: AssistantDefinitions = Depends(get_assistants_service)):
    await svc.forget_assistant(principal, await _slug(assistant_id, principal, assistants), key)
    return Response(status_code=204)
