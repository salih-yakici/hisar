"""Kurum ayarları: genel asistan (ADR-037; herkes görür — Sohbet ekranı açık mı bilir) ve kurum talimatı (docs/19
§3.1; herkes okur). Owner/admin değiştirir. Denetim kaydı içeriksiz (talimat metni yazılmaz)."""
from __future__ import annotations

from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.studio.contract import AgentSettings, GeneralAssistantSettings
from modules.studio.domain.settings import clean_instructions
from modules.studio.ports import StudioScope


class GeneralAssistantService:
    def __init__(self, scope: StudioScope) -> None:
        self._scope = scope

    async def get(self, actor: Principal) -> GeneralAssistantSettings:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.general_assistant.get()

    async def save(self, actor: Principal, *, enabled: bool, instructions: str | None) -> GeneralAssistantSettings:
        actor.require(Perm.ASSISTANTS_MANAGE)
        text = clean_instructions(instructions)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            await uow.general_assistant.save(enabled=enabled, instructions=text,
                                             actor=user.email if user else actor.subject)
            await uow.audit.append("general_assistant.changed", actor_type="user", user_id=user.id if user else None,
                                   detail={"enabled": enabled, "instructions": bool(text)})
            return await uow.general_assistant.get()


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
