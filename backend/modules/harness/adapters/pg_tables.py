"""`HarnessTablesFor` uygulaması (H20 adım 10, §15.3): portalın kiracı işlemine harness tablolarının erişimi."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from modules.harness.adapters.pg_action_approvals import PgActionApprovals
from modules.harness.adapters.pg_assistant_workload import PgAssistantWorkload
from modules.harness.adapters.pg_generated_files import PgGeneratedFileRepository
from modules.harness.adapters.pg_memory import PgMemoryRepository
from modules.harness.adapters.pg_run_stats import PgAssistantRunRepository
from modules.harness.adapters.pg_tasks import PgTaskRepository
from modules.harness.adapters.pg_webhook_settings import PgWebhookRepository


class PgHarnessTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.runs = PgAssistantRunRepository(session, tenant_id)
        self.generated_files = PgGeneratedFileRepository(session, tenant_id)
        self.webhooks = PgWebhookRepository(session, tenant_id)
        self.memory = PgMemoryRepository(session, tenant_id)    # kullanıcı ve asistan belleği (AM5)
        self.tasks = PgTaskRepository(session, tenant_id)       # otonom görevler (OT O1)
        self.workload = PgAssistantWorkload(session, tenant_id)  # asistanın süren işi (AR; studio okur)
        self.actions = PgActionApprovals(session, tenant_id)    # asistan işlemine dört göz (KK-B)
