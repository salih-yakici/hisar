"""`StudioTablesFor`'un uygulaması: çağıranın açık transaction'ında studio tabloları (portalın kiracı işlemi)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from modules.studio.adapters.pg_agent_settings import PgAgentSettingsRepository
from modules.studio.adapters.pg_assistants import PgAssistantRepository
from modules.studio.adapters.pg_catalog_templates import PgCatalogTemplateReader
from modules.studio.adapters.pg_embeds import PgEmbedRepository
from modules.studio.adapters.pg_general_assistant import PgGeneralAssistantRepository
from modules.studio.adapters.pg_group_refs import PgAssistantGroupRefs
from modules.studio.adapters.pg_guard_profile_refs import PgGuardProfileRefs
from modules.studio.adapters.pg_publish_rules import PgPublishRulesRepository
from modules.studio.adapters.pg_skills import PgSkillRepository


class PgStudioTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.assistants = PgAssistantRepository(session, tenant_id)
        self.skills = PgSkillRepository(session, tenant_id)
        self.publish_rules = PgPublishRulesRepository(session, tenant_id)
        self.general_assistant = PgGeneralAssistantRepository(session, tenant_id)
        self.agent_settings = PgAgentSettingsRepository(session, tenant_id)
        self.embeds = PgEmbedRepository(session, tenant_id)
        self.catalog_templates = PgCatalogTemplateReader(session, tenant_id)   # operatör şablonları (SK)
        self.group_refs = PgAssistantGroupRefs(session, tenant_id)             # YT3 K6: grup silmede temizlik
        self.guard_profile_refs = PgGuardProfileRefs(session, tenant_id)       # KS: profil silmede sayım
