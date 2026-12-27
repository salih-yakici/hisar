"""portal-api bağlaması — zamanlanmış işler (portal-api süreç içi) (M6 adım 6): servislerin somut kurulumu.
Altyapı sağlayıcıları `apps/portal_api/dependencies.py`'de."""
from apps.portal_api.config import get_portal_settings
from apps.portal_api.views.integrity_service import DanglingReferences
from apps.portal_api.wiring.connections import catalog_refresher, health_poller
from apps.shared.wiring.jobs import build_model_reconciler
from apps.shared.wiring.transaction import AppState, tenant_scope
from hisar_core.durable import DbosRetention
from hisar_core.jobs import Schedule
from hisar_core.limits import Limit
from modules.connections.contract import WORKFLOW_CLASSES as CONNECTIONS_WORKFLOWS
from modules.conversations.contract import WORKFLOW_CLASSES as CONVERSATIONS_WORKFLOWS
from modules.evaluation.contract import WORKFLOW_CLASSES as EVALUATION_WORKFLOWS
from modules.harness.contract import WORKFLOW_CLASSES as HARNESS_WORKFLOWS
from modules.harness.services.task_digest import TaskDigest
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.workflows.retention import IdempotencyRetention
from modules.studio.contract import WORKFLOW_CLASSES as STUDIO_WORKFLOWS
from modules.voice.adapters.pg_phone import PgPhoneDirectory
from modules.voice.contract import WORKFLOW_CLASSES as VOICE_WORKFLOWS

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096; eksiksizliği tests/test_workflow_wiring.py ölçer).
# Model uzlaştırıcısının kurulumu ops-api ile ortak (apps.shared.wiring.jobs).
WORKFLOW_CLASSES = {**CONNECTIONS_WORKFLOWS, **CONVERSATIONS_WORKFLOWS, **EVALUATION_WORKFLOWS, **HARNESS_WORKFLOWS,
                    **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS, **STUDIO_WORKFLOWS, **VOICE_WORKFLOWS}


def build_schedules(state: AppState) -> list[Schedule]:
    """portal-api'nin zamanlanmış işleri (DBOS, H17): idempotency saklama, araç kataloğu yenileme, bağlantı sağlığı."""
    directory = PgTenantDirectory(state.sessions)
    scope = tenant_scope(state)
    s = get_portal_settings()
    retention = DbosRetention(state.jobs_client, state.limit_defaults[Limit.DBOS_RETENTION_DAYS])
    dangling = DanglingReferences(directory, scope, PgPhoneDirectory(state.sessions))
    return [Schedule("platform.idempotency_retention", "*/5 * * * *", IdempotencyRetention(directory, scope).run),
            Schedule("platform.dbos_retention", "17 3 * * *", retention.run),
            Schedule("platform.dangling_references", "*/15 * * * *", dangling.run),
            Schedule("connections.refresh_tools", "23 * * * *", catalog_refresher(state)),
            Schedule("connections.check_health", "*/5 * * * *", health_poller(state)),
            Schedule("inference.reconcile_models", "*/5 * * * *",
                     build_model_reconciler(state.http, state.engine, s).run),
            Schedule("harness.task_digest", "0 6 * * 1", TaskDigest(directory, scope).run)]   # OT O4: pazartesi

