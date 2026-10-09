"""Genel asistan ayarı (ADR-037): herkes görür (Sohbet ekranı açık mı bilir); owner/admin değiştirir.
Denetim kaydı içeriksiz (talimat metni yazılmaz)."""
from __future__ import annotations

from hisar_core.identity import Principal, Role
from portal_api.domain.general_assistant import GeneralAssistantSettings, clean_instructions
from portal_api.ports import TenantScope


class GeneralAssistantService:
    def __init__(self, scope: TenantScope) -> None:
        self._scope = scope

    async def get(self, actor: Principal) -> GeneralAssistantSettings:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.general_assistant.get()

    async def save(self, actor: Principal, enabled: bool, instructions: str | None) -> GeneralAssistantSettings:
        actor.require_role(Role.OWNER, Role.ADMIN)
        text = clean_instructions(instructions)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            await uow.general_assistant.save(enabled, text, user.email if user else actor.subject)
            await uow.audit.append("general_assistant.changed", actor_type="user", user_id=user.id if user else None,
                                   detail={"enabled": enabled, "instructions": bool(text)})
            return await uow.general_assistant.get()
