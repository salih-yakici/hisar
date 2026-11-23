"""portal-api bağlaması — zamanlanmış işler (portal-api süreç içi) (M6 adım 6): servislerin somut kurulumu.
Altyapı sağlayıcıları `apps/portal_api/dependencies.py`'de."""
import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from apps.portal_api.config import PortalSettings, get_portal_settings
from apps.portal_api.dependencies import AppState, get_model_catalog, tenant_scope
from apps.portal_api.views.integrity_service import DanglingReferences
from apps.portal_api.wiring.connections import catalog_refresher
from hisar_core import metrics
from hisar_core.durable import DbosRetention
from hisar_core.jobs import Schedule
from hisar_core.limits import Limit
from modules.connections.contract import WORKFLOW_CLASSES as CONNECTIONS_WORKFLOWS
from modules.conversations.contract import WORKFLOW_CLASSES as CONVERSATIONS_WORKFLOWS
from modules.evaluation.contract import WORKFLOW_CLASSES as EVALUATION_WORKFLOWS
from modules.harness.contract import WORKFLOW_CLASSES as HARNESS_WORKFLOWS
from modules.harness.services.task_digest import TaskDigest
from modules.inference.adapters.litellm_models import LiteLLMModels
from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.adapters.pg_reconcile_log import PgReconcileLog
from modules.inference.services.reconciler import ModelReconciler
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_guardrails import LiteLLMGuardrails
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.contract import Pack
from modules.platform.ports import PlatformScope
from modules.platform.services.guardrail_reconciler import GuardrailReconciler
from modules.platform.workflows.retention import IdempotencyRetention
from modules.studio.contract import WORKFLOW_CLASSES as STUDIO_WORKFLOWS
from modules.voice.contract import WORKFLOW_CLASSES as VOICE_WORKFLOWS

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096; eksiksizliği tests/test_workflow_wiring.py ölçer). ops-api'nin
# CLI'ı ve bağlaması da portalın servislerini kullanır (apps.ops_api.dependencies).
WORKFLOW_CLASSES = {**CONNECTIONS_WORKFLOWS, **CONVERSATIONS_WORKFLOWS, **EVALUATION_WORKFLOWS, **HARNESS_WORKFLOWS,
                    **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS, **STUDIO_WORKFLOWS, **VOICE_WORKFLOWS}


def build_schedules(state: AppState) -> list[Schedule]:
    """portal-api'nin zamanlanmış işleri (DBOS, H17): idempotency saklama, araç kataloğu yenileme."""
    directory = PgTenantDirectory(state.sessions)
    scope = tenant_scope(state)
    retention = DbosRetention(state.jobs_client, state.limit_defaults[Limit.DBOS_RETENTION_DAYS])
    return [Schedule("platform.idempotency_retention", "*/5 * * * *", IdempotencyRetention(directory, scope).run),
            Schedule("platform.dbos_retention", "17 3 * * *", retention.run),
            Schedule("platform.dangling_references", "*/15 * * * *", DanglingReferences(directory, scope).run),
            Schedule("connections.refresh_tools", "23 * * * *", catalog_refresher(state)),
            Schedule("inference.reconcile_models", "*/5 * * * *", build_model_reconciler(state.http, state.engine).run),
            Schedule("harness.task_digest", "0 6 * * 1", TaskDigest(directory, scope).run),   # OT O4: pazartesi
            Schedule("platform.reconcile_guardrails", "*/10 * * * *",
                     build_guardrail_reconciler(state.http, state.sessions, scope, state.guardrail_pack).sync)]


def build_model_reconciler(http: httpx.AsyncClient, engine: AsyncEngine,
                           s: PortalSettings | None = None) -> ModelReconciler:
    """Model uzlaştırıcısı (H18): LiteLLM = katalog + güncel fiyat; katalog dışı model silinir. Zamanlanmış iş
    (portal-api: litellm-admin geçidinden, SG F1.8) ve `make models-sync` (ops: ana anahtarla)."""
    s = s or get_portal_settings()
    cat = get_model_catalog()
    return ModelReconciler(cat, PgModelPriceLog(engine), LiteLLMModels(http, **s.litellm_admin_kwargs()),
                           LiteLLMAdmin(http, **s.litellm_admin_kwargs(), models=cat),
                           PgReconcileLog(engine), metrics.observe_reconciled)


def build_guardrail_reconciler(http: httpx.AsyncClient, sessions: async_sessionmaker[AsyncSession],
                               scope: PlatformScope, pack: Pack,
                               s: PortalSettings | None = None) -> GuardrailReconciler:

    """Koruma uzlaştırıcısı (KR): kayıtlı ayar → LiteLLM; etkin olmayan kurumun koruyucusu silinir. Zamanlanmış iş
    (portal-api: geçitten) ve `make guardrails-sync` (ops CLI: ana anahtarla)."""
    s = s or get_portal_settings()
    gateway = LiteLLMGuardrails(http, **s.litellm_admin_kwargs())
    return GuardrailReconciler(PgTenantDirectory(sessions), scope, gateway, pack, metrics.observe_guardrails)
