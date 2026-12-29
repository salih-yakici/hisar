"""Kurum ayarları: genel asistan (ADR-037; herkes görür — Sohbet ekranı açık mı, hangi yetenekler açık bilir) ve kurum
talimatı (docs/19 §3.1; herkes okur). `studio.assistants.manage` değiştirir; genel sohbete bağlı koleksiyonları da
yalnızca o görür (GY). Genel sohbetin düşünme seviyesi (RE) genel sohbetin rolünün modelinin listesinden. Genel sohbet
görüşmesinin sesi (GSS) voice sözleşmesinin kurum düzeyindeki uygunluk sorusundan (`VoiceAccess.unfit_for_general`,
aynı işlemde); uymayan ses tek, ayırt etmeyen alan hatasıyla reddedilir (neden yanıta girmez). Denetim kaydı içeriksiz:
talimat metni ve koleksiyon adı yazılmaz, yalnızca durumlar, sayı ve ses kimliği."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.knowledge.contract import require_active
from modules.studio.contract import (
    GENERAL_ROLE,
    AgentSettings,
    GeneralAssistantSettings,
    GeneralIdentityField,
    GeneralSwitch,
    checked_reasoning,
    clean_collection_ids,
)
from modules.studio.contract.avatar import clean_preset
from modules.studio.domain.settings import canonical_voice, clean_general_name, clean_instructions
from modules.studio.ports import StudioScope, StudioUnit
from modules.studio.services.checks import require_collections
from modules.voice.contract import CALL_VOICE, VoiceUnfitReason

VOICE_UNFIT = "Bu ses genel sohbette kullanılamaz; listeden başka bir ses seç"


class GeneralAssistantService:
    def __init__(self, scope: StudioScope,
                 assistant_reasoning: Callable[[UUID], Mapping[str, ReasoningSpec | None] | None] | None = None
                 ) -> None:
        """`assistant_reasoning`: kiracı → rol → modelin düşünme yeteneği (RE; inference `available_models`);
        verilmezse yalnızca seviye adı denetlenir."""
        self._scope = scope
        self._reasoning: Callable[[UUID], Mapping[str, ReasoningSpec | None] | None] = (
            assistant_reasoning or (lambda tenant_id: None))

    async def get(self, actor: Principal) -> GeneralAssistantSettings:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.general_assistant.get()

    async def voice_available(self, actor: Principal) -> bool | None:
        async with self._scope(actor.tenant_id) as uow:
            voice = (await uow.general_assistant.get()).voice or CALL_VOICE
            unfit = await uow.voices.unfit_for_general(voice)
        return None if unfit is VoiceUnfitReason.UNAVAILABLE else unfit is None

    async def save(self, actor: Principal, *, enabled: bool, instructions: str | None,
                   switches: Mapping[GeneralSwitch, bool] | None = None,
                   reasoning_effort: ReasoningEffort | None = None, reasoning_set: bool = False,
                   voice: str | None = None, voice_set: bool = False,
                   identity: Mapping[GeneralIdentityField, str | None] | None = None) -> GeneralAssistantSettings:
        actor.require(Perm.ASSISTANTS_MANAGE)
        text = clean_instructions(instructions) if instructions is not None else None
        given = _identity(identity or {})
        effort = checked_reasoning(reasoning_effort, self._reasoning(actor.tenant_id), GENERAL_ROLE,
                                   "reasoning_effort") if reasoning_set else None
        voice = canonical_voice(voice) if voice is not None else None
        async with self._scope(actor.tenant_id) as uow:
            if voice_set and voice == (await uow.general_assistant.get()).voice:
                voice_set = False           # kayıtlı ses yeniden gönderildi: değişmez, uygunluğu yeniden sorulmaz
            if voice_set and voice is not None and await uow.voices.unfit_for_general(voice) is not None:
                # Tek ret: yok, başka kurumun, onaysız, kısıtlı, örneksiz ya da seslendirilemez ayırt edilmez (§7.3)
                raise AppError("validation_error", 422, VOICE_UNFIT, [{"field": "voice", "issue": "unsupported"}])
            user = await uow.users.get_by_subject(actor.subject)
            await uow.general_assistant.save(enabled=enabled, instructions=text,
                                             actor=user.email if user else actor.subject, switches=switches,
                                             reasoning_effort=effort, reasoning_set=reasoning_set,
                                             voice=voice, voice_set=voice_set, identity=given)
            saved = await uow.general_assistant.get()
            await _audit(uow, user.id if user else None, saved)
            return saved

    async def complete_setup(self, actor: Principal, *, name: str, instructions: str,
                             avatar: str | None = None) -> GeneralAssistantSettings:
        actor.require(Perm.ASSISTANTS_MANAGE)
        name, text = clean_general_name(name), clean_instructions(instructions)
        if not text:
            raise AppError("validation_error", 422, "Talimat boş olamaz", [{"field": "instructions", "issue": "blank"}])
        avatar = clean_preset(avatar) if avatar is not None else None
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            if not await uow.general_assistant.complete_setup(name=name, instructions=text, avatar=avatar,
                                                              actor=user.email if user else actor.subject):
                raise AppError("general_setup_done", 409, "Kurulum zaten tamamlanmış")
            saved = await uow.general_assistant.get()
            await _audit(uow, user.id if user else None, saved, "general_assistant.setup_completed")
            return saved

    async def collections(self, actor: Principal) -> tuple[UUID, ...]:
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.general_assistant.collection_ids()

    async def set_collections(self, actor: Principal, collection_ids: list[UUID]) -> tuple[UUID, ...]:
        actor.require(Perm.ASSISTANTS_MANAGE)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            for collection in await require_collections(uow, ids):         # başka kurumun kimliği de 404
                require_active(collection)                                  # arşivdeki: 409
            await uow.general_assistant.set_collections(ids)
            user = await uow.users.get_by_subject(actor.subject)
            await _audit(uow, user.id if user else None, await uow.general_assistant.get())
            return await uow.general_assistant.collection_ids()


def _identity(given: Mapping[GeneralIdentityField, str | None]) -> dict[GeneralIdentityField, str | None]:
    clean: dict[GeneralIdentityField, Callable[[str], str]] = {"name": clean_general_name, "avatar": clean_preset}
    return {field: clean[field](value) if value is not None else None for field, value in given.items()}


async def _audit(uow: StudioUnit, user_id: UUID | None, settings: GeneralAssistantSettings,
                 action: str = "general_assistant.changed") -> None:
    """`general_assistant.changed` / `.setup_completed`: açık mı, talimat ve ad var mı, kurulum durumu, her anahtar
    ayrı alanda (web araması dahil), düşünme seviyesi (boşsa null), görüşme sesinin kimliği (boşsa null; ad değil —
    GSS şart 6), bağlı koleksiyon sayısı. İçerik yok (talimat metni, verilen ad, koleksiyon kimliği ya da adı, ses adı
    yazılmaz)."""
    effort = settings.reasoning_effort
    detail: dict[str, Any] = {"enabled": settings.enabled, "instructions": bool(settings.instructions),
                              "name": settings.name is not None, "setup_state": settings.setup_state.value,
                              **{s.value: on for s, on in settings.switches().items()},
                              "reasoning_effort": str(effort) if effort is not None else None,
                              "voice": settings.voice,
                              "collections": len(await uow.general_assistant.collection_ids())}
    await uow.audit.append(action, actor_type="user", user_id=user_id, detail=detail)


class AgentSettingsService:
    def __init__(self, scope: StudioScope) -> None:
        self._scope = scope

    async def get(self, actor: Principal) -> AgentSettings:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.agent_settings.get()

    async def save(self, actor: Principal, instructions: str | None) -> AgentSettings:
        actor.require(Perm.ASSISTANTS_MANAGE)
        text = clean_instructions(instructions)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            await uow.agent_settings.save(text, user.email if user else actor.subject)
            await uow.audit.append("tenant.agent_instructions_changed", actor_type="user",
                                   user_id=user.id if user else None, detail={"instructions": bool(text)})
            return await uow.agent_settings.get()
