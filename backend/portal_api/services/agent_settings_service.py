"""Kurum talimatı (docs/19 §3.1): herkes okur, owner/admin değiştirir. Denetim kaydı içeriksiz."""
from __future__ import annotations

from hisar_core.identity import Principal, Role
from portal_api.domain.agent_settings import AgentSettings
from portal_api.domain.general_assistant import clean_instructions
from portal_api.ports import TenantScope


class AgentSettingsService:
    def __init__(self, scope: TenantScope) -> None:
        self._scope = scope

    async def get(self, actor: Principal) -> AgentSettings:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.agent_settings.get()

    async def save(self, actor: Principal, instructions: str | None) -> AgentSettings:
        actor.require_role(Role.OWNER, Role.ADMIN)
        text = clean_instructions(instructions)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            await uow.agent_settings.save(text, user.email if user else actor.subject)
            await uow.audit.append("tenant.agent_instructions_changed", actor_type="user",
                                   user_id=user.id if user else None, detail={"instructions": bool(text)})
            return await uow.agent_settings.get()
